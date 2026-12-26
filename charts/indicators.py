"""Technical Indicators, Put-Call Parity Skew Analytics & Deterministic Demo Feed for Charts v1.0.1 (Made by Clobr)."""
from __future__ import annotations

import hashlib
import math
import random
from typing import Any, Dict, Iterable, List, Optional, Sequence

try:
    import numpy as np  # type: ignore
except Exception:
    np = None  # type: ignore


def _as_floats(values: Iterable[Any]) -> List[float]:
    return [float(v) for v in values]


def compute_sma(values: Sequence[float], period: int) -> List[Optional[float]]:
    arr = _as_floats(values)
    n = len(arr)
    p = max(1, int(period))
    out: List[Optional[float]] = [None] * n
    if n < p:
        return out
    running = sum(arr[:p])
    out[p - 1] = round(running / float(p), 4)
    for i in range(p, n):
        running += arr[i] - arr[i - p]
        out[i] = round(running / float(p), 4)
    return out


def compute_ema(values: Sequence[float], period: int) -> List[Optional[float]]:
    arr = _as_floats(values)
    n = len(arr)
    p = max(1, int(period))
    out: List[Optional[float]] = [None] * n
    if n == 0:
        return out
    k = 2.0 / float(p + 1)
    ema = arr[0]
    out[0] = round(ema, 4)
    for i in range(1, n):
        ema = arr[i] * k + ema * (1.0 - k)
        out[i] = round(ema, 4)
    return out


def compute_vwap(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float], volumes: Sequence[float]) -> List[Optional[float]]:
    hs, ls, cs, vs = _as_floats(highs), _as_floats(lows), _as_floats(closes), _as_floats(volumes)
    out: List[Optional[float]] = []
    cum_pv = 0.0
    cum_v = 0.0
    for h, l, c, v in zip(hs, ls, cs, vs):
        tp = (h + l + c) / 3.0
        vol = max(v, 1.0)
        cum_pv += tp * vol
        cum_v += vol
        out.append(round(cum_pv / cum_v, 4))
    return out


def compute_bollinger_bands(
    closes: Sequence[float],
    period: int = 20,
    num_std: float = 2.0,
) -> Dict[str, List[Optional[float]]]:
    arr = _as_floats(closes)
    n = len(arr)
    p = max(2, int(period))
    mid: List[Optional[float]] = [None] * n
    upper: List[Optional[float]] = [None] * n
    lower: List[Optional[float]] = [None] * n
    for i in range(p - 1, n):
        win = arr[i - p + 1 : i + 1]
        m = sum(win) / float(p)
        var = sum((x - m) ** 2 for x in win) / float(p)
        sd = math.sqrt(var)
        mid[i] = round(m, 4)
        upper[i] = round(m + num_std * sd, 4)
        lower[i] = round(m - num_std * sd, 4)
    return {"mid": mid, "upper": upper, "lower": lower}


def compute_rsi(closes: Sequence[float], period: int = 14) -> List[Optional[float]]:
    arr = _as_floats(closes)
    n = len(arr)
    p = max(2, int(period))
    out: List[Optional[float]] = [None] * n
    if n <= p:
        return out
    deltas = [arr[i + 1] - arr[i] for i in range(n - 1)]
    gains = [d if d > 0.0 else 0.0 for d in deltas]
    losses = [-d if d < 0.0 else 0.0 for d in deltas]

    avg_gain = sum(gains[:p]) / float(p)
    avg_loss = sum(losses[:p]) / float(p)
    out[p] = 100.0 if avg_loss == 0.0 else round(100.0 - (100.0 / (1.0 + avg_gain / avg_loss)), 2)

    for i in range(p, len(deltas)):
        avg_gain = (avg_gain * (p - 1) + gains[i]) / float(p)
        avg_loss = (avg_loss * (p - 1) + losses[i]) / float(p)
        out[i + 1] = 100.0 if avg_loss == 0.0 else round(100.0 - (100.0 / (1.0 + avg_gain / avg_loss)), 2)
    return out


