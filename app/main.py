import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import mt5_client
from app.config import settings
from app.routes import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).parent.parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("initializing MT5 connection (symbol=%s)", settings.symbol)
    mt5_client.initialize(settings.symbol)
    logger.info("MT5 initialized")
    try:
        yield
    finally:
        mt5_client.shutdown()
        logger.info("MT5 shutdown")


app = FastAPI(title="XAUUSD Analyzer", lifespan=lifespan)
app.include_router(router)
app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")


@app.get("/")
async def index():
    return FileResponse(WEB_DIR / "index.html")
