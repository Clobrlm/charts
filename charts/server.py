"""FastAPI Loopback Server for Charts v1.0.1 (Made by Clobr) with Host/Origin/CSRF Anti-DNS-Rebinding."""
from __future__ import annotations

import hmac
from pathlib import Path
import secrets
from typing import Optional
import urllib.parse

from . import __maker__, __project__, __version__
from .indicators import enrich_candles_with_indicators
from .schwab_configurator import DEFAULT_CALLBACK_URL, LOOPBACK_HOSTS, SchwabConfigurator
from .ui import render_charts_html


def is_valid_loopback_host_header(host_header: str) -> bool:
    raw = (host_header or "").strip().lower()
    if not raw:
        return False
    if raw.startswith("["):
        host_only = raw.split("]", 1)[0].lstrip("[")
    else:
        host_only = raw.split(":", 1)[0]
    return host_only in LOOPBACK_HOSTS


def is_valid_loopback_origin(origin_header: str) -> bool:
    raw = (origin_header or "").strip()
    if not raw:
        return True
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        return False
    return (parsed.hostname or "").lower() in LOOPBACK_HOSTS


def verify_local_api_request(
    method: str,
    path: str,
    host_header: str,
    origin_header: str = "",
    csrf_header: str = "",
    expected_csrf: str = "",
) -> Optional[str]:
    if not is_valid_loopback_host_header(host_header):
        return "Forbidden Host header (loopback 127.0.0.1 or localhost required)"
    if method.upper() in ("POST", "PUT", "DELETE", "PATCH"):
        if not is_valid_loopback_origin(origin_header):
            return "Forbidden cross-origin request to loopback API"
        if path.startswith("/api/"):
            if not expected_csrf or not csrf_header or not hmac.compare_digest(csrf_header, expected_csrf):
                return "Missing or invalid X-Clobr-CSRF session token"
    return None


def create_app(config_path: Optional[Path] = None, csrf_token: Optional[str] = None):
    from fastapi import FastAPI, Request
    from fastapi.responses import HTMLResponse, JSONResponse

    cfg = SchwabConfigurator(config_path=config_path)
    tok = csrf_token or secrets.token_urlsafe(24)
    app = FastAPI(title="Charts — Made by Clobr", version=__version__, docs_url=None, redoc_url=None)
    app.state.schwab = cfg
    app.state.csrf_token = tok

    @app.middleware("http")
    async def loopback_rebinding_and_csrf_guard(request: Request, call_next):
        err = verify_local_api_request(
            method=request.method,
            path=request.url.path,
            host_header=request.headers.get("host", ""),
            origin_header=request.headers.get("origin", ""),
            csrf_header=request.headers.get("x-clobr-csrf", ""),
            expected_csrf=tok,
        )
        if err is not None:
            return JSONResponse({"ok": False, "error": err}, status_code=403)
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        return HTMLResponse(render_charts_html(tok))

    @app.get("/api/health")
    async def health() -> JSONResponse:
        st = cfg.public_status()
        return JSONResponse({
            "ok": True,
            "project": __project__,
            "maker": __maker__,
            "version": __version__,
            "active_source": st["active_source"],
        })

    @app.get("/api/candles")
    async def api_candles(symbol: str = "SPY", tf: str = "5m", demo: bool = False) -> JSONResponse:
        candles, source, note = cfg.get_candles(symbol=symbol, timeframe=tf, force_demo=demo)
        enriched = enrich_candles_with_indicators(candles)
        return JSONResponse({
            "ok": True,
            "symbol": symbol.upper().strip(),
            "timeframe": tf,
            "source": source,
            "note": note,
            **enriched,
        })

    @app.get("/api/options/parity")
    async def api_options_parity(symbol: str = "SPY", dte: int = 21, demo: bool = False) -> JSONResponse:
        parity, source, note = cfg.get_parity_chain(symbol=symbol, dte_days=dte, force_demo=demo)
        return JSONResponse({
            "ok": True,
            "symbol": symbol.upper().strip(),
            "source": source,
            "note": note,
            "parity": parity,
        })

    @app.get("/api/schwab/status")
    async def api_schwab_status() -> JSONResponse:
        return JSONResponse({"ok": True, **cfg.public_status()})

    @app.post("/api/schwab/save-credentials")
    async def api_schwab_save(request: Request) -> JSONResponse:
        body = await request.json()
        try:
            st = cfg.save_app_credentials(
                app_key=str(body.get("app_key") or ""),
                app_secret=str(body.get("app_secret") or ""),
                callback_url=str(body.get("callback_url") or DEFAULT_CALLBACK_URL),
            )
            return JSONResponse({"ok": True, **st})
        except Exception as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)

    @app.post("/api/schwab/exchange-code")
    async def api_schwab_exchange(request: Request) -> JSONResponse:
        body = await request.json()
        try:
            st = cfg.exchange_callback_for_tokens(str(body.get("callback_url_or_code") or ""))
            return JSONResponse({"ok": True, **st})
        except Exception as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)

    @app.post("/api/schwab/mode")
    async def api_schwab_mode(request: Request) -> JSONResponse:
        body = await request.json()
        st = cfg.set_feed_mode(bool(body.get("prefer_live", True)))
        return JSONResponse({"ok": True, **st})

    @app.post("/api/schwab/wipe")
    async def api_schwab_wipe() -> JSONResponse:
        return JSONResponse({"ok": True, **cfg.wipe_credentials()})

    return app
