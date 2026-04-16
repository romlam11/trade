import threading

import MetaTrader5 as mt5
import pandas as pd

_lock = threading.Lock()
_initialized = False


class MT5Error(RuntimeError):
    pass


def initialize(symbol: str) -> None:
    global _initialized
    with _lock:
        if _initialized:
            return
        if not mt5.initialize():
            raise MT5Error(f"mt5.initialize() failed: {mt5.last_error()}")
        if not mt5.symbol_select(symbol, True):
            raise MT5Error(f"symbol_select({symbol!r}) failed: {mt5.last_error()}")
        _initialized = True


def shutdown() -> None:
    global _initialized
    with _lock:
        if _initialized:
            mt5.shutdown()
            _initialized = False


def get_candles(symbol: str, timeframe: int = mt5.TIMEFRAME_M5, n: int = 576) -> pd.DataFrame:
    with _lock:
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, n)
    if rates is None or len(rates) == 0:
        raise MT5Error(f"copy_rates_from_pos({symbol!r}) returned empty: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    return df[["time", "open", "high", "low", "close", "tick_volume"]]


def get_tick(symbol: str) -> dict:
    with _lock:
        tick = mt5.symbol_info_tick(symbol)
        info = mt5.symbol_info(symbol)
    if tick is None:
        raise MT5Error(f"symbol_info_tick({symbol!r}) returned None: {mt5.last_error()}")
    spread = (tick.ask - tick.bid) if tick.ask and tick.bid else 0.0
    return {
        "bid": float(tick.bid),
        "ask": float(tick.ask),
        "spread": float(spread),
        "time": int(tick.time),
        "digits": int(info.digits) if info else 2,
    }
