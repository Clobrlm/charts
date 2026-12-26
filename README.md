# Charts (`v1.0.1`)

**Made by Clobr** (`clobr.org` · `clobrlm.com`)

**Clean-room open-source multi-pane candlestick, technical indicator, and Options Put-Call Parity charting workspace with a built-in, bring-your-own-credentials Charles Schwab OAuth2 Market Data Configurator.**

Works out of the box in **Offline Demo Feed** mode (`127.0.0.1:8780`) and upgrades seamlessly to live Charles Schwab Market Data v1 (`pricehistory` & `chains`) once you connect your own developer credentials.

## Highlights

- **High-DPI Multi-Pane HTML5 Canvas Charting**: Candlesticks, volume underlay, `EMA (9, 21, 50)`, `VWAP`, `Bollinger Bands (20, 2σ)`, `RSI (14)`, and `MACD (12, 26, 9)` with scroll-wheel zoom, click-drag pan, and live crosshair OHLCV inspection across `1m`, `5m`, `15m`, `1H`, and `1D` timeframes.
- **Options Put-Call Parity & Implied Forward Analyzer**: Computes $C - P$ vs. $S - K e^{-rT}$, implied forward price $F_{\text{impl}} = K + e^{rT}(C - P)$, parity residuals, and basis (bps) across option strikes.
- **Simple In-App Charles Schwab Data Configurator**:
  - **Zero bundled secrets**: You supply your own Charles Schwab Developer Portal *Market Data Production* `App Key` and `App Secret`.
  - **Owner-only `0600` local storage**: Credentials and tokens are stored outside the repo at `~/.clobr_charts/schwab_config.json` with `rw-------` POSIX permissions and masked in all API responses.
  - **Automatic `%40` callback decoding & OAuth2 refresh**: Paste the full redirected browser callback URL (`?code=...`) directly into Step 2—Charts automatically URL-decodes Schwab's `%40` suffix, exchanges the authorization code, and auto-refreshes expiring bearer tokens.

## Quick Start

```bash
pip install -r requirements.txt
python3 charts_app.py
```

Run air-gap verification and unit tests:

```bash
python3 scripts/airgap_audit.py .
python3 -m unittest discover -s tests -v
python3 charts_app.py --self-test
```

## License

MIT License · Copyright (c) 2026 **Clobr Contributors** (`clobr.org` · `clobrlm.com`)
