"""
Pydantic models for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import List


class TranslateRequest(BaseModel):
    """Request body for the /translate-image endpoint."""
    image: str = Field(
        ...,
        description="Base64-encoded image string (without data URI prefix)"
    )


class TextBlock(BaseModel):
    """A single translated text block with its bounding box."""
    text: str = Field(
        ...,
        description="Translated English text"
    )
    original: str = Field(
        default="",
        description="Original Japanese text detected by OCR"
    )
    bbox: List[List[int]] = Field(
        ...,
        description="Bounding box as [[x1,y1],[x2,y2],[x3,y3],[x4,y4]] in image pixel coordinates"
    )
    confidence: float = Field(
        default=0.0,
        description="OCR confidence score (0.0 - 1.0)"
    )


class TranslateResponse(BaseModel):
    """Response body from the /translate-image endpoint."""
    blocks: List[TextBlock] = Field(
        default_factory=list,
        description="List of translated text blocks with positions"
    )
    image_width: int = Field(
        default=0,
        description="Width of the processed image in pixels"
    )
    image_height: int = Field(
        default=0,
        description="Height of the processed image in pixels"
    )


class ErrorResponse(BaseModel):
    """Standard error response."""
    detail: str
