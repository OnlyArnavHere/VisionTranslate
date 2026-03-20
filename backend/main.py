"""
Manga Translator Backend — FastAPI Application Entry Point.

Run with:
    uvicorn main:app --reload --host 0.0.0.0 --port 8000
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from routers.translate import router as translate_router

# ─── Logging Setup ──────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ─── Lifespan (startup / shutdown) ─────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm up the OCR model at startup so the first request is fast."""
    logger.info("🚀 Starting Manga Translator Backend...")
    try:
        from services.ocr import warmup
        warmup()
        logger.info("✅ Backend ready.")
    except Exception as e:
        logger.warning("⚠️  OCR warm-up failed (will retry on first request): %s", e)
    yield
    logger.info("👋 Shutting down Manga Translator Backend.")


# ─── FastAPI App ────────────────────────────────────────────────────
app = FastAPI(
    title="Manga Translator API",
    description="OCR + Translation backend for the Manga Translator Chrome Extension",
    version="1.0.0",
    lifespan=lifespan,
)

# ─── CORS ───────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routes ─────────────────────────────────────────────────────────
app.include_router(translate_router, tags=["Translation"])


@app.get("/", tags=["Health"])
async def root():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "Manga Translator API",
        "version": "1.0.0",
    }


@app.get("/health", tags=["Health"])
async def health():
    """Detailed health check."""
    return {
        "status": "healthy",
        "ocr_languages": settings.OCR_LANGUAGES,
        "translation": f"{settings.TRANSLATION_SOURCE} → {settings.TRANSLATION_TARGET}",
        "gpu_enabled": settings.OCR_GPU,
    }
