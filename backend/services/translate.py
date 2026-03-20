"""
Translation service abstraction.
Currently uses deep-translator (Google Translate free tier).
Designed for easy swap to DeepL, Argos, or any other engine.
"""

import logging
from typing import List
from deep_translator import GoogleTranslator
from config import settings

logger = logging.getLogger(__name__)

# ─── Translator Factory ────────────────────────────────────────────

_translator = None


def get_translator() -> GoogleTranslator:
    """Get or create the translator instance."""
    global _translator
    if _translator is None:
        _translator = GoogleTranslator(
            source=settings.TRANSLATION_SOURCE,
            target=settings.TRANSLATION_TARGET,
        )
        logger.info(
            "Translator initialized: %s → %s (engine=%s)",
            settings.TRANSLATION_SOURCE,
            settings.TRANSLATION_TARGET,
            settings.TRANSLATION_ENGINE,
        )
    return _translator


# ─── Translation Functions ─────────────────────────────────────────

def translate_text(text: str) -> str:
    """
    Translate a single string from source to target language.
    Returns the original text on failure to avoid breaking the pipeline.
    """
    if not text or not text.strip():
        return text

    try:
        translator = get_translator()
        result = translator.translate(text)
        return result if result else text
    except Exception as e:
        logger.warning("Translation failed for '%.50s': %s", text, e)
        return text  # Graceful fallback


def translate_batch(texts: List[str]) -> List[str]:
    """
    Translate a list of strings.

    deep-translator's batch method can be unreliable, so we translate
    individually with error isolation — one failure doesn't break the batch.
    """
    if not texts:
        return []

    results = []
    for text in texts:
        translated = translate_text(text)
        results.append(translated)

    logger.info("Batch translated %d texts.", len(results))
    return results
