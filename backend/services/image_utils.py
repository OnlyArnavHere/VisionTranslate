"""
Image preprocessing utilities for OCR accuracy improvement.

Key enhancements over the original:
- Histogram equalization to recover low-contrast text
- Gaussian blur to reduce noise before OCR
- 2× upscaling to help EasyOCR detect small/stylized text
- All steps are modular and independently testable
"""

import base64
import io
import logging
import numpy as np
import cv2
from PIL import Image, ImageEnhance
from config import settings

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════
#  Base decoding
# ═══════════════════════════════════════════════════════════════════

def decode_base64_image(base64_string: str) -> Image.Image:
    """
    Decode a base64-encoded image string into a PIL Image.

    Handles both raw base64 and data-URI prefixed strings
    (e.g., 'data:image/png;base64,...').
    """
    # Strip data URI prefix if present
    if "," in base64_string and base64_string.startswith("data:"):
        base64_string = base64_string.split(",", 1)[1]

    image_bytes = base64.b64decode(base64_string)
    image = Image.open(io.BytesIO(image_bytes))

    # Convert RGBA → RGB to avoid issues with OCR
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[3])
        image = background
    elif image.mode != "RGB":
        image = image.convert("RGB")

    return image


# ═══════════════════════════════════════════════════════════════════
#  Resize & Upscale
# ═══════════════════════════════════════════════════════════════════

def resize_image(image: Image.Image, max_width: int | None = None) -> Image.Image:
    """
    Resize image to fit within max_width while maintaining aspect ratio.
    Returns original image if already within bounds.
    """
    max_width = max_width or settings.MAX_IMAGE_WIDTH

    if image.width <= max_width:
        return image

    ratio = max_width / image.width
    new_height = int(image.height * ratio)
    return image.resize((max_width, new_height), Image.Resampling.LANCZOS)


def upscale_image(image_np: np.ndarray, scale: int = 2) -> np.ndarray:
    """
    Upscale image by a given factor using high-quality interpolation.

    WHY: EasyOCR struggles with small text (< ~20px height). Upscaling by 2×
    effectively doubles the text size, giving the detection model more pixels
    to work with. INTER_CUBIC provides smooth upscaling without artifacts.
    """
    if scale <= 1:
        return image_np

    h, w = image_np.shape[:2]
    new_size = (w * scale, h * scale)
    upscaled = cv2.resize(image_np, new_size, interpolation=cv2.INTER_CUBIC)
    logger.debug("Upscaled image from %dx%d → %dx%d (×%d)", w, h, new_size[0], new_size[1], scale)
    return upscaled


# ═══════════════════════════════════════════════════════════════════
#  Enhancement (numpy/OpenCV based)
# ═══════════════════════════════════════════════════════════════════

def to_grayscale_np(image_np: np.ndarray) -> np.ndarray:
    """
    Convert image to grayscale.

    WHY: Removes color information that can confuse OCR on manga
    (e.g., colored speech bubbles, gradients). Grayscale focuses
    the model on luminance = text vs background contrast.
    """
    if len(image_np.shape) == 2:
        return image_np  # Already grayscale
    return cv2.cvtColor(image_np, cv2.COLOR_RGB2GRAY)


def apply_histogram_equalization(gray_np: np.ndarray) -> np.ndarray:
    """
    Apply CLAHE (Contrast Limited Adaptive Histogram Equalization).

    WHY: Standard histogram equalization can over-amplify noise.
    CLAHE operates on small tiles and clips the histogram, which
    recovers low-contrast text (e.g., gray text on slightly darker
    gray background) without blowing out high-contrast areas.
    """
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray_np)


def apply_gaussian_blur(image_np: np.ndarray, ksize: int = 3) -> np.ndarray:
    """
    Apply a slight Gaussian blur to reduce noise.

    WHY: Manga scans often have JPEG compression artifacts, halftone
    dots, and texture noise that create false positive text detections.
    A small 3×3 kernel smooths these out without losing text edges.
    """
    return cv2.GaussianBlur(image_np, (ksize, ksize), 0)


