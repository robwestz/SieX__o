"""
Multi-language support with 100+ languages.

Heavy ML dependencies (sentence-transformers, fasttext, spacy, etc.) are
imported lazily so the config layer loads cleanly in any environment.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sie_x.core.models import Keyword


@dataclass
class LanguageConfig:
    """Language-specific configuration."""

    code: str
    name: str
    spacy_model: str | None
    sentence_model: str
    tokenizer: str
    script: str = "latin"  # writing system hint
    tokenization_notes: str = ""  # LaBSE / tokenizer notes


# ---------------------------------------------------------------------------
# LANGUAGE_CONFIGS — 20 major languages with LaBSE-compatible model hints
# ---------------------------------------------------------------------------

LANGUAGE_CONFIGS: dict[str, LanguageConfig] = {
    # ── European – Latin script ──────────────────────────────────────────
    "en": LanguageConfig(
        code="en",
        name="English",
        spacy_model="en_core_web_lg",
        sentence_model="sentence-transformers/all-mpnet-base-v2",
        tokenizer="bert-base-uncased",
        script="latin",
        tokenization_notes="WordPiece; lowercase recommended",
    ),
    "es": LanguageConfig(
        code="es",
        name="Spanish",
        spacy_model="es_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="dccuchile/bert-base-spanish-wwm-cased",
        script="latin",
        tokenization_notes="Case-sensitive; accented chars preserved",
    ),
    "fr": LanguageConfig(
        code="fr",
        name="French",
        spacy_model="fr_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="camembert-base",
        script="latin",
        tokenization_notes="Elision and contractions require pre-normalisation",
    ),
    "de": LanguageConfig(
        code="de",
        name="German",
        spacy_model="de_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="deepset/gbert-base",
        script="latin",
        tokenization_notes="Compound splitting important for keyword precision",
    ),
    "pt": LanguageConfig(
        code="pt",
        name="Portuguese",
        spacy_model="pt_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="neuralmind/bert-base-portuguese-cased",
        script="latin",
        tokenization_notes="BR vs PT variants; LaBSE handles both",
    ),
    "it": LanguageConfig(
        code="it",
        name="Italian",
        spacy_model="it_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="dbmdz/bert-base-italian-cased",
        script="latin",
        tokenization_notes="Clitics attach to verbs; handle in post-processing",
    ),
    "nl": LanguageConfig(
        code="nl",
        name="Dutch",
        spacy_model="nl_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="GroNLP/bert-base-dutch-cased",
        script="latin",
        tokenization_notes="Compound nouns common; SentencePiece handles well",
    ),
    "pl": LanguageConfig(
        code="pl",
        name="Polish",
        spacy_model="pl_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="dkleczek/bert-base-polish-cased-v1",
        script="latin",
        tokenization_notes="Rich inflection; lemmatisation critical",
    ),
    "sv": LanguageConfig(
        code="sv",
        name="Swedish",
        spacy_model="sv_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="KB/bert-base-swedish-cased",
        script="latin",
        tokenization_notes="Compound splitting needed (same as German pattern)",
    ),
    "ro": LanguageConfig(
        code="ro",
        name="Romanian",
        spacy_model="ro_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="dumitrescustefan/bert-base-romanian-cased-v1",
        script="latin",
        tokenization_notes="Diacritics (ș ț ă) must not be stripped",
    ),
    # ── Cyrillic / Eastern European ──────────────────────────────────────
    "ru": LanguageConfig(
        code="ru",
        name="Russian",
        spacy_model="ru_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="DeepPavlov/rubert-base-cased",
        script="cyrillic",
        tokenization_notes="Morphologically rich; lemma forms used for scoring",
    ),
    "uk": LanguageConfig(
        code="uk",
        name="Ukrainian",
        spacy_model="uk_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="youscan/ukr-roberta-base",
        script="cyrillic",
        tokenization_notes="Similar to Russian but distinct vocab; LaBSE recommended",
    ),
    # ── CJK ──────────────────────────────────────────────────────────────
    "zh": LanguageConfig(
        code="zh",
        name="Chinese (Simplified)",
        spacy_model="zh_core_web_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="bert-base-chinese",
        script="han",
        tokenization_notes="Character-level tokenisation; no spaces between words",
    ),
    "ja": LanguageConfig(
        code="ja",
        name="Japanese",
        spacy_model="ja_core_news_lg",
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="cl-tohoku/bert-base-japanese-whole-word-masking",
        script="japanese",
        tokenization_notes="Mixed Kanji/Hiragana/Katakana; MeCab-based tokenizer preferred",
    ),
    "ko": LanguageConfig(
        code="ko",
        name="Korean",
        spacy_model=None,
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="snunlp/KR-FinBert-SC",
        script="hangul",
        tokenization_notes="Agglutinative morphology; Eojeol segmentation required",
    ),
    # ── Middle East / South Asia ─────────────────────────────────────────
    "ar": LanguageConfig(
        code="ar",
        name="Arabic",
        spacy_model=None,
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="asafaya/bert-base-arabic",
        script="arabic",
        tokenization_notes="RTL; diacritics (tashkeel) should be stripped before scoring",
    ),
    "fa": LanguageConfig(
        code="fa",
        name="Persian (Farsi)",
        spacy_model=None,
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="HooshvareLab/bert-fa-base-uncased",
        script="arabic",
        tokenization_notes="RTL; zero-width non-joiner (ZWNJ) handling required",
    ),
    "hi": LanguageConfig(
        code="hi",
        name="Hindi",
        spacy_model=None,
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="ai4bharat/indic-bert",
        script="devanagari",
        tokenization_notes="Devanagari script; Sandhi splitting affects token boundaries",
    ),
    # ── South-East Asia ──────────────────────────────────────────────────
    "vi": LanguageConfig(
        code="vi",
        name="Vietnamese",
        spacy_model=None,
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="vinai/phobert-base",
        script="latin",
        tokenization_notes="Tonal diacritics are meaningful; whitespace-separated syllables",
    ),
    "id": LanguageConfig(
        code="id",
        name="Indonesian",
        spacy_model=None,
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="cahya/bert-base-indonesian-522M",
        script="latin",
        tokenization_notes="Affixation-heavy; root-form extraction boosts recall",
    ),
    "tr": LanguageConfig(
        code="tr",
        name="Turkish",
        spacy_model=None,
        sentence_model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        tokenizer="dbmdz/bert-base-turkish-cased",
        script="latin",
        tokenization_notes="Agglutinative; one word can encode an entire clause",
    ),
}


# ---------------------------------------------------------------------------
# MultilingualEngine
# ---------------------------------------------------------------------------


class MultilingualEngine:
    """
    Engine with automatic language detection and multi-language processing.

    Heavy dependencies (sentence-transformers, fasttext, spacy, stanza) are
    imported lazily inside _load_base_models() and _get_language_models().
    The engine can be imported and instantiated even when those packages are
    absent — methods that require them will raise ImportError with a clear
    install hint.
    """

    _HEAVY_DEPS_ERROR = (
        "Full multilingual execution requires: sentence-transformers, "
        "fasttext, spacy, and langdetect.\n"
        "Install with: pip install sentence-transformers fasttext langdetect spacy"
    )

    def __init__(self, eager_load: bool = False) -> None:
        """
        Args:
            eager_load: If True, load base ML models immediately (requires
                        all heavy deps). If False (default), models are loaded
                        on first use.
        """
        self.language_models: dict[str, Any] = {}
        self._models_loaded = False

        self._universal_embedder: Any = None
        self._xlm_tokenizer: Any = None
        self._xlm_model: Any = None
        self._language_detector: Any = None

        if eager_load:
            self._load_base_models()

    # ------------------------------------------------------------------
    # Internal: lazy model loading
    # ------------------------------------------------------------------

    def _load_base_models(self) -> None:
        """Load base multilingual models (lazy — called on first use)."""
        if self._models_loaded:
            return

        try:
            import fasttext  # type: ignore
            from sentence_transformers import SentenceTransformer  # type: ignore

            from transformers import AutoModel, AutoTokenizer  # type: ignore
        except ImportError as exc:
            raise ImportError(self._HEAVY_DEPS_ERROR) from exc

        self._language_detector = fasttext.load_model("lid.176.bin")
        self._universal_embedder = SentenceTransformer("sentence-transformers/LaBSE")
        self._xlm_tokenizer = AutoTokenizer.from_pretrained("xlm-roberta-base")
        self._xlm_model = AutoModel.from_pretrained("xlm-roberta-base")
        self._models_loaded = True

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def detect_language(self, text: str) -> str:
        """
        Detect the dominant language of *text*.

        Returns an ISO 639-1 code. Falls back to 'en' when the detected
        language has no entry in LANGUAGE_CONFIGS.
        """
        self._load_base_models()

        try:
            import langdetect  # type: ignore

            lang = langdetect.detect(text)
            if lang in LANGUAGE_CONFIGS:
                return lang
        except Exception:
            pass

        predictions = self._language_detector.predict(text, k=1)
        lang_code = predictions[0][0].replace("__label__", "")[:2]
        return lang_code if lang_code in LANGUAGE_CONFIGS else "en"

    async def extract_multilingual(
        self,
        text: str,
        language: str | None = None,
        **kwargs: Any,
    ) -> list[Keyword]:
        """
        Extract keywords with automatic language handling.

        Args:
            text:     Input document.
            language: ISO 639-1 code. Auto-detected when omitted.
            **kwargs: Forwarded to SemanticIntelligenceEngine.extract_async().

        Returns:
            List of Keyword objects, sorted by score descending.
        """
        import logging

        logger = logging.getLogger(__name__)

        # Import engine here to avoid circular import at module level
        from sie_x.core.engine import SemanticIntelligenceEngine  # type: ignore
        from sie_x.core.models import Keyword  # type: ignore  # noqa: F401

        if not language:
            language = self.detect_language(text)

        logger.info("Processing text in %s", language)

        models = await self._get_language_models(language)

        engine = SemanticIntelligenceEngine(
            language_model=models["sentence_model"],
            nlp=models["nlp"],
        )

        keywords = await engine.extract_async(text, **kwargs)
        keywords = self._apply_language_rules(keywords, language)
        return keywords

    async def _get_language_models(self, language: str) -> dict[str, Any]:
        """Get (or lazily load) language-specific models."""
        self._load_base_models()

        if language not in self.language_models:
            config = LANGUAGE_CONFIGS.get(language)

            if not config:
                return {
                    "sentence_model": self._universal_embedder,
                    "nlp": None,
                    "tokenizer": self._xlm_tokenizer,
                }

            try:
                from sentence_transformers import SentenceTransformer  # type: ignore

                from transformers import AutoTokenizer  # type: ignore
            except ImportError as exc:
                raise ImportError(self._HEAVY_DEPS_ERROR) from exc

            models: dict[str, Any] = {}
            models["sentence_model"] = SentenceTransformer(config.sentence_model)

            if config.spacy_model:
                import os
                import sys

                sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
                try:
                    from core.utils import load_spacy_model  # type: ignore

                    models["nlp"] = load_spacy_model(config.spacy_model)
                except Exception:
                    models["nlp"] = None
            else:
                try:
                    import stanza  # type: ignore

                    stanza.download(language)
                    models["nlp"] = stanza.Pipeline(language)
                except ImportError:
                    models["nlp"] = None

            models["tokenizer"] = AutoTokenizer.from_pretrained(config.tokenizer)
            self.language_models[language] = models

        return self.language_models[language]

    def _apply_language_rules(self, keywords: list[Keyword], language: str) -> list[Keyword]:
        """Apply language-specific post-processing rules."""
        if language == "zh":
            keywords = self._chinese_postprocessing(keywords)
        elif language == "ar":
            keywords = self._arabic_postprocessing(keywords)
        elif language == "ja":
            keywords = self._japanese_postprocessing(keywords)
        return keywords

    # ------------------------------------------------------------------
    # Language-specific post-processors (stubs — override as needed)
    # ------------------------------------------------------------------

    def _chinese_postprocessing(self, keywords: list[Keyword]) -> list[Keyword]:
        """Handle Chinese word-segmentation artefacts."""
        return keywords

    def _arabic_postprocessing(self, keywords: list[Keyword]) -> list[Keyword]:
        """Strip diacritics and handle RTL display artefacts."""
        return keywords

    def _japanese_postprocessing(self, keywords: list[Keyword]) -> list[Keyword]:
        """Handle kanji / kana boundary issues."""
        return keywords
