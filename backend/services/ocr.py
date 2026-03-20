"""
OCR service using EasyOCR for Japanese text detection and extraction.

Key improvements:
- Tuned readtext() parameters for manga-style text
- Uses upscaled+enhanced image from preprocess_for_ocr()
- Bounding boxes are scaled back to original image coordinates
- Confidence and area filtering to remove noise
"""

import logging
from typing import List, Dict, Any
import easyocr
import numpy as np
from config import settings

logger = logging.getLogger(__name__)

# ─── Singleton Reader ───────────────────────────────────────────────
_reader: easyocr.Reader | None = None


def get_reader() -> easyocr.Reader:
    """
    Get or create the EasyOCR reader instance.
    The model is loaded once and reused across all requests.
    """
    global _reader
    if _reader is None:
        logger.info(
            "Initializing EasyOCR reader with languages=%s, gpu=%s",
            settings.OCR_LANGUAGES,
            settings.OCR_GPU,
        )
        _reader = easyocr.Reader(
            settings.OCR_LANGUAGES,
            gpu=settings.OCR_GPU,
        )
        logger.info("EasyOCR reader initialized successfully.")
    return _reader


def warmup():
    """Pre-load the OCR model at startup so the first request isn't slow."""
    logger.info("Warming up OCR model...")
    reader = get_reader()
    # Run a tiny dummy image through the model to trigger full initialization
    dummy = np.zeros((100, 100, 3), dtype=np.uint8)
    reader.readtext(dummy)
    logger.info("OCR model warm-up complete.")


# ─── Detection ──────────────────────────────────────────────────────

def _bbox_area(bbox: list) -> int:
    """Calculate the area of a quadrilateral bounding box."""
    xs = [pt[0] for pt in bbox]
    ys = [pt[1] for pt in bbox]
    width = max(xs) - min(xs)
    height = max(ys) - min(ys)
    return int(width * height)


def _scale_bbox(bbox: list, scale_factor: float) -> list:
    """
    Scale bounding box coordinates back to original image size.

    When the image is upscaled (e.g., 2×) before OCR, the detected
    bounding boxes are in the upscaled coordinate space. We need to
    divide by the scale factor to get coordinates in the original image.
    """
    return [[int(pt[0] / scale_factor), int(pt[1] / scale_factor)] for pt in bbox]


def detect_text(image: np.ndarray, upscale_factor: int = 2) -> List[Dict[str, Any]]:
    """
    Run OCR on a numpy image array with tuned parameters for manga.

    Args:
        image: numpy array (preprocessed by preprocess_for_ocr, may be upscaled)
        upscale_factor: the scale factor used during preprocessing,
                        used to map bounding boxes back to original coords

    Returns a list of detections, each with:
        - text: the detected Japanese text
        - bbox: [[x1,y1],[x2,y2],[x3,y3],[x4,y4]] in ORIGINAL image coords
        - confidence: float (0.0–1.0)

    EasyOCR parameter tuning rationale:
        - contrast_ths=0.5: Lower threshold to catch low-contrast text
          (default 0.1 is already quite aggressive; 0.5 gives finer control)
        - adjust_contrast=0.7: Adjusts contrast within EasyOCR's pipeline
          for text regions that might otherwise be missed
        - text_threshold=0.6: Confidence needed for a region to be considered
          text. Lowered from default 0.7 to catch more manga text
        - low_text=0.3: Score for linking text components. Lower value =
          more aggressive grouping, catches partial characters
        - paragraph=False: Keep individual text blocks separate for
          accurate per-block bounding boxes
    """
    reader = get_reader()

    # EasyOCR with tuned parameters for manga text detection
    raw_results = reader.readtext(
        image,
        detail=1,
        paragraph=False,
        contrast_ths=0.5,
        adjust_contrast=0.7,
        text_threshold=0.6,
        low_text=0.3,
    )

    detections = []
    for bbox, text, confidence in raw_results:
        # Scale bounding box back to original image coordinates
        # (undo the 2× upscale applied during preprocessing)
        bbox_original = _scale_bbox(bbox, upscale_factor)

        # Filter: confidence threshold — remove unreliable detections
        if confidence < settings.OCR_CONFIDENCE_THRESHOLD:
            logger.debug("Skipping low-confidence detection: '%.30s' (%.2f)", text, confidence)
            continue

        # Filter: minimum bounding box area — remove tiny noise
        area = _bbox_area(bbox_original)
        if area < settings.OCR_MIN_BBOX_AREA:
            logger.debug("Skipping tiny detection: '%.30s' (area=%d)", text, area)
            continue

        detections.append({
            "text": text.strip(),
            "bbox": bbox_original,
            "confidence": round(confidence, 4),
        })

    logger.info("Detected %d text blocks (from %d raw results).", len(detections), len(raw_results))
    return detections