def sharpen_image_np(image_np: np.ndarray) -> np.ndarray:
    """
    Sharpen image using unsharp mask.

    WHY: After blurring to reduce noise, sharpening helps recover and enhance
    character edges, which improves EasyOCR's ability to segment kanji strokes.
    """
    blurred = cv2.GaussianBlur(image_np, (0, 0), 3)
    return cv2.addWeighted(image_np, 1.5, blurred, -0.5, 0)


def sharpen_image(image: Image.Image, factor: float = 1.5) -> Image.Image:
    """Apply sharpening to improve text edge clarity (PIL-based)."""
    enhancer = ImageEnhance.Sharpness(image)
    return enhancer.enhance(factor)


def enhance_contrast(image: Image.Image, factor: float = 1.3) -> Image.Image:
    """Boost contrast to make text stand out from backgrounds (PIL-based)."""
    enhancer = ImageEnhance.Contrast(image)
    return enhancer.enhance(factor)


# ═══════════════════════════════════════════════════════════════════
#  Main Preprocessing Pipeline
# ═══════════════════════════════════════════════════════════════════

def preprocess(base64_string: str) -> Image.Image:
    """
    Full preprocessing pipeline (returns PIL Image for size tracking).

    Steps:
    1. Decode base64 → PIL Image (RGB)
    2. Resize to max width (prevent OOM on huge images)
    3. Sharpen edges (PIL-based, helps with blurry manga)
    4. Enhance contrast (PIL-based, initial boost)

    The returned Image is used for size metadata. The heavy
    OCR-targeted preprocessing happens in preprocess_for_ocr().
    """
    image = decode_base64_image(base64_string)
    image = resize_image(image)
    image = sharpen_image(image, factor=1.3)
    image = enhance_contrast(image, factor=1.2)
    return image


def preprocess_for_ocr(image: Image.Image) -> tuple[np.ndarray, int]:
    """
    Advanced preprocessing pipeline specifically for OCR accuracy.

    This is the key function for improving detection of:
    - Low contrast text → histogram equalization
    - Small text → conditional 2× upscaling
    - Noisy backgrounds → Gaussian blur + sharpen

    Steps:
    1. Convert PIL → numpy array
    2. Convert to grayscale (focus on luminance)
    3. Apply CLAHE histogram equalization (recover hidden text)
    4. Apply slight Gaussian blur (reduce noise)
    5. Apply sharpening (enhance character edges)
    6. Upscale by 2× if width < 1280 (help OCR see small text without performance hit)
    7. Convert back to 3-channel for EasyOCR compatibility

    Returns a tuple of (numpy array ready for EasyOCR, actual_scale_factor).
    """
    # Step 1: PIL → numpy
    image_np = np.array(image)
    logger.debug("OCR preprocess input: %dx%d", image_np.shape[1], image_np.shape[0])

    # Step 2: Grayscale — removes color distractions
    gray = to_grayscale_np(image_np)

    # Step 3: CLAHE — recovers low-contrast text
    equalized = apply_histogram_equalization(gray)

    # Step 4: Gaussian blur — reduces scan noise and JPEG artifacts
    denoised = apply_gaussian_blur(equalized, ksize=3)

    # Step 5: Sharpen — recovers kanji edge clarity after blur
    sharpened = sharpen_image_np(denoised)

    # Step 6: Upscale conditionally — avoids massive performance hit on large images
    h, w = sharpened.shape[:2]
    actual_scale = 1
    if w < 1280:
        actual_scale = 2
        upscaled = upscale_image(sharpened, scale=actual_scale)
    else:
        upscaled = sharpened
        logger.debug("Image width (%d) >= 1280, skipping upscale to avoid performance hit", w)

    # Step 7: Convert grayscale → 3-channel (EasyOCR expects RGB or BGR)
    ocr_ready = cv2.cvtColor(upscaled, cv2.COLOR_GRAY2RGB)

    logger.debug("OCR preprocess output: %dx%d (scale=%d)", ocr_ready.shape[1], ocr_ready.shape[0], actual_scale)
    return ocr_ready, actual_scale


def image_to_numpy(image: Image.Image) -> np.ndarray:
    """Convert PIL Image to numpy array (simple pass-through)."""
    return np.array(image)
