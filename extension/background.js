/**
 * Manga Translator — Background Service Worker
 *
 * Responsibilities:
 * 1. Listen for "translate" messages from popup
 * 2. Capture the visible tab as a screenshot
 * 3. Send the image to the backend API
 * 4. Forward the translated blocks to the content script
 */

const DEFAULT_BACKEND_URL = "http://localhost:8000";
const API_TIMEOUT_MS = 30000; // 30 second timeout

// ─── Message Listener ────────────────────────────────────────────
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === "translate") {
    handleTranslate(message.backendUrl || DEFAULT_BACKEND_URL)
      .then(sendResponse)
      .catch((err) => sendResponse({ error: err.message }));
    return true; // Keep the message channel open for async response
  }
});

// ─── Main Translation Pipeline ──────────────────────────────────
async function handleTranslate(backendUrl) {
  // Step 1: Capture the visible tab
  notifyProgress("Capturing screen...");
  const dataUrl = await captureVisibleTab();

  // Strip the data URI prefix to get raw base64
  const base64Image = dataUrl.replace(/^data:image\/\w+;base64,/, "");

  // Step 2: Send to backend
  notifyProgress("Sending to backend for OCR + Translation...");
  const result = await sendToBackend(backendUrl, base64Image);

  if (!result.blocks || result.blocks.length === 0) {
    return { blockCount: 0, message: "No text detected" };
  }

  // Step 3: Get the active tab and send overlay data to content script
  notifyProgress("Rendering overlays...");
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

  if (!tab?.id) {
    throw new Error("No active tab found");
  }

  // Inject the content script if not already injected
  try {
    await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      files: ["content.js"],
    });
  } catch (e) {
    // Content script may already be injected via manifest — that's fine
    console.log("Content script injection note:", e.message);
  }

  // Send overlay data to content script
  await chrome.tabs.sendMessage(tab.id, {
    action: "overlay",
    blocks: result.blocks,
    imageWidth: result.image_width,
    imageHeight: result.image_height,
  });

  return {
    blockCount: result.blocks.length,
    message: "Translation complete",
  };
}

// ─── Screen Capture ──────────────────────────────────────────────
function captureVisibleTab() {
  return new Promise((resolve, reject) => {
    chrome.tabs.captureVisibleTab(null, { format: "png" }, (dataUrl) => {
      if (chrome.runtime.lastError) {
        reject(new Error(chrome.runtime.lastError.message));
        return;
      }
      if (!dataUrl) {
        reject(new Error("Screen capture returned empty result"));
        return;
      }
      resolve(dataUrl);
    });
  });
}

// ─── API Communication ──────────────────────────────────────────
async function sendToBackend(backendUrl, base64Image) {
  const url = `${backendUrl.replace(/\/+$/, "")}/translate-image`;

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: base64Image }),
      signal: controller.signal,
    });

    clearTimeout(timeout);

    if (!response.ok) {
      const errorBody = await response.text();
      throw new Error(`Backend error (${response.status}): ${errorBody}`);
    }

    return await response.json();
  } catch (err) {
    clearTimeout(timeout);
    if (err.name === "AbortError") {
      throw new Error("Backend request timed out (30s). Is the server running?");
    }
    throw new Error(`Backend unreachable: ${err.message}`);
  }
}

// ─── Progress Notifications ─────────────────────────────────────
function notifyProgress(label) {
  // Send progress update to popup (if open)
  chrome.runtime.sendMessage({ action: "progress", label }).catch(() => {
    // Popup may be closed — that's fine
  });
}
