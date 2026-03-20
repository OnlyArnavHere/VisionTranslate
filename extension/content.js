/**
 * Manga Translator — Content Script
 *
 * Injected into the active webpage. Responsibilities:
 * 1. Receive translated text blocks from the background service worker
 * 2. Create overlay divs positioned in DOCUMENT coordinates (not viewport)
 * 3. Handle clearing of all overlays
 *
 * KEY CHANGE: Uses position: absolute + scroll offsets so overlays
 * scroll WITH the page and stay aligned with the original text.
 */

// ─── Constants ───────────────────────────────────────────────────
const OVERLAY_CONTAINER_ID = "translator-overlay-container";
const MIN_FONT_SIZE = 10;
const MAX_FONT_SIZE = 24;

// ═══════════════════════════════════════════════════════════════════
//  SECTION 1: Coordinate Mapping
//  Converts OCR bounding boxes (image pixels) → CSS document coords
// ═══════════════════════════════════════════════════════════════════

/**
 * Convert a single OCR bounding box to CSS VIEWPORT coordinates.
 *
 * @param {number[][]} bbox - [[x1,y1],[x2,y2],[x3,y3],[x4,y4]] from EasyOCR
 * @param {number} dpr - window.devicePixelRatio
 * @param {number} imageWidth - width of the processed image (pixels, from backend)
 * @param {number} imageHeight - height of the processed image (pixels, from backend)
 * @param {number} viewportWidth - window.innerWidth (CSS pixels)
 * @param {number} viewportHeight - window.innerHeight (CSS pixels)
 * @returns {{ left: number, top: number, width: number, height: number }}
 */
function mapBbox(bbox, dpr, imageWidth, imageHeight, viewportWidth, viewportHeight) {
  // The screenshot captured by Chrome is in physical pixels (viewport × DPR)
  const screenshotWidth = viewportWidth * dpr;
  const screenshotHeight = viewportHeight * dpr;

  // The backend may have resized the image — compute the scale factor
  // to map from processed-image pixels back to screenshot pixels
  const scaleX = screenshotWidth / imageWidth;
  const scaleY = screenshotHeight / imageHeight;

  // Extract axis-aligned bounding rectangle from the 4-point polygon
  const xMin = Math.min(bbox[0][0], bbox[3][0]);
  const yMin = Math.min(bbox[0][1], bbox[1][1]);
  const xMax = Math.max(bbox[1][0], bbox[2][0]);
  const yMax = Math.max(bbox[2][1], bbox[3][1]);

  // Scale to screenshot pixels, then divide by DPR to get CSS viewport coords
  return {
    left: (xMin * scaleX) / dpr,
    top: (yMin * scaleY) / dpr,
    width: ((xMax - xMin) * scaleX) / dpr,
    height: ((yMax - yMin) * scaleY) / dpr,
  };
}

/**
 * Map all blocks from image coordinates → DOCUMENT coordinates.
 *
 * The OCR bbox → viewport mapping gives us positions relative to what's
 * currently visible. We add window.scrollX / scrollY to convert to
 * absolute document coordinates so overlays scroll with the page.
 *
 * @param {Array<{ text: string, bbox: number[][] }>} blocks
 * @param {number} imageWidth - processed image width from backend
 * @param {number} imageHeight - processed image height from backend
 * @returns {Array<{ text, original, confidence, left, top, width, height }>}
 */
function mapAllBlocks(blocks, imageWidth, imageHeight) {
  const dpr = window.devicePixelRatio || 1;
  const vw = window.innerWidth;
  const vh = window.innerHeight;

  // Capture current scroll position at the time of translation
  // (the screenshot was taken at this scroll offset)
  const scrollX = window.scrollX;
  const scrollY = window.scrollY;

  return blocks.map((block) => {
    const pos = mapBbox(block.bbox, dpr, imageWidth, imageHeight, vw, vh);
    return {
      text: block.text,
      original: block.original || "",
      confidence: block.confidence || 0,
      // Convert viewport coords → document coords by adding scroll offset
      left: pos.left + scrollX,
      top: pos.top + scrollY,
      width: pos.width,
      height: pos.height,
    };
  });
}

// ═══════════════════════════════════════════════════════════════════
//  SECTION 2: Container Management
//  A single absolutely-positioned container holds all overlay divs
// ═══════════════════════════════════════════════════════════════════

/**
 * Get or create the overlay container element.
 *
 * The container uses position: absolute so it lives in the document flow
 * and scrolls with the page. All overlay divs are children of this
 * container for easy cleanup.
 */
function getOrCreateContainer() {
  let container = document.getElementById(OVERLAY_CONTAINER_ID);
  
  if (!container) {
    container = document.createElement("div");
    container.id = OVERLAY_CONTAINER_ID;
    container.style.cssText = `
      position: absolute;
      top: 0;
      left: 0;
      pointer-events: none;
      z-index: 2147483647;
    `;
    document.body.appendChild(container);
  }
  
  // Always update width/height when fetching container, in case the page grew
  container.style.width = document.documentElement.scrollWidth + 'px';
  container.style.height = document.documentElement.scrollHeight + 'px';
  
  return container;
}

