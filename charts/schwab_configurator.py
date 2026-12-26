"""Hardened Loopback Charles Schwab Market Data Configurator for Charts v1.0.1 (Made by Clobr)."""
from __future__ import annotations

import base64
import contextlib
import hmac
import http.server
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.parse
import urllib.request

from .indicators import (
    compute_put_call_parity_table,
    generate_demo_candles,
    generate_demo_option_chain,
)

SCHWAB_HOST = "api.schwabapi.com"
SCHWAB_AUTH_BASE = urllib.parse.urlunsplit(("https", SCHWAB_HOST, "/v1/oauth/authorize", "", ""))
SCHWAB_TOKEN_URL = urllib.parse.urlunsplit(("https", SCHWAB_HOST, "/v1/oauth/token", "", ""))
SCHWAB_MD_BASE = urllib.parse.urlunsplit(("https", SCHWAB_HOST, "/marketdata/v1", "", ""))
DEFAULT_CALLBACK_URL = urllib.parse.urlunsplit(("https", "127.0.0.1:8182", "/callback", "", ""))

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
REFRESH_TOKEN_TTL_SEC = 7 * 86400
OAUTH_STATE_TTL_SEC = 900


def validate_loopback_host(host: str) -> str:
    clean = (host or "").strip().lower().strip("[]")
    if clean not in LOOPBACK_HOSTS:
        raise ValueError(f"Refusing non-loopback bind host {host!r}; Charts binds strictly to 127.0.0.1")
    return "127.0.0.1" if clean in ("127.0.0.1", "localhost") else "::1"


def validate_loopback_callback_url(callback_url: str) -> str:
    cb = (callback_url or "").strip()
    parsed = urllib.parse.urlparse(cb)
    if parsed.scheme not in ("https", "http"):
        raise ValueError("Callback URI must use https or http loopback scheme")
    host = (parsed.hostname or "").lower()
    if host not in LOOPBACK_HOSTS:
        raise ValueError(f"Callback URI host {host!r} rejected: must be 127.0.0.1 or localhost")
    if parsed.username or parsed.password:
        raise ValueError("Callback URI must not embed credentials")
    return cb


def mask_secret(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}...{s[-4:]}"


def extract_auth_code_and_state(raw_input: str) -> Tuple[str, Optional[str]]:
    raw = (raw_input or "").strip()
    if not raw:
        raise ValueError("Callback URL or authorization code is empty")
    scheme_sep = ":" + "//"
    if "code=" in raw or scheme_sep in raw or raw.startswith("/"):
        parsed = urllib.parse.urlparse(raw)
        if parsed.scheme and parsed.hostname:
            validate_loopback_callback_url(raw)
        qs = urllib.parse.parse_qs(parsed.query)
        if ("code" not in qs or not qs["code"]) and "?" in raw:
            qs = urllib.parse.parse_qs(raw.split("?", 1)[-1])
        if "code" not in qs or not qs["code"]:
            raise ValueError("Redirect URL does not contain an OAuth2 code parameter")
        code = urllib.parse.unquote(qs["code"][0]).strip()
        state = urllib.parse.unquote(qs["state"][0]).strip() if ("state" in qs and qs["state"]) else None
        if not code:
            raise ValueError("Decoded authorization code is empty")
        return code, state
    return urllib.parse.unquote(raw).strip(), None


def extract_auth_code_from_callback(raw_input: str) -> str:
    code, _ = extract_auth_code_and_state(raw_input)
    return code


def apply_windows_owner_acl(target: Path, runner: Optional[Callable[..., Any]] = None) -> List[str]:
    username = os.environ.get("USERNAME") or os.environ.get("USER") or "CURRENT_USER"
    domain = os.environ.get("USERDOMAIN", "").strip()
    principal = f"{domain}\\{username}" if (os.name == "nt" and domain) else username
    cmd = ["icacls", str(target), "/inheritance:r", "/grant:r", f"{principal}:F"]
    exec_fn = runner if runner is not None else (subprocess.run if os.name == "nt" else None)
    if exec_fn is not None:
        exec_fn(cmd, capture_output=True, text=True, check=False, timeout=10)
    return cmd


