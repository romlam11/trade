from typing import Literal

from pydantic import BaseModel, Field


class Candle(BaseModel):
    time: int
    open: float
    high: float
    low: float
    close: float
    tick_volume: int


class Tick(BaseModel):
    bid: float
    ask: float
    spread: float
    time: int


class KeyLevel(BaseModel):
    price: float
    type: Literal["support", "resistance"]
    note: str


class AnalyzeResponse(BaseModel):
    up_prob: float = Field(ge=0.0, le=1.0)
    down_prob: float = Field(ge=0.0, le=1.0)
    reasoning: str
    key_levels: list[KeyLevel]
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0


class FeatureSummary(BaseModel):
    last_close: float
    ema20: float
    ema50: float
    ema200: float
    rsi14: float
    macd: float
    macd_signal: float
    macd_hist: float
    atr14: float
    recent_swing_highs: list[float]
    recent_swing_lows: list[float]
    price_vs_ema: dict[str, str]
