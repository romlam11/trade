import pandas as pd
import pandas_ta as ta

from app.schemas import FeatureSummary


def _swings(df: pd.DataFrame, side: str, lookback: int = 2, limit: int = 3) -> list[float]:
    col = "high" if side == "high" else "low"
    values = df[col].values
    swings: list[float] = []
    for i in range(len(values) - lookback - 1, lookback - 1, -1):
        window = values[i - lookback : i + lookback + 1]
        pivot = values[i]
        if side == "high" and pivot == window.max() and (window == pivot).sum() == 1:
            swings.append(float(pivot))
        elif side == "low" and pivot == window.min() and (window == pivot).sum() == 1:
            swings.append(float(pivot))
        if len(swings) >= limit:
            break
    return swings


def compute(df: pd.DataFrame) -> FeatureSummary:
    if len(df) < 200:
        raise ValueError(f"need at least 200 bars for EMA200, got {len(df)}")

    close = df["close"]
    ema20 = ta.ema(close, length=20).iloc[-1]
    ema50 = ta.ema(close, length=50).iloc[-1]
    ema200 = ta.ema(close, length=200).iloc[-1]
    rsi14 = ta.rsi(close, length=14).iloc[-1]
    macd_df = ta.macd(close, fast=12, slow=26, signal=9)
    atr14 = ta.atr(df["high"], df["low"], close, length=14).iloc[-1]

    last_close = float(close.iloc[-1])

    def pos(ref: float) -> str:
        return "above" if last_close > ref else "below"

    return FeatureSummary(
        last_close=last_close,
        ema20=float(ema20),
        ema50=float(ema50),
        ema200=float(ema200),
        rsi14=float(rsi14),
        macd=float(macd_df["MACD_12_26_9"].iloc[-1]),
        macd_signal=float(macd_df["MACDs_12_26_9"].iloc[-1]),
        macd_hist=float(macd_df["MACDh_12_26_9"].iloc[-1]),
        atr14=float(atr14),
        recent_swing_highs=_swings(df, "high"),
        recent_swing_lows=_swings(df, "low"),
        price_vs_ema={"ema20": pos(ema20), "ema50": pos(ema50), "ema200": pos(ema200)},
    )
