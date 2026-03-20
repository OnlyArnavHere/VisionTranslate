"""
Translation router — handles the POST /translate-image endpoint.
Orchestrates the full pipeline: preprocess → OCR → translate → respond.
"""

import logging
import time
from fastapi import APIRouter, HTTPException

from models.schemas import TranslateRequest, TranslateResponse, TextBlock
from services.image_utils import preprocess, preprocess_for_ocr
from services.ocr import detect_text
from services.translate import translate_batch

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/translate-image",
    response_model=TranslateResponse,
    summary="Translate Japanese text in an image",
    description=(
        "Accepts a base64-encoded image, runs OCR to detect Japanese text, "
        "translates each block to English, and returns positioned text blocks."
    ),
)
async def translate_image(request: TranslateRequest):
    """
    Full translation pipeline:
    1. Decode & preprocess the image
    2. Run EasyOCR to detect Japanese text + bounding boxes
    3. Translate all detected text to English
    4. Return translated blocks with coordinates
    """
    start_time = time.time()

    # ── Step 1: Preprocess ──────────────────────────────────────────
    try:
        image = preprocess(request.image)
        image_width, image_height = image.size
        logger.info("Image preprocessed: %dx%d", image_width, image_height)
    except Exception as e:
        logger.error("Image preprocessing failed: %s", e)
        raise HTTPException(status_code=400, detail=f"Invalid image: {str(e)}")

    # ── Step 2: OCR (with enhanced preprocessing) ─────────────────
    try:
        # preprocess_for_ocr applies: grayscale → CLAHE → blur → sharpen → conditional upscale
        ocr_image, actual_scale = preprocess_for_ocr(image)
        detections = detect_text(ocr_image, actual_scale)
    except Exception as e:
        logger.error("OCR failed: %s", e)
        raise HTTPException(status_code=500, detail=f"OCR processing error: {str(e)}")

    if not detections:
        logger.info("No text detected in image.")
        return TranslateResponse(
            blocks=[],
            image_width=image_width,
            image_height=image_height,
        )

    # ── Step 3: Translate ───────────────────────────────────────────
    try:
        original_texts = [d["text"] for d in detections]
        translated_texts = translate_batch(original_texts)
    except Exception as e:
        logger.error("Translation failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Translation error: {str(e)}")

    # ── Step 4: Build response ──────────────────────────────────────
    blocks = []
    for detection, translated in zip(detections, translated_texts):
        blocks.append(TextBlock(
            text=translated,
            original=detection["text"],
            bbox=detection["bbox"],
            confidence=detection["confidence"],
        ))

    elapsed = time.time() - start_time
    logger.info(
        "Pipeline complete: %d blocks translated in %.2fs",
        len(blocks),
        elapsed,
    )

    return TranslateResponse(
        blocks=blocks,
        image_width=image_width,
        image_height=image_height,
    )
