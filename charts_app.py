#!/usr/bin/env python3
"""Standalone Launcher for Charts v1.0.1 — Made by Clobr (clobr.org)."""
from __future__ import annotations

import argparse
from pathlib import Path
import tempfile
import urllib.parse
import webbrowser

from charts import SchwabConfigurator, __maker__, __project__, __version__, validate_loopback_host
from charts.indicators import enrich_candles_with_indicators, generate_demo_candles, generate_demo_option_chain
from charts.server import verify_local_api_request


def run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="clobr_charts_selftest_") as td:
        cfg_file = Path(td) / "schwab_config.json"
        cfg = SchwabConfigurator(config_path=cfg_file)
        assert cfg.public_status()["active_source"] == "demo_offline"
        candles = generate_demo_candles("SPY", "5m", bars=90)
        enriched = enrich_candles_with_indicators(candles)
        assert len(enriched["candles"]) == 90
        assert enriched["indicators"]["rsi14"][-1] is not None
        parity = generate_demo_option_chain("SPY", dte_days=21)
        assert len(parity["rows"]) == 11
        assert verify_local_api_request("POST", "/api/schwab/wipe", "evil.example", "", "", "tok") is not None
        assert verify_local_api_request("POST", "/api/schwab/wipe", "127.0.0.1:8780", "", "tok", "tok") is None
    print(f"[CHARTS-SELFTEST-OK] {__project__} v{__version__} (Made by {__maker__})")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(prog="clobr-charts", description=f"Charts v{__version__} — Made by Clobr")
    ap.add_argument("-V", "--version", action="version", version=f"clobr-charts {__version__}")
    ap.add_argument("--host", default="127.0.0.1", help="Loopback bind host (strictly 127.0.0.1 or localhost)")
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--config", default="", help="Optional custom path to schwab_config.json")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        raise SystemExit(run_self_test())

    bind_host = validate_loopback_host(args.host)
    import uvicorn
    from charts.server import create_app

    cfg_path = Path(args.config).expanduser() if args.config else None
    app = create_app(config_path=cfg_path)
    if not args.no_browser:
        webbrowser.open_new_tab(urllib.parse.urlunsplit(("http", f"127.0.0.1:{args.port}", "", "", "")))
    uvicorn.run(app, host=bind_host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
