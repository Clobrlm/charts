"""Stop 4 Hardening Unit Tests for Clobr Charts v1.0.1."""
from __future__ import annotations

from pathlib import Path
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request

from charts import (
    REFRESH_TOKEN_TTL_SEC,
    SchwabConfigurator,
    __version__,
    apply_windows_owner_acl,
    capture_oauth_callback_once,
    validate_loopback_callback_url,
    validate_loopback_host,
)
from charts.server import verify_local_api_request
from charts.ui import render_charts_html


class TestChartsHardeningV101(unittest.TestCase):
    def test_cli_version_flag(self) -> None:
        self.assertEqual(__version__, "1.0.1")
        repo_root = Path(__file__).resolve().parents[1]
        out = subprocess.check_output([sys.executable, str(repo_root / "charts_app.py"), "--version"], text=True).strip()
        self.assertEqual(out, "clobr-charts 1.0.1")

    def test_strict_loopback_bind_and_callback_validation(self) -> None:
        self.assertEqual(validate_loopback_host("127.0.0.1"), "127.0.0.1")
        self.assertEqual(validate_loopback_host("localhost"), "127.0.0.1")
        for bad_host in ("0.0.0.0", "*", "example.com"):
            with self.assertRaises(ValueError):
                validate_loopback_host(bad_host)

        good_cb = urllib.parse.urlunsplit(("https", "127.0.0.1:8182", "/callback", "", ""))
        self.assertEqual(validate_loopback_callback_url(good_cb), good_cb)
        for bad_cb in (
            urllib.parse.urlunsplit(("https", "0.0.0.0:8182", "/callback", "", "")),
            urllib.parse.urlunsplit(("https", "evil.example:8182", "/callback", "", "")),
            "javascript:alert(1)",
        ):
            with self.assertRaises(ValueError):
                validate_loopback_callback_url(bad_cb)

    def test_oauth_state_csrf_nonce_and_7day_refresh_countdown(self) -> None:
        def mock_tx(url, method="GET", headers=None, form_data=None, timeout=12.0):
            return {"access_token": "acc_v101", "refresh_token": "ref_v101", "expires_in": 1800}

        with tempfile.TemporaryDirectory() as td:
            cfg_dir = Path(td) / "dot_clobr_charts"
            cfg_file = cfg_dir / "schwab_config.json"
            cfg = SchwabConfigurator(config_path=cfg_file, transport=mock_tx)
            st = cfg.save_app_credentials("KEY_123456", "SEC_654321")

            self.assertEqual(stat.S_IMODE(cfg_dir.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(cfg_file.stat().st_mode), 0o600)

            parsed_auth = urllib.parse.urlparse(st["authorize_url"])
            state_nonce = urllib.parse.parse_qs(parsed_auth.query)["state"][0]
            self.assertGreaterEqual(len(state_nonce), 24)

            bad_redirect = urllib.parse.urlunsplit(("https", "127.0.0.1:8182", "/callback", "code=ABC%40&state=forged_state", ""))
            with self.assertRaises(ValueError):
                cfg.exchange_callback_for_tokens(bad_redirect)

            good_redirect = urllib.parse.urlunsplit(("https", "127.0.0.1:8182", "/callback", f"code=ABC%40&state={urllib.parse.quote(state_nonce)}", ""))
            st2 = cfg.exchange_callback_for_tokens(good_redirect, require_state=True)
            self.assertEqual(st2["active_source"], "schwab_live")
            self.assertEqual(st2["refresh_token_ttl_seconds"], REFRESH_TOKEN_TTL_SEC)
            self.assertGreater(st2["refresh_remaining_seconds"], 6 * 86400)
            self.assertIn("7-day Schwab OAuth2 window", st2["refresh_countdown_label"])

            with self.assertRaises(ValueError):
                cfg.exchange_callback_for_tokens(good_redirect, require_state=True)

    def test_oneshot_callback_listener_auto_shuts_down(self) -> None:
        result_box = {}
        ready_ev = threading.Event()

        def _on_ready(bound_port: int) -> None:
            result_box["port"] = bound_port
            ready_ev.set()

        def _server_worker():
            code, st, port = capture_oauth_callback_once(
                port=0,
                expected_state="nonce_xyz",
                timeout=5.0,
                ready_callback=_on_ready,
            )
            result_box["code"] = code
            result_box["state"] = st

        th = threading.Thread(
            target=_server_worker, daemon=True
        )
        th.start()
        self.assertTrue(ready_ev.wait(timeout=3.0))
        port = result_box["port"]
        cb_url = urllib.parse.urlunsplit((
            "http",
            f"127.0.0.1:{port}",
            "/callback",
            "code=C0.ONESHOT%40&state=nonce_xyz",
            "",
        ))
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({})
        )
        resp_b = opener.open(cb_url, timeout=3.0).read()
        resp_html = resp_b.decode("utf-8")
        self.assertIn("Temporary loopback listener closed",
                      resp_html)
        th.join(timeout=3.0)
        self.assertEqual(result_box.get("code"), "C0.ONESHOT@")

        with socket.socket(
            socket.AF_INET, socket.SOCK_STREAM
        ) as check_sock:
            rc = check_sock.connect_ex(("127.0.0.1", port))
            self.assertNotEqual(rc, 0)

    def test_dns_rebinding_origin_csrf_and_windows_acl_helper(self) -> None:
        evil_origin = urllib.parse.urlunsplit(("https", "evil.invalid", "", "", ""))
        good_origin = urllib.parse.urlunsplit(("http", "127.0.0.1:8780", "", "", ""))

        self.assertIsNotNone(verify_local_api_request("GET", "/api/schwab/status", "rebind.attacker.invalid"))
        self.assertIsNone(verify_local_api_request("GET", "/api/schwab/status", "127.0.0.1:8780"))

        self.assertIsNotNone(verify_local_api_request("POST", "/api/schwab/save-credentials", "127.0.0.1:8780", evil_origin, "csrf123", "csrf123"))
        self.assertIsNotNone(verify_local_api_request("POST", "/api/schwab/save-credentials", "127.0.0.1:8780", "", "wrong", "csrf123"))
        self.assertIsNone(verify_local_api_request("POST", "/api/schwab/save-credentials", "127.0.0.1:8780", good_origin, "csrf123", "csrf123"))

        recorded = []
        cmd = apply_windows_owner_acl(Path("C:/Public/schwab_config.json"), runner=lambda c, **kw: recorded.append(c))
        self.assertEqual(cmd[0], "icacls")
        self.assertIn("/inheritance:r", cmd)
        self.assertEqual(len(recorded), 1)

        rendered = render_charts_html("tok_test_999")
        self.assertIn("tok_test_999", rendered)
        self.assertIn("not affiliated with, endorsed by, or sponsored by The Charles Schwab Corporation", rendered)
        self.assertIn("7-Day Schwab Refresh Token Status", rendered)


if __name__ == "__main__":
    unittest.main()