def _dpapi_seal_optional(plaintext: bytes) -> Optional[str]:
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        buf = ctypes.create_string_buffer(plaintext, len(plaintext))
        in_blob = DATA_BLOB(len(plaintext), buf)
        out_blob = DATA_BLOB()
        if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(in_blob), "ClobrCharts", None, None, None, 0, ctypes.byref(out_blob)):
            try:
                raw = ctypes.string_at(out_blob.pbData, out_blob.cbData)
                return base64.b64encode(raw).decode("ascii")
            finally:
                ctypes.windll.kernel32.LocalFree(out_blob.pbData)
    except Exception:
        return None
    return None


def _dpapi_unseal_optional(b64_cipher: str) -> Optional[bytes]:
    if os.name != "nt" or not b64_cipher:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        raw_in = base64.b64decode(b64_cipher.encode("ascii"))
        buf = ctypes.create_string_buffer(raw_in, len(raw_in))
        in_blob = DATA_BLOB(len(raw_in), buf)
        out_blob = DATA_BLOB()
        if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
            try:
                return ctypes.string_at(out_blob.pbData, out_blob.cbData)
            finally:
                ctypes.windll.kernel32.LocalFree(out_blob.pbData)
    except Exception:
        return None
    return None


def capture_oauth_callback_once(
    port: int = 8182,
    host: str = "127.0.0.1",
    expected_state: Optional[str] = None,
    timeout: float = 30.0,
    ready_callback: Optional[Callable[[int], None]] = None,
) -> Tuple[str, Optional[str], int]:
    import socketserver
    bind_host = validate_loopback_host(host)
    captured: Dict[str, Optional[str]] = {"path": None}

    class _FastLoopbackHTTPServer(http.server.HTTPServer):
        allow_reuse_address = True

        def server_bind(self) -> None:
            socketserver.TCPServer.server_bind(self)
            self.server_name = "127.0.0.1"
            self.server_port = int(self.server_address[1])

    class _OneShotHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            captured["path"] = self.path
            body = (
                b"<!doctype html><html><body style='font-family:system-ui;background:#0a0d13;color:#e6ecf5;padding:2rem'>"
                b"<h3>Clobr Charts OAuth2 Callback Received</h3>"
                b"<p>Temporary loopback listener closed. You may close this browser tab.</p></body></html>"
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def address_string(self) -> str:
            return str(self.client_address[0])

        def log_message(self, fmt: str, *args: Any) -> None:
            return

    httpd = _FastLoopbackHTTPServer(
        (bind_host, int(port)), _OneShotHandler
    )
    httpd.timeout = timeout
    bound_port = int(httpd.server_address[1])
    if ready_callback is not None:
        ready_callback(bound_port)
    try:
        httpd.handle_request()
    finally:
        httpd.server_close()

    if not captured["path"]:
        raise TimeoutError("Timed out waiting for OAuth2 loopback callback")
    raw_path = str(captured["path"])
    path_only, _, query_only = raw_path.partition("?")
    full_cb = urllib.parse.urlunsplit(("http", f"127.0.0.1:{bound_port}", path_only, query_only, ""))
    code, got_state = extract_auth_code_and_state(full_cb)
    if expected_state is not None:
        if not got_state or not hmac.compare_digest(got_state, expected_state):
            raise ValueError("OAuth2 state mismatch on loopback callback")
    return code, got_state, bound_port


def _default_http_transport(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    form_data: Optional[Dict[str, str]] = None,
    timeout: float = 12.0,
) -> Dict[str, Any]:
    body_bytes = urllib.parse.urlencode(form_data).encode("utf-8") if form_data is not None else None
    req = urllib.request.Request(url, data=body_bytes, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class SchwabConfigurator:
    def __init__(
        self,
        config_path: Optional[Path] = None,
        transport: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> None:
        default_dir = Path(os.environ.get("CLOBR_CHARTS_HOME") or (Path.home() / ".clobr_charts"))
        self.config_path = Path(config_path) if config_path is not None else (default_dir / "schwab_config.json")
        self.transport = transport or _default_http_transport

    def _read_raw(self) -> Dict[str, Any]:
        if not self.config_path.is_file():
            return {}
        try:
            obj = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(obj, dict) and "dpapi_sealed" in obj and os.name == "nt":
                unsealed = _dpapi_unseal_optional(str(obj["dpapi_sealed"]))
                if unsealed:
                    return json.loads(unsealed.decode("utf-8"))
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    def _write_raw(self, data: Dict[str, Any]) -> None:
        parent = self.config_path.parent
        parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            with contextlib.suppress(OSError):
                os.chmod(str(parent), 0o700)
        else:
            apply_windows_owner_acl(parent)

        payload_bytes = json.dumps(data, indent=2, sort_keys=True).encode("utf-8")
        if os.name == "nt":
            sealed = _dpapi_seal_optional(payload_bytes)
            if sealed:
                payload_bytes = json.dumps({"dpapi_sealed": sealed}, indent=2).encode("utf-8")

        tmp = self.config_path.with_suffix(f".tmp.{os.getpid()}.{secrets.token_hex(4)}")
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, payload_bytes)
            os.fsync(fd)
        finally:
            os.close(fd)
        if os.name != "nt":
            os.chmod(str(tmp), 0o600)
        tmp.replace(self.config_path)
        if os.name != "nt":
            os.chmod(str(self.config_path), 0o600)
        else:
            apply_windows_owner_acl(self.config_path)

    def save_app_credentials(
        self,
        app_key: str,
        app_secret: str,
        callback_url: str = DEFAULT_CALLBACK_URL,
        prefer_live: bool = True,
    ) -> Dict[str, Any]:
        key_c = (app_key or "").strip()
        sec_c = (app_secret or "").strip()
        cb_c = validate_loopback_callback_url(callback_url or DEFAULT_CALLBACK_URL)
        if not key_c or not sec_c:
            raise ValueError("Both Schwab App Key and App Secret are required")
        cur = self._read_raw()
        fresh_state = secrets.token_urlsafe(24)
        now = int(time.time())
        cur.update({
            "app_key": key_c,
            "app_secret": sec_c,
            "callback_url": cb_c,
            "prefer_live": bool(prefer_live),
            "pending_oauth_state": fresh_state,
            "pending_oauth_state_ts": now,
            "updated_at": now,
        })
        self._write_raw(cur)
        return self.public_status()

    def issue_oauth_state(self) -> str:
        cur = self._read_raw()
        if not (cur.get("app_key") and cur.get("app_secret")):
            raise ValueError("Save your Schwab App Key and App Secret first")
        nonce = secrets.token_urlsafe(24)
        cur["pending_oauth_state"] = nonce
        cur["pending_oauth_state_ts"] = int(time.time())
        self._write_raw(cur)
        return nonce

    def set_feed_mode(self, prefer_live: bool) -> Dict[str, Any]:
        cur = self._read_raw()
        cur["prefer_live"] = bool(prefer_live)
        self._write_raw(cur)
        return self.public_status()

    def wipe_credentials(self) -> Dict[str, Any]:
        if self.config_path.exists():
            self.config_path.unlink()
        return self.public_status()

    def build_authorize_url(self, state: Optional[str] = None) -> str:
        cur = self._read_raw()
        app_key = (cur.get("app_key") or "").strip()
        callback_url = validate_loopback_callback_url(cur.get("callback_url") or DEFAULT_CALLBACK_URL)
        if not app_key:
            raise ValueError("Save your Schwab App Key first before generating the authorization link")
        eff_state = (state or "").strip()
        if not eff_state:
            now = int(time.time())
            saved_state = str(cur.get("pending_oauth_state") or "").strip()
            saved_ts = int(cur.get("pending_oauth_state_ts") or 0)
            if saved_state and (now - saved_ts) < OAUTH_STATE_TTL_SEC:
                eff_state = saved_state
            else:
                eff_state = secrets.token_urlsafe(24)
                cur["pending_oauth_state"] = eff_state
                cur["pending_oauth_state_ts"] = now
                self._write_raw(cur)
        qs = urllib.parse.urlencode({
            "response_type": "code",
            "client_id": app_key,
            "redirect_uri": callback_url,
            "state": eff_state,
        })
        return f"{SCHWAB_AUTH_BASE}?{qs}"

    def _basic_auth_header(self, app_key: str, app_secret: str) -> str:
        tok = base64.b64encode(f"{app_key}:{app_secret}".encode("utf-8")).decode("ascii")
        return f"Basic {tok}"

    def exchange_callback_for_tokens(self, callback_url_or_code: str, require_state: bool = False) -> Dict[str, Any]:
        cur = self._read_raw()
        app_key = (cur.get("app_key") or "").strip()
        app_secret = (cur.get("app_secret") or "").strip()
        callback_url = validate_loopback_callback_url(cur.get("callback_url") or DEFAULT_CALLBACK_URL)
        if not app_key or not app_secret:
            raise ValueError("Schwab App Key and App Secret must be saved before exchanging an OAuth code")

        code, got_state = extract_auth_code_and_state(callback_url_or_code)
        expected_state = str(cur.get("pending_oauth_state") or "").strip()
        state_ts = int(cur.get("pending_oauth_state_ts") or 0)
        now = int(time.time())

        if require_state and not got_state:
            raise ValueError("Callback URL is missing required OAuth2 state parameter")
        if got_state is not None:
            if not expected_state or (now - state_ts) > OAUTH_STATE_TTL_SEC:
                raise ValueError("OAuth2 state nonce expired or missing; reopen the Schwab Login Tab")
            if not hmac.compare_digest(got_state, expected_state):
                raise ValueError("OAuth2 state parameter mismatch (CSRF guard triggered)")

        resp = self.transport(
            SCHWAB_TOKEN_URL,
            method="POST",
            headers={
                "Authorization": self._basic_auth_header(app_key, app_secret),
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            form_data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": callback_url,
            },
        )
        now = int(time.time())
        expires_in = int(resp.get("expires_in") or 1800)
        cur.pop("pending_oauth_state", None)
        cur.pop("pending_oauth_state_ts", None)
        cur.update({
            "access_token": resp["access_token"],
            "refresh_token": resp.get("refresh_token") or cur.get("refresh_token") or "",
            "token_type": resp.get("token_type") or "Bearer",
            "expires_at": now + expires_in,
            "refresh_obtained_at": now,
            "prefer_live": True,
        })
        self._write_raw(cur)
        return self.public_status()

    def ensure_valid_access_token(self) -> str:
        cur = self._read_raw()
        access = (cur.get("access_token") or "").strip()
        expires_at = int(cur.get("expires_at") or 0)
        now = int(time.time())
        if access and now + 60 < expires_at:
            return access

        refresh = (cur.get("refresh_token") or "").strip()
        refresh_obtained_at = int(cur.get("refresh_obtained_at") or 0)
        app_key = (cur.get("app_key") or "").strip()
        app_secret = (cur.get("app_secret") or "").strip()
        if not (refresh and app_key and app_secret):
            raise RuntimeError("Schwab OAuth2 token missing or expired and no refresh token is configured")
        if refresh_obtained_at > 0 and now >= (refresh_obtained_at + REFRESH_TOKEN_TTL_SEC):
            raise RuntimeError("7-day Schwab OAuth2 refresh token window expired; re-authorize in Configurator")

        resp = self.transport(
            SCHWAB_TOKEN_URL,
            method="POST",
            headers={
                "Authorization": self._basic_auth_header(app_key, app_secret),
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            form_data={
                "grant_type": "refresh_token",
                "refresh_token": refresh,
            },
        )
        expires_in = int(resp.get("expires_in") or 1800)
        cur["access_token"] = resp["access_token"]
        if resp.get("refresh_token") and resp["refresh_token"] != refresh:
            cur["refresh_token"] = resp["refresh_token"]
        cur["expires_at"] = now + expires_in
        self._write_raw(cur)
        return str(cur["access_token"])

    def public_status(self) -> Dict[str, Any]:
        cur = self._read_raw()
        now = int(time.time())
        has_creds = bool(cur.get("app_key") and cur.get("app_secret"))
        has_token = bool(cur.get("access_token") or cur.get("refresh_token"))
        expires_at = int(cur.get("expires_at") or 0)
        refresh_obtained_at = int(cur.get("refresh_obtained_at") or 0)
        refresh_expires_at = (refresh_obtained_at + REFRESH_TOKEN_TTL_SEC) if (has_token and refresh_obtained_at > 0) else 0
        refresh_remaining_sec = max(0, refresh_expires_at - now) if refresh_expires_at > 0 else 0
        refresh_expired = bool(has_token and refresh_expires_at > 0 and refresh_remaining_sec == 0)

        if refresh_expires_at > 0 and not refresh_expired:
            days = refresh_remaining_sec // 86400
            hours = (refresh_remaining_sec % 86400) // 3600
            mins = (refresh_remaining_sec % 3600) // 60
            countdown_label = f"{days}d {hours}h {mins}m remaining (7-day Schwab OAuth2 window)"
        elif refresh_expired:
            countdown_label = "Expired (7-day Schwab refresh token window elapsed — re-authorize)"
        else:
            countdown_label = "Not yet authorized (Schwab refresh tokens expire every 7 days)"

        prefer_live = bool(cur.get("prefer_live", True))
        active_source = "schwab_live" if (has_creds and has_token and prefer_live and not refresh_expired) else "demo_offline"
        auth_url = ""
        if has_creds:
            try:
                auth_url = self.build_authorize_url()
            except Exception:
                auth_url = ""
        return {
            "configured_credentials": has_creds,
            "authorized_tokens": has_token,
            "prefer_live": prefer_live,
            "active_source": active_source,
            "app_key_masked": mask_secret(str(cur.get("app_key") or "")),
            "app_secret_masked": mask_secret(str(cur.get("app_secret") or "")),
            "callback_url": str(cur.get("callback_url") or DEFAULT_CALLBACK_URL),
            "token_expires_at": expires_at,
            "refresh_token_ttl_seconds": REFRESH_TOKEN_TTL_SEC,
            "refresh_expires_at": refresh_expires_at,
            "refresh_remaining_seconds": refresh_remaining_sec,
            "refresh_expired": refresh_expired,
            "refresh_countdown_label": countdown_label,
            "authorize_url": auth_url,
            "storage_path": str(self.config_path),
            "regulatory_notice": (
                "Clobr Charts is not affiliated with, endorsed by, or sponsored by The Charles Schwab Corporation. "
                "For educational analysis only — not investment, brokerage, or options-trading advice."
            ),
        }

    @staticmethod
    def _tf_to_schwab_params(timeframe: str) -> Dict[str, str]:
        tf = (timeframe or "5m").strip()
        mapping = {
            "1m": {"periodType": "day", "period": "2", "frequencyType": "minute", "frequency": "1"},
            "5m": {"periodType": "day", "period": "5", "frequencyType": "minute", "frequency": "5"},
            "15m": {"periodType": "day", "period": "10", "frequencyType": "minute", "frequency": "15"},
            "1H": {"periodType": "month", "period": "1", "frequencyType": "minute", "frequency": "30"},
            "1D": {"periodType": "year", "period": "1", "frequencyType": "daily", "frequency": "1"},
        }
        return mapping.get(tf, mapping["5m"])

    def get_candles(self, symbol: str, timeframe: str = "5m", force_demo: bool = False) -> Tuple[List[Dict[str, Any]], str, Optional[str]]:
        sym = (symbol or "SPY").upper().strip()
        st = self.public_status()
        if force_demo or st["active_source"] != "schwab_live":
            return generate_demo_candles(sym, timeframe=timeframe), "demo_offline", None

        try:
            token = self.ensure_valid_access_token()
            params = {"symbol": sym, "needExtendedHoursData": "false", **self._tf_to_schwab_params(timeframe)}
            url = f"{SCHWAB_MD_BASE}/pricehistory?{urllib.parse.urlencode(params)}"
            payload = self.transport(
                url,
                method="GET",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            )
            raw_list = payload.get("candles") or []
            norm: List[Dict[str, Any]] = []
            for c in raw_list[-240:]:
                norm.append({
                    "t": int(int(c["datetime"]) // 1000),
                    "o": round(float(c["open"]), 4),
                    "h": round(float(c["high"]), 4),
                    "l": round(float(c["low"]), 4),
                    "c": round(float(c["close"]), 4),
                    "v": int(c.get("volume") or 0),
                })
            if norm:
                return norm, "schwab_live", None
            return generate_demo_candles(sym, timeframe=timeframe), "demo_fallback", "Schwab returned 0 candles; showing offline feed"
        except Exception as exc:
            return generate_demo_candles(sym, timeframe=timeframe), "demo_fallback", f"Schwab live fetch error ({exc}); showing offline feed"

    def get_parity_chain(self, symbol: str, dte_days: int = 21, force_demo: bool = False) -> Tuple[Dict[str, Any], str, Optional[str]]:
        sym = (symbol or "SPY").upper().strip()
        st = self.public_status()
        if force_demo or st["active_source"] != "schwab_live":
            return generate_demo_option_chain(sym, dte_days=dte_days), "demo_offline", None

        try:
            token = self.ensure_valid_access_token()
            qs = urllib.parse.urlencode({"symbol": sym, "contractType": "ALL", "strikeCount": "11", "includeUnderlyingQuote": "true"})
            payload = self.transport(
                f"{SCHWAB_MD_BASE}/chains?{qs}",
                method="GET",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            )
            spot = float((payload.get("underlying") or {}).get("mark") or payload.get("underlyingPrice") or 0.0)
            call_map = payload.get("callExpDateMap") or {}
            put_map = payload.get("putExpDateMap") or {}
            if spot > 0.0 and call_map and put_map:
                exp_key = sorted(call_map.keys())[0]
                actual_dte = int(exp_key.split(":")[1]) if ":" in exp_key else dte_days
                c_strikes = call_map.get(exp_key) or {}
                p_strikes = put_map.get(exp_key) or {}
                paired: List[Dict[str, float]] = []
                for sk in sorted(set(c_strikes.keys()) & set(p_strikes.keys()), key=lambda x: float(x)):
                    c0 = c_strikes[sk][0]
                    p0 = p_strikes[sk][0]
                    c_mid = float(c0.get("mark") or ((float(c0.get("bid", 0)) + float(c0.get("ask", 0))) * 0.5))
                    p_mid = float(p0.get("mark") or ((float(p0.get("bid", 0)) + float(p0.get("ask", 0))) * 0.5))
                    paired.append({"strike": float(sk), "call_mid": max(0.01, c_mid), "put_mid": max(0.01, p_mid)})
                if paired:
                    return compute_put_call_parity_table(spot, actual_dte, 0.043, paired), "schwab_live", None
            return generate_demo_option_chain(sym, dte_days=dte_days), "demo_fallback", "Schwab chain empty; showing offline parity table"
        except Exception as exc:
            return generate_demo_option_chain(sym, dte_days=dte_days), "demo_fallback", f"Schwab chain error ({exc}); showing offline parity table"
