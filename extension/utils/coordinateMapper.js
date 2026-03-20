/**
 * Manga Translator — Coordinate Mapper
 *
 * Maps OCR bounding boxes (in image pixel coordinates) to CSS viewport
 * coordinates, accounting for devicePixelRatio.
 *
 * EasyOCR returns bounding boxes as:
 *   [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
 *   (top-left, top-right, bottom-right, bottom-left)
 *
 * The screenshot captured by chrome.tabs.captureVisibleTab() is in
 * physical pixels (affected by DPR), but CSS positioning uses
 * CSS pixels. We divide by DPR to get the correct screen positions.
 */

/**
 * Convert a single OCR bounding box to CSS pixel coordinates.
 *
 * @param {number[][]} bbox - [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
 * @param {number} dpr - window.devicePixelRatio
 * @param {number} imageWidth - width of the processed image (pixels)
 * @param {number} imageHeight - height of the processed image (pixels)
 * @param {number} viewportWidth - window.innerWidth (CSS pixels)
 * @param {number} viewportHeight - window.innerHeight (CSS pixels)
 * @returns {{ left: number, top: number, width: number, height: number }}
 */
function mapBbox(bbox, dpr, imageWidth, imageHeight, viewportWidth, viewportHeight) {
  // Calculate the actual screenshot dimensions in physical pixels
  const screenshotWidth = viewportWidth * dpr;
  const screenshotHeight = viewportHeight * dpr;

  // The backend may have resized the image — calculate the scale factor
  const scaleX = screenshotWidth / imageWidth;
  const scaleY = screenshotHeight / imageHeight;

  // Get the axis-aligned bounding rectangle
  const xMin = Math.min(bbox[0][0], bbox[3][0]);
  const yMin = Math.min(bbox[0][1], bbox[1][1]);
  const xMax = Math.max(bbox[1][0], bbox[2][0]);
  const yMax = Math.max(bbox[2][1], bbox[3][1]);

  // Scale back to screenshot pixels, then convert to CSS pixels
  return {
    left: (xMin * scaleX) / dpr,
    top: (yMin * scaleY) / dpr,
    width: ((xMax - xMin) * scaleX) / dpr,
    height: ((yMax - yMin) * scaleY) / dpr,
  };
}

/**
 * Map all blocks' bounding boxes to CSS coordinates.
 *
 * @param {Array<{ text: string, bbox: number[][] }>} blocks
 * @param {number} imageWidth - processed image width from backend
 * @param {number} imageHeight - processed image height from backend
 * @returns {Array<{ text: string, left: number, top: number, width: number, height: number }>}
 */
function mapAllBlocks(blocks, imageWidth, imageHeight) {
  const dpr = window.devicePixelRatio || 1;
  const vw = window.innerWidth;
  const vh = window.innerHeight;

  return blocks.map((block) => {
    const pos = mapBbox(block.bbox, dpr, imageWidth, imageHeight, vw, vh);
    return {
      text: block.text,
      original: block.original || "",
      confidence: block.confidence || 0,
      ...pos,
    };
  });
}

// Export for use in content.js (loaded as content script, shares the global scope)
// These functions are accessed directly since content scripts don't support ES modules.