def compute_macd(
    closes: Sequence[float],
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> Dict[str, List[Optional[float]]]:
    arr = _as_floats(closes)
    if not arr:
        return {"macd": [], "signal": [], "hist": []}
    ema_fast = [float(x or 0.0) for x in compute_ema(arr, fast)]
    ema_slow = [float(x or 0.0) for x in compute_ema(arr, slow)]
    macd_line = [f - s for f, s in zip(ema_fast, ema_slow)]
    sig_line = [float(x or 0.0) for x in compute_ema(macd_line, signal)]
    hist = [m - s for m, s in zip(macd_line, sig_line)]
    return {
        "macd": [round(x, 4) for x in macd_line],
        "signal": [round(x, 4) for x in sig_line],
        "hist": [round(x, 4) for x in hist],
    }


def enrich_candles_with_indicators(candles: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not candles:
        return {"candles": [], "indicators": {}}
    highs = [float(c["h"]) for c in candles]
    lows = [float(c["l"]) for c in candles]
    closes = [float(c["c"]) for c in candles]
    vols = [float(c["v"]) for c in candles]
    return {
        "candles": candles,
        "indicators": {
            "ema9": compute_ema(closes, 9),
            "ema21": compute_ema(closes, 21),
            "ema50": compute_ema(closes, 50),
            "vwap": compute_vwap(highs, lows, closes, vols),
            "bollinger": compute_bollinger_bands(closes, 20, 2.0),
            "rsi14": compute_rsi(closes, 14),
            "macd": compute_macd(closes, 12, 26, 9),
        },
    }


def compute_put_call_parity_table(
    spot: float,
    dte_days: int,
    risk_free_rate: float,
    strikes: List[Dict[str, float]],
) -> Dict[str, Any]:
    t_years = max(float(dte_days), 0.5) / 365.0
    disc = math.exp(-float(risk_free_rate) * t_years)
    inv_disc = 1.0 / disc
    theo_fwd = float(spot) * inv_disc

    rows: List[Dict[str, Any]] = []
    for row in strikes:
        k = float(row["strike"])
        call_mid = float(row["call_mid"])
        put_mid = float(row["put_mid"])
        lhs = call_mid - put_mid
        rhs = float(spot) - k * disc
        parity_gap = lhs - rhs
        implied_fwd = k + inv_disc * lhs
        basis_bps = ((implied_fwd - theo_fwd) / max(theo_fwd, 1e-6)) * 10000.0
        rows.append({
            "strike": round(k, 2),
            "call_mid": round(call_mid, 2),
            "put_mid": round(put_mid, 2),
            "c_minus_p": round(lhs, 3),
            "theo_s_minus_pv_k": round(rhs, 3),
            "parity_residual": round(parity_gap, 3),
            "implied_forward": round(implied_fwd, 2),
            "basis_bps": round(basis_bps, 2),
        })

    avg_fwd = (sum(r["implied_forward"] for r in rows) / float(len(rows))) if rows else round(theo_fwd, 2)
    return {
        "spot": round(float(spot), 2),
        "dte_days": int(dte_days),
        "risk_free_rate": round(float(risk_free_rate), 4),
        "theoretical_forward": round(theo_fwd, 2),
        "consensus_implied_forward": round(avg_fwd, 2),
        "regulatory_notice": (
            "Independent open-source educational analytics tool. Not affiliated with or endorsed by "
            "The Charles Schwab Corporation, and nothing displayed constitutes investment or options-trading advice."
        ),
        "rows": rows,
    }


_DEMO_BASES = {
    "SPY": 605.0,
    "QQQ": 532.0,
    "NVDA": 146.0,
    "AAPL": 248.0,
    "MSFT": 452.0,
    "AMD": 134.0,
    "TSLA": 392.0,
    "IBIT": 58.0,
}

_TF_STEP_SEC = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "1H": 3600,
    "1D": 86400,
}


def generate_demo_candles(symbol: str, timeframe: str = "5m", bars: int = 160) -> List[Dict[str, Any]]:
    sym = symbol.upper().strip() or "SPY"
    base = _DEMO_BASES.get(sym, 100.0 + (sum(ord(c) for c in sym) % 250))
    step_s = _TF_STEP_SEC.get(timeframe, 300)
    seed_int = int.from_bytes(hashlib.sha256(f"clobr-charts-demo:{sym}:{timeframe}".encode("utf-8")).digest()[:8], "little")

    anchor_ts = 1766246400
    start_ts = anchor_ts - bars * step_s
    vol_scale = 0.0022 if step_s <= 900 else (0.0055 if step_s <= 3600 else 0.013)

    if np is not None:
        rng = np.random.default_rng(seed_int)
        norm_fn = lambda s: float(rng.normal(0.0, s))
        logn_fn = lambda: float(rng.lognormal(mean=11.4, sigma=0.45))
    else:
        py_rng = random.Random(seed_int)
        norm_fn = lambda s: py_rng.gauss(0.0, s)
        logn_fn = lambda: math.exp(py_rng.gauss(11.4, 0.45))

    price = float(base) * 0.975
    out: List[Dict[str, Any]] = []
    for i in range(bars):
        drift = 0.00018 * math.sin(i / 17.0) + 0.00012
        ret = drift + norm_fn(vol_scale)
        o = price
        c = max(1.0, o * (1.0 + ret))
        wick_up = abs(norm_fn(vol_scale * 0.65)) * o
        wick_dn = abs(norm_fn(vol_scale * 0.65)) * o
        h = max(o, c) + wick_up
        l = max(0.5, min(o, c) - wick_dn)
        vol = int(max(12000, logn_fn() * (1.0 + 140.0 * abs(ret))))
        out.append({
            "t": int(start_ts + i * step_s),
            "o": round(o, 2),
            "h": round(h, 2),
            "l": round(l, 2),
            "c": round(c, 2),
            "v": vol,
        })
        price = c
    return out


def generate_demo_option_chain(symbol: str, dte_days: int = 21, risk_free_rate: float = 0.043) -> Dict[str, Any]:
    candles = generate_demo_candles(symbol, "5m", bars=60)
    spot = float(candles[-1]["c"])
    step = 1.0 if spot < 120.0 else (2.5 if spot < 300.0 else 5.0)
    center = round(spot / step) * step
    t_years = max(float(dte_days), 1.0) / 365.0
    sigma = 0.24
    disc = math.exp(-risk_free_rate * t_years)

    def _norm_cdf(x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    strikes: List[Dict[str, float]] = []
    for offset in range(-5, 6):
        k = max(step, center + offset * step)
        d1 = (math.log(spot / k) + (risk_free_rate + 0.5 * sigma * sigma) * t_years) / (sigma * math.sqrt(t_years))
        d2 = d1 - sigma * math.sqrt(t_years)
        call_px = spot * _norm_cdf(d1) - k * disc * _norm_cdf(d2)
        put_px = k * disc * _norm_cdf(-d2) - spot * _norm_cdf(-d1)
        micro = 0.02 * math.sin(offset * 0.9)
        strikes.append({
            "strike": k,
            "call_mid": max(0.01, call_px + micro),
            "put_mid": max(0.01, put_px - micro),
        })
    return compute_put_call_parity_table(spot=spot, dte_days=dte_days, risk_free_rate=risk_free_rate, strikes=strikes)
