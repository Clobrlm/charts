"""Unit, OAuth2 Configurator, Put-Call Parity, WebKit JS Syntax & Air-Gap tests for Charts v1.0.0 (Made by Clobr)."""
from __future__ import annotations

from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time
from typing import Any, Dict, Optional
import unittest

import math

from charts import (
    SchwabConfigurator,
    __maker__,
    __project__,
    __version__,
    compute_bollinger_bands,
    compute_ema,
    compute_macd,
    compute_put_call_parity_table,
    compute_rsi,
    extract_auth_code_from_callback,
    generate_demo_candles,
    mask_secret,
)
from charts.schwab_configurator import DEFAULT_CALLBACK_URL
from charts.server import create_app
from charts.ui import CHARTS_HTML
from scripts.airgap_audit import audit_directory


class TestChartsV100(unittest.TestCase):
    def test_identity_and_indicators(self) -> None:
        self.assertEqual(__project__, "Charts")
        self.assertEqual(__maker__, "Clobr")
        self.assertEqual(__version__, "1.0.1")

        candles = generate_demo_candles("NVDA", "5m", bars=120)
        self.assertEqual(len(candles), 120)
        closes = [c["c"] for c in candles]
        ema21 = compute_ema(closes, 21)
        rsi14 = compute_rsi(closes, 14)
        bb = compute_bollinger_bands(closes, 20, 2.0)
        macd = compute_macd(closes, 12, 26, 9)

        self.assertIsNotNone(ema21[-1])
        self.assertIsNotNone(rsi14[-1])
        assert rsi14[-1] is not None
        self.assertTrue(0.0 <= rsi14[-1] <= 100.0)
        assert bb["upper"][-1] is not None and bb["lower"][-1] is not None
        self.assertGreater(bb["upper"][-1], bb["lower"][-1])
        self.assertEqual(len(macd["hist"]), 120)

    def test_put_call_parity_exact_black_scholes_identity(self) -> None:
        spot = 500.0
        r = 0.05
        dte = 30
        disc = math.exp(-r * (dte / 365.0))
        theo_fwd = spot / disc
        strikes = [
            {"strike": 490.0, "call_mid": 22.0, "put_mid": 22.0 - (spot - 490.0 * disc)},
            {"strike": 500.0, "call_mid": 15.5, "put_mid": 15.5 - (spot - 500.0 * disc)},
            {"strike": 510.0, "call_mid": 10.2, "put_mid": 10.2 - (spot - 510.0 * disc)},
        ]
        rep = compute_put_call_parity_table(spot, dte, r, strikes)
        self.assertAlmostEqual(rep["theoretical_forward"], round(theo_fwd, 2), places=2)
        for row in rep["rows"]:
            self.assertAlmostEqual(row["parity_residual"], 0.0, places=2)
            self.assertAlmostEqual(row["basis_bps"], 0.0, places=1)

    def test_schwab_configurator_oauth_flow_permissions_and_live_fetch(self) -> None:
        cb = DEFAULT_CALLBACK_URL + "?code=C0.b2F1dGgyLmJkYy5zY2h3YWIuY29t.TESTCODE%40&session=xyz123"
        self.assertEqual(extract_auth_code_from_callback(cb), "C0.b2F1dGgyLmJkYy5zY2h3YWIuY29t.TESTCODE@")
        self.assertEqual(mask_secret("ABCDEFGHIJKLMNOP"), "ABCD...MNOP")

        def mock_transport(
            url: str,
            method: str = "GET",
            headers: Optional[Dict[str, str]] = None,
            form_data: Optional[Dict[str, str]] = None,
            timeout: float = 12.0,
        ) -> Dict[str, Any]:
            if "/oauth/token" in url:
                assert form_data is not None
                if form_data["grant_type"] == "authorization_code":
                    self.assertEqual(form_data["code"], "C0.AUTH@")
                    return {"access_token": "tok_live_1", "refresh_token": "ref_live_1", "expires_in": 1800}
                return {"access_token": "tok_refreshed_2", "refresh_token": "ref_live_1", "expires_in": 1800}
            if "/pricehistory" in url:
                return {
                    "candles": [
                        {"datetime": 1766246400000, "open": 601.0, "high": 604.5, "low": 600.2, "close": 603.8, "volume": 950000},
                        {"datetime": 1766246700000, "open": 603.8, "high": 606.0, "low": 603.1, "close": 605.4, "volume": 870000},
                    ]
                }
            raise AssertionError(f"Unexpected URL {url}")

        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "schwab_config.json"
            cfg = SchwabConfigurator(config_path=cfg_path, transport=mock_transport)
            self.assertEqual(cfg.public_status()["active_source"], "demo_offline")

            st = cfg.save_app_credentials("MY_SCHWAB_APP_KEY_1234", "MY_SCHWAB_SECRET_9876")
            mode_bits = stat.S_IMODE(cfg_path.stat().st_mode)
            self.assertEqual(mode_bits, 0o600)
            self.assertEqual(st["app_key_masked"], "MY_S...1234")
            self.assertNotIn("MY_SCHWAB_SECRET_9876", str(st))
            self.assertIn("client_id=MY_SCHWAB_APP_KEY_1234", st["authorize_url"])

            st2 = cfg.exchange_callback_for_tokens(DEFAULT_CALLBACK_URL + "?code=C0.AUTH%40&session=s1")
            self.assertEqual(st2["active_source"], "schwab_live")

            candles, src, note = cfg.get_candles("SPY", "5m")
            self.assertEqual(src, "schwab_live")
            self.assertIsNone(note)
            self.assertEqual(len(candles), 2)
            self.assertEqual(candles[-1]["c"], 605.4)

            raw = cfg._read_raw()
            raw["expires_at"] = int(time.time()) - 10
            cfg._write_raw(raw)
            new_tok = cfg.ensure_valid_access_token()
            self.assertEqual(new_tok, "tok_refreshed_2")

            cfg.wipe_credentials()
            self.assertFalse(cfg_path.exists())

    def test_ui_javascript_syntax_server_routes_and_airgap(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        self.assertEqual(audit_directory(repo_root, check_git_messages=True), [])

        m = re.search(r"<script>(.*?)</script>", CHARTS_HTML, flags=re.DOTALL)
        self.assertIsNotNone(m)
        assert m is not None
        jsc = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc")
        if jsc.is_file():
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
                tf.write("function _syntaxCheckOnly() {\n" + m.group(1) + "\n}\n")
                js_path = Path(tf.name)
            try:
                proc = subprocess.run([str(jsc), str(js_path)], capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)
            finally:
                js_path.unlink(missing_ok=True)

        try:
            import fastapi  # noqa: F401
            _has_fastapi = True
        except Exception:
            _has_fastapi = False
        if _has_fastapi:
          with tempfile.TemporaryDirectory() as td:
            app = create_app(config_path=Path(td) / "schwab.json")
            routes = {getattr(r, "path", "") for r in app.routes}
            for expected in (
                "/",
                "/api/health",
                "/api/candles",
                "/api/options/parity",
                "/api/schwab/status",
                "/api/schwab/save-credentials",
                "/api/schwab/exchange-code",
                "/api/schwab/wipe",
            ):
                self.assertIn(expected, routes)


if __name__ == "__main__":
    unittest.main()
