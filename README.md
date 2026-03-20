# Manga Translator

> Real-time Japanese manga / webpage translator — a Chrome Extension + Python Backend system.

## Overview

This system detects Japanese text from the currently visible webpage (manga panels, etc.), sends it to a backend for OCR + translation, and overlays the translated English text directly on the page in real-time.

## Architecture

```
Chrome Extension                    Python Backend (FastAPI)
┌────────────────┐                 ┌─────────────────────────┐
│  popup.js      │──message──►    │                         │
│  background.js │──POST──────►   │  POST /translate-image  │
│  content.js    │◄──JSON─────    │    → image_utils.py     │
└────────────────┘                │    → ocr.py (EasyOCR)   │
                                  │    → translate.py       │
                                  └─────────────────────────┘
```

## Quick Start

### 1. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The first startup will download the EasyOCR Japanese language model (~100MB). Subsequent starts will be faster.

**API docs:** http://localhost:8000/docs

### 2. Extension Setup

1. Open Chrome and navigate to `chrome://extensions/`
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked**
4. Select the `extension/` folder
5. Pin the extension to your toolbar

### 3. Usage

1. Open any webpage with Japanese text (e.g., a manga reader)
2. Click the **Manga Translator** extension icon
3. Click **Translate Page**
4. Wait for OCR + translation (typically 2-8 seconds)
5. Translated text overlays appear on the page
6. Click **Clear Overlays** to remove them

## Running Tests

```bash
cd backend
pip install pytest httpx
pytest tests/ -v
```

## Project Structure

```
manga-translator/
├── extension/                # Chrome Extension (Manifest V3)
│   ├── manifest.json
│   ├── background.js         # Service Worker (screen capture + API)
│   ├── content.js            # DOM overlay injection
│   ├── popup/                # Extension popup UI
│   │   ├── popup.html
│   │   ├── popup.js
│   │   └── popup.css
│   ├── utils/
│   │   └── coordinateMapper.js
│   └── icons/
│
├── backend/                  # Python FastAPI Backend
│   ├── main.py               # App entrypoint
│   ├── config.py             # Settings
│   ├── routers/
│   │   └── translate.py      # POST /translate-image
│   ├── services/
│   │   ├── ocr.py            # EasyOCR wrapper
│   │   ├── translate.py      # Translation wrapper
│   │   └── image_utils.py    # Image preprocessing
│   ├── models/
│   │   └── schemas.py        # Pydantic models
│   ├── requirements.txt
│   └── tests/
│
└── README.md
```

## Configuration

Create a `.env` file in `backend/` to override defaults:

```env
OCR_GPU=true                    # Enable GPU acceleration
OCR_CONFIDENCE_THRESHOLD=0.3    # Minimum OCR confidence
MAX_IMAGE_WIDTH=1920            # Max image width for processing
TRANSLATION_SOURCE=ja           # Source language
TRANSLATION_TARGET=en           # Target language
CONVERT_GRAYSCALE=false         # Grayscale preprocessing
```

## License

MIT