// ═══════════════════════════════════════════════════════════════════
//  SECTION 3: Overlay Creation
//  Individual overlay divs for each translated text block
// ═══════════════════════════════════════════════════════════════════

/**
 * Calculate appropriate font size based on the bounding box height.
 */
function calculateFontSize(boxHeight) {
  // Use ~55% of box height as font size, clamped to min/max
  const size = Math.round(boxHeight * 0.55);
  return Math.max(MIN_FONT_SIZE, Math.min(MAX_FONT_SIZE, size));
}

/**
 * Create a single overlay div for a translated text block.
 *
 * Uses position: absolute so overlays are placed in document coordinates
 * and scroll naturally with the page content.
 *
 * @param {{ text, original, confidence, left, top, width, height }} block
 *        Coordinates are in DOCUMENT pixels (already includes scroll offset)
 */
function createOverlayElement(block) {
  const div = document.createElement("div");
  const fontSize = calculateFontSize(block.height);

  div.className = "manga-translator-overlay";
  div.textContent = block.text;
  div.title = `Original: ${block.original} (${Math.round(block.confidence * 100)}%)`;

  // position: absolute — coordinates are relative to the container (document)
  div.style.cssText = `
    position: absolute;
    left: ${block.left}px;
    top: ${block.top}px;
    width: ${block.width}px;
    height: ${block.height}px;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;

    /* Typography */
    font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
    font-size: ${fontSize}px;
    font-weight: 700;
    line-height: 1.15;
    color: #ffffff;

    /* Background */
    background: rgba(0, 0, 0, 0.82);
    border-radius: 4px;
    padding: 2px 4px;

    /* Text rendering */
    text-shadow: 0 1px 3px rgba(0, 0, 0, 0.8);
    word-wrap: break-word;
    overflow: hidden;
    letter-spacing: 0.2px;

    /* Don't block clicks on underlying page elements */
    pointer-events: none;

    /* Smooth entry animation */
    animation: mtFadeIn 0.25s ease-out;
    box-sizing: border-box;
  `;

  return div;
}

/**
 * Inject CSS keyframes for the overlay fade-in animation.
 * Called once; subsequent calls are no-ops.
 */
function injectStyles() {
  const styleId = "manga-translator-styles";
  if (document.getElementById(styleId)) return;

  const style = document.createElement("style");
  style.id = styleId;
  style.textContent = `
    @keyframes mtFadeIn {
      from {
        opacity: 0;
        transform: scale(0.95);
      }
      to {
        opacity: 1;
        transform: scale(1);
      }
    }
  `;
  document.head.appendChild(style);
}

// ═══════════════════════════════════════════════════════════════════
//  SECTION 4: Render & Clear
// ═══════════════════════════════════════════════════════════════════

/**
 * Render all translated blocks as overlays on the page.
 *
 * Flow:
 * 1. Clear any existing overlays
 * 2. Map OCR bounding boxes → document coordinates (viewport + scroll)
 * 3. Create the container (absolute-positioned)
 * 4. Append overlay divs
 */
function renderOverlays(blocks, imageWidth, imageHeight) {
  // Clear previous overlays before rendering new ones
  clearOverlays();

  // Map bounding boxes to DOCUMENT coordinates (includes scroll offset)
  const mappedBlocks = mapAllBlocks(blocks, imageWidth, imageHeight);

  const container = getOrCreateContainer();

  // Inject the fade-in animation keyframes (once)
  injectStyles();

  // Create and append overlay elements
  let rendered = 0;
  mappedBlocks.forEach((block) => {
    if (block.text && block.text.trim()) {
      const el = createOverlayElement(block);
      container.appendChild(el);
      rendered++;
    }
  });

  console.log(`[Manga Translator] Rendered ${rendered} overlay(s) at scroll position (${window.scrollX}, ${window.scrollY}).`);
}

/**
 * Remove all translation overlays from the page.
 */
function clearOverlays() {
  const container = document.getElementById(OVERLAY_CONTAINER_ID);
  if (container) {
    container.remove();
  }
  // Also clean up injected styles
  const style = document.getElementById("manga-translator-styles");
  if (style) {
    style.remove();
  }
  console.log("[Manga Translator] Overlays cleared.");
}

// ═══════════════════════════════════════════════════════════════════
//  SECTION 5: Message Listener
// ═══════════════════════════════════════════════════════════════════

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  try {
    switch (message.action) {
      case "overlay":
        renderOverlays(message.blocks, message.imageWidth, message.imageHeight);
        sendResponse({ success: true });
        break;

      case "clear":
        clearOverlays();
        sendResponse({ success: true });
        break;

      default:
        sendResponse({ success: false, error: "Unknown action" });
    }
  } catch (err) {
    console.error("[Manga Translator] Error:", err);
    sendResponse({ success: false, error: err.message });
  }

  return true; // Keep channel open for async
});

console.log("[Manga Translator] Content script loaded.");
