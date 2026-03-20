"""
Central configuration for the manga translator backend.
Uses pydantic-settings to load from environment variables or .env file.
"""

from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    # CORS — allow the Chrome extension and localhost during development
    ALLOWED_ORIGINS: List[str] = ["*"]

    # OCR
    OCR_LANGUAGES: List[str] = ["ja"]
    OCR_GPU: bool = False  # Set True if CUDA-capable GPU is available
    OCR_CONFIDENCE_THRESHOLD: float = 0.3  # Minimum confidence to keep a detection
    OCR_MIN_BBOX_AREA: int = 200  # Filter out tiny noise detections (px²)

    # Translation
    TRANSLATION_SOURCE: str = "ja"
    TRANSLATION_TARGET: str = "en"
    TRANSLATION_ENGINE: str = "google"  # "google", "deepl", "argos"

    # Image preprocessing
    MAX_IMAGE_WIDTH: int = 1920
    CONVERT_GRAYSCALE: bool = False  # Can improve OCR on some manga

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Singleton instance
settings = Settings()
