/**
 * Manga Translator — Popup Script
 *
 * Handles the UI interactions in the extension popup:
 * - Translate button → sends message to background service worker
 * - Clear button → sends clear command to content script
 * - Settings persistence
 * - Status / progress / results display
 */

// ─── DOM Elements ────────────────────────────────────────────────
const translateBtn = document.getElementById("translateBtn");
const clearBtn = document.getElementById("clearBtn");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const progressSection = document.getElementById("progressSection");
const progressFill = document.getElementById("progressFill");
const progressLabel = document.getElementById("progressLabel");
const resultsSection = document.getElementById("resultsSection");
const blockCount = document.getElementById("blockCount");
const timeTaken = document.getElementById("timeTaken");
const backendUrlInput = document.getElementById("backendUrl");

// ─── State ───────────────────────────────────────────────────────
let isProcessing = false;

// ─── Init ────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  // Load saved backend URL
  chrome.storage?.local.get(["backendUrl"], (result) => {
    if (result.backendUrl) {
      backendUrlInput.value = result.backendUrl;
    }
  });
});

// Save backend URL on change
backendUrlInput.addEventListener("change", () => {
  const url = backendUrlInput.value.trim();
  chrome.storage?.local.set({ backendUrl: url });
});

// ─── Translate Button ────────────────────────────────────────────
translateBtn.addEventListener("click", async () => {
  if (isProcessing) return;

  const startTime = Date.now();
  setProcessing(true);
  updateStatus("processing", "Capturing screen...");
  showProgress("Capturing visible tab...");

  try {
    const backendUrl = backendUrlInput.value.trim();

    // Send translate command to background service worker
    const response = await chrome.runtime.sendMessage({
      action: "translate",
      backendUrl: backendUrl,
    });

    if (response.error) {
      throw new Error(response.error);
    }

    // Success
    const elapsed = ((Date.now() - startTime) / 1000).toFixed(1);
    const count = response.blockCount || 0;

    updateStatus("success", `Done — ${count} blocks translated`);
    showResults(count, `${elapsed}s`);
    clearBtn.disabled = false;
  } catch (err) {
    console.error("Translation failed:", err);
    updateStatus("error", err.message || "Translation failed");
  } finally {
    setProcessing(false);
    hideProgress();
  }
});

// ─── Clear Button ────────────────────────────────────────────────
clearBtn.addEventListener("click", async () => {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab?.id) {
      await chrome.tabs.sendMessage(tab.id, { action: "clear" });
      updateStatus("success", "Overlays cleared");
      hideResults();
      clearBtn.disabled = true;
    }
  } catch (err) {
    console.error("Clear failed:", err);
    updateStatus("error", "Failed to clear overlays");
  }
});

// ─── UI Helpers ──────────────────────────────────────────────────
function setProcessing(processing) {
  isProcessing = processing;
  translateBtn.disabled = processing;
}

function updateStatus(type, message) {
  statusDot.className = "status-dot";
  if (type === "processing") statusDot.classList.add("processing");
  if (type === "error") statusDot.classList.add("error");
  statusText.textContent = message;
}

function showProgress(label) {
  progressSection.classList.remove("hidden");
  progressFill.classList.add("indeterminate");
  progressLabel.textContent = label;
}

function hideProgress() {
  progressSection.classList.add("hidden");
  progressFill.classList.remove("indeterminate");
}

function showResults(blocks, time) {
  resultsSection.classList.remove("hidden");
  blockCount.textContent = blocks;
  timeTaken.textContent = time;
}

function hideResults() {
  resultsSection.classList.add("hidden");
}

// Listen for progress updates from background
chrome.runtime.onMessage.addListener((message) => {
  if (message.action === "progress") {
    progressLabel.textContent = message.label || "Processing...";
  }
});
