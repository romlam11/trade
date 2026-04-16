import asyncio
import logging

from fastapi import APIRouter, HTTPException, Query

from app import indicators, mt5_client
from app.analyzer import analyze
from app.config import settings
from app.schemas import AnalyzeResponse, Candle, Tick

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


@router.get("/candles", response_model=list[Candle])
async def candles(bars: int = Query(default=576, ge=200, le=5000)):
    try:
        df = await asyncio.to_thread(mt5_client.get_candles, settings.symbol, n=bars)
    except mt5_client.MT5Error as e:
        raise HTTPException(status_code=503, detail=str(e))
    return [
        Candle(
            time=int(row.time),
            open=float(row.open),
            high=float(row.high),
            low=float(row.low),
            close=float(row.close),
            tick_volume=int(row.tick_volume),
        )
        for row in df.itertuples(index=False)
    ]


@router.get("/tick", response_model=Tick)
async def tick():
    try:
        t = await asyncio.to_thread(mt5_client.get_tick, settings.symbol)
    except mt5_client.MT5Error as e:
        raise HTTPException(status_code=503, detail=str(e))
    return Tick(bid=t["bid"], ask=t["ask"], spread=t["spread"], time=t["time"])


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_now():
    try:
        df = await asyncio.to_thread(mt5_client.get_candles, settings.symbol, n=576)
    except mt5_client.MT5Error as e:
        raise HTTPException(status_code=503, detail=str(e))

    try:
        features = await asyncio.to_thread(indicators.compute, df)
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))

    tail = df.tail(30)
    recent_candles = [
        {
            "time": int(r.time),
            "open": float(r.open),
            "high": float(r.high),
            "low": float(r.low),
            "close": float(r.close),
        }
        for r in tail.itertuples(index=False)
    ]

    try:
        return await asyncio.to_thread(analyze, features, recent_candles)
    except Exception as e:
        logger.exception("analyzer failed")
        raise HTTPException(status_code=502, detail=f"analyzer failed: {e}")
