"""
Tests for the backend API, OCR service, and translation service.
Run with: pytest tests/ -v
"""

import base64
import io
import pytest
from PIL import Image
from fastapi.testclient import TestClient


# ─── Helpers ─────────────────────────────────────────────────────
def create_test_image(width=200, height=100, color=(255, 255, 255)):
    """Create a simple test image and return as base64 string."""
    img = Image.new("RGB", (width, height), color)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


# ─── Image Utils Tests ───────────────────────────────────────────
class TestImageUtils:
    def test_decode_base64_image(self):
        from services.image_utils import decode_base64_image

        b64 = create_test_image(100, 50)
        img = decode_base64_image(b64)
        assert img.size == (100, 50)
        assert img.mode == "RGB"

    def test_decode_with_data_uri_prefix(self):
        from services.image_utils import decode_base64_image

        b64 = create_test_image(100, 50)
        data_uri = f"data:image/png;base64,{b64}"
        img = decode_base64_image(data_uri)
        assert img.size == (100, 50)

    def test_resize_image(self):
        from services.image_utils import resize_image

        img = Image.new("RGB", (3000, 1500))
        resized = resize_image(img, max_width=1920)
        assert resized.width == 1920
        assert resized.height == 960  # Maintains aspect ratio

    def test_resize_no_change_if_small(self):
        from services.image_utils import resize_image

        img = Image.new("RGB", (800, 600))
        resized = resize_image(img, max_width=1920)
        assert resized.width == 800  # No change

    def test_preprocess_pipeline(self):
        from services.image_utils import preprocess

        b64 = create_test_image(500, 300)
        img = preprocess(b64)
        assert img.mode == "RGB"
        assert img.width <= 1920

    def test_to_grayscale(self):
        from services.image_utils import to_grayscale

        img = Image.new("RGB", (100, 100), (255, 0, 0))
        gray = to_grayscale(img)
        assert gray.mode == "RGB"  # Converted back for OCR compat


# ─── Schemas Tests ───────────────────────────────────────────────
class TestSchemas:
    def test_translate_request_valid(self):
        from models.schemas import TranslateRequest

        req = TranslateRequest(image="abc123base64==")
        assert req.image == "abc123base64=="

    def test_text_block(self):
        from models.schemas import TextBlock

        block = TextBlock(
            text="Hello",
            original="こんにちは",
            bbox=[[10, 20], [100, 20], [100, 50], [10, 50]],
            confidence=0.95,
        )
        assert block.text == "Hello"
        assert len(block.bbox) == 4

    def test_translate_response(self):
        from models.schemas import TranslateResponse, TextBlock

        resp = TranslateResponse(
            blocks=[
                TextBlock(
                    text="Hello",
                    bbox=[[0, 0], [50, 0], [50, 20], [0, 20]],
                )
            ],
            image_width=1920,
            image_height=1080,
        )
        assert len(resp.blocks) == 1
        assert resp.image_width == 1920


# ─── API Integration Tests ───────────────────────────────────────
class TestAPI:
    @pytest.fixture
    def client(self):
        from main import app
        return TestClient(app)

    def test_health_check(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"

    def test_health_detailed(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "ocr_languages" in data

    def test_translate_image_empty_body(self, client):
        response = client.post("/translate-image", json={})
        assert response.status_code == 422  # Validation error

    def test_translate_image_invalid_base64(self, client):
        response = client.post("/translate-image", json={"image": "not-valid-base64!!!"})
        assert response.status_code == 400

    def test_translate_image_valid(self, client):
        """
        Send a real (blank) image — should return empty blocks
        since there's no text to detect.
        """
        b64 = create_test_image(400, 200)
        response = client.post("/translate-image", json={"image": b64})
        assert response.status_code == 200
        data = response.json()
        assert "blocks" in data
        assert isinstance(data["blocks"], list)
        assert "image_width" in data
        assert "image_height" in data
