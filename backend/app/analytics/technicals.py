"""Technical & micro-trend analysis engine for 6-12M positional investing."""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from app.models.schemas import TechnicalMetrics


def _compute_rsi(series: pd.Series, period: int = 14) -> Optional[float]:
    if len(series) < period + 2:
        return None
    delta = series.diff()
    gain = delta.clip(lower=0.0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = (-delta.clip(upper=0.0)).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    last_gain = float(gain.iloc[-1])
    last_loss = float(loss.iloc[-1])
    if last_loss == 0 and last_gain == 0:
        return 50.0
    if last_loss == 0:
        return 100.0
    rs = last_gain / last_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 1)


def _compute_atr(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    if len(df) < period + 2:
        return None
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    tr = pd.concat([(high - low), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    val = float(atr.iloc[-1])
    return round(val, 2) if not np.isnan(val) else None


def analyze_technicals(df: pd.DataFrame, nifty_3m_return: float = 0.0) -> TechnicalMetrics:
    closes = df["Close"].dropna()
    ltp = float(closes.iloc[-1])
    prev_close = float(closes.iloc[-2]) if len(closes) >= 2 else ltp
    day_chg = ((ltp - prev_close) / prev_close) * 100.0 if prev_close else 0.0

    dma_50 = round(float(closes.tail(50).mean()), 2) if len(closes) >= 50 else None
    dma_200 = round(float(closes.tail(200).mean()), 2) if len(closes) >= 180 else None
    rsi_14 = _compute_rsi(closes, 14)
    atr_14 = _compute_atr(df, 14)
    atr_pct = round((atr_14 / ltp) * 100.0, 2) if (atr_14 and ltp > 0) else None

    # MACD (12, 26, 9)
    ema12 = closes.ewm(span=12, adjust=False).mean()
    ema26 = closes.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    macd_val = round(float(macd_line.iloc[-1]), 2)
    macd_sig = round(float(signal_line.iloc[-1]), 2)

    window_1y = closes.tail(min(252, len(closes)))
    high_52w = round(float(window_1y.max()), 2)
    low_52w = round(float(window_1y.min()), 2)
    pct_from_high = round(((ltp - high_52w) / high_52w) * 100.0, 2) if high_52w > 0 else 0.0

    def _ret(days: int) -> Optional[float]:
        if len(closes) <= days:
            return None
        base = float(closes.iloc[-days - 1])
        return round(((ltp - base) / base) * 100.0, 2) if base > 0 else None

    ret_1m = _ret(21)
    ret_3m = _ret(63)
    ret_6m = _ret(126)
    ret_1y = _ret(min(250, len(closes) - 1)) if len(closes) > 160 else None

    vol = df["Volume"].dropna()
    vol_ratio = None
    if len(vol) >= 25:
        avg20 = float(vol.tail(20).mean())
        avg5 = float(vol.tail(5).mean())
        if avg20 > 0:
            vol_ratio = round(avg5 / avg20, 2)

    rs_vs_nifty = round((ret_3m - nifty_3m_return), 2) if ret_3m is not None else None

    # Positional Technical Score (0-100) — favors clean uptrends & healthy pullbacks over parabolic blowoffs
    score = 50.0

    # Moving average structure (up to +/- 22 pts)
    if dma_50 and dma_200:
        if ltp > dma_50 > dma_200:
            score += 20.0
            trend_regime = "Primary Uptrend"
        elif ltp > dma_200 and ltp <= dma_50:
            score += 10.0
            trend_regime = "Healthy Pullback in Uptrend"
        elif ltp > dma_50 and dma_50 <= dma_200:
            score += 6.0
            trend_regime = "Early Reversal / Recovery"
        elif ltp < dma_50 < dma_200:
            score -= 18.0
            trend_regime = "Downtrend"
        else:
            score -= 6.0
            trend_regime = "Consolidating"
    elif dma_50:
        trend_regime = "Above 50DMA" if ltp > dma_50 else "Below 50DMA"
        score += 8.0 if ltp > dma_50 else -8.0
    else:
        trend_regime = "Consolidating"

    # RSI positional sweet spot (45–68 is ideal entry; >78 overbought; <32 oversold/weak)
    if rsi_14 is not None:
        if 48 <= rsi_14 <= 66:
            score += 10.0
        elif 40 <= rsi_14 < 48 or 66 < rsi_14 <= 74:
            score += 4.0
        elif rsi_14 > 78:
            score -= 7.0
        elif rsi_14 < 34:
            score -= 8.0

    # MACD momentum
    if macd_val > macd_sig:
        score += 6.0
    else:
        score -= 4.0

    # Relative strength vs Nifty 50 (3M)
    if rs_vs_nifty is not None:
        if rs_vs_nifty >= 8:
            score += 11.0
        elif rs_vs_nifty >= 2:
            score += 6.0
        elif rs_vs_nifty <= -10:
            score -= 11.0
        elif rs_vs_nifty <= -3:
            score -= 5.0

    # Proximity to 52W high (healthy leadership within -15% of high; severe drawdown < -35%)
    if -15.0 <= pct_from_high <= -1.0:
        score += 5.0
    elif pct_from_high < -35.0:
        score -= 8.0

    # Volatility sanity (excessive daily ATR% > 4.5% penalized for positional risk)
    if atr_pct is not None and atr_pct > 4.5:
        score -= 5.0

    score = round(max(5.0, min(98.0, score)), 1)

    return TechnicalMetrics(
        ltp=round(ltp, 2),
        prev_close=round(prev_close, 2),
        day_change_pct=round(day_chg, 2),
        dma_50=dma_50,
        dma_200=dma_200,
        rsi_14=rsi_14,
        macd=macd_val,
        macd_signal=macd_sig,
        atr_14=atr_14,
        atr_pct=atr_pct,
        high_52w=high_52w,
        low_52w=low_52w,
        pct_from_52w_high=pct_from_high,
        return_1m_pct=ret_1m,
        return_3m_pct=ret_3m,
        return_6m_pct=ret_6m,
        return_1y_pct=ret_1y,
        volume_ratio_20d=vol_ratio,
        relative_strength_vs_nifty_3m=rs_vs_nifty,
        trend_regime=trend_regime,
        technical_score=score,
    )
