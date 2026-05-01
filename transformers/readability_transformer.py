"""
ReadabilityTransformer — keyword re-scoring by plain-language accessibility.

Use case
--------
Content teams writing for general audiences (consumer health, public-sector
communications, plain-language marketing) need keywords that real readers will
understand — not just high-relevance technical terms.

This transformer re-ranks an extracted keyword list by a *readability score*
that combines:
  1. Word length penalty (longer words are harder to read)
  2. Syllable count estimate (more syllables = more cognitive load)
  3. Jargon pattern penalty (acronyms, slash-compounds, hyphen chains)
  4. Frequency/familiarity proxy (very short common words score low because
     they are not informative; sweet spot is 4-10 chars)

The readability score is blended with the original extraction score using a
configurable weight so callers can tune between "most relevant" and "most
readable":

    final_score = (1 - weight) * original_score + weight * readability_score

No external dependencies — pure stdlib.

Usage
-----
    from sie_x.transformers.readability_transformer import ReadabilityTransformer
    from sie_x.transformers.loader import TransformerLoader

    TransformerLoader.register("readability", ReadabilityTransformer)
    loader = TransformerLoader(engine)
    transformer = loader.load("readability")

    keywords = engine.extract("...")  # or any List[Keyword]
    readable_keywords = transformer.transform_extraction(keywords)

Or with custom weight:
    transformer = ReadabilityTransformer(readability_weight=0.6)
    transformer.inject(engine)
    readable_keywords = transformer.transform_extraction(keywords)
"""

from __future__ import annotations

import re
from typing import Dict, List

from sie_x.transformers.base import BaseTransformer
from sie_x.core.models import Keyword


# ---------------------------------------------------------------------------
# Jargon / complexity patterns
# ---------------------------------------------------------------------------

# Pure-uppercase token with 2+ chars → likely acronym (API, NLP, GDPR …)
_ACRONYM_RE = re.compile(r"^[A-Z]{2,}$")

# Contains a slash → slash-compound (e.g. "input/output", "B2B/B2C")
_SLASH_RE = re.compile(r"/")

# Three or more hyphens in phrase OR starts with digit
_HYPHEN_CHAIN_RE = re.compile(r"(\w+-){2,}\w+")
_LEADING_DIGIT_RE = re.compile(r"^\d")

# Parenthetical abbreviation pattern: "term (ABBR)" or "term(ABBR)"
_PARENS_ABBR_RE = re.compile(r"\([A-Z]{2,}\)")


def _count_syllables(word: str) -> int:
    """
    Rough syllable counter using vowel-group heuristic.

    Not linguistically perfect, but good enough for relative comparisons.
    Minimum 1 syllable per non-empty word.
    """
    word = word.lower().strip(".,;:!?\"'")
    if not word:
        return 0
    # Count vowel groups (consecutive vowels = one syllable unit)
    vowels = "aeiouy"
    count = 0
    prev_vowel = False
    for ch in word:
        is_vowel = ch in vowels
        if is_vowel and not prev_vowel:
            count += 1
        prev_vowel = is_vowel
    # Silent-e rule: subtract if ends in 'e' and more than 1 syllable counted
    if word.endswith("e") and count > 1:
        count -= 1
    return max(1, count)


def _readability_score(text: str) -> float:
    """
    Return a readability score in [0.0, 1.0] for a keyword text.

    Higher = more accessible / plain-language friendly.

    Scoring components (each 0-1, averaged):
      a. Length score        — sweet spot 4-10 chars; penalty outside range
      b. Syllable score      — inversely proportional to avg syllables/word
      c. Jargon penalty      — 0 = jargon detected, 1 = clean
      d. Word-count score    — single-word keywords score slightly higher
                               (multi-word phrases are fine; very long not)
    """
    words = text.split()
    if not words:
        return 0.0

    char_len = len(text)

    # --- (a) Length score ---
    if 4 <= char_len <= 10:
        length_score = 1.0
    elif char_len < 4:
        # Very short: not informative
        length_score = max(0.0, char_len / 4.0) * 0.6
    else:
        # > 10 chars: increasingly penalised
        length_score = max(0.0, 1.0 - (char_len - 10) / 30.0)

    # --- (b) Syllable score ---
    total_syllables = sum(_count_syllables(w) for w in words)
    avg_syllables = total_syllables / len(words)
    # Ideal: 1-2 syllables/word. Penalise above 3.
    if avg_syllables <= 2.0:
        syllable_score = 1.0
    elif avg_syllables <= 3.0:
        syllable_score = 1.0 - (avg_syllables - 2.0) * 0.4
    else:
        syllable_score = max(0.0, 0.6 - (avg_syllables - 3.0) * 0.2)

    # --- (c) Jargon penalty ---
    jargon_score = 1.0
    for word in words:
        if _ACRONYM_RE.match(word):
            jargon_score *= 0.5
            break
    if _SLASH_RE.search(text):
        jargon_score *= 0.7
    if _HYPHEN_CHAIN_RE.match(text):
        jargon_score *= 0.6
    if _LEADING_DIGIT_RE.match(text):
        jargon_score *= 0.8
    if _PARENS_ABBR_RE.search(text):
        jargon_score *= 0.6
    jargon_score = max(0.0, jargon_score)

    # --- (d) Word-count score ---
    n_words = len(words)
    if n_words <= 3:
        word_count_score = 1.0
    else:
        word_count_score = max(0.0, 1.0 - (n_words - 3) * 0.15)

    return (length_score + syllable_score + jargon_score + word_count_score) / 4.0


# ---------------------------------------------------------------------------
# Transformer
# ---------------------------------------------------------------------------

class ReadabilityTransformer(BaseTransformer):
    """
    Re-ranks extracted keywords by plain-language readability.

    Parameters
    ----------
    readability_weight : float
        Blend weight in [0.0, 1.0]. Controls how much readability influences
        the final score relative to the original extraction score.

        0.0  → no change (pure extraction score)
        0.5  → equal blend (default)
        1.0  → pure readability score, ignores extraction relevance

    top_k : int | None
        If set, return only the top-k keywords after re-ranking.
        None (default) returns all keywords.

    min_readability : float
        Discard keywords whose readability score is below this threshold
        before blending. Useful to aggressively filter jargon.
        Default 0.0 (no filtering).
    """

    def __init__(
        self,
        readability_weight: float = 0.5,
        top_k: int | None = None,
        min_readability: float = 0.0,
    ) -> None:
        super().__init__()
        if not 0.0 <= readability_weight <= 1.0:
            raise ValueError(
                f"readability_weight must be in [0.0, 1.0], got {readability_weight}"
            )
        if min_readability < 0.0 or min_readability > 1.0:
            raise ValueError(
                f"min_readability must be in [0.0, 1.0], got {min_readability}"
            )
        self.readability_weight = readability_weight
        self.top_k = top_k
        self.min_readability = min_readability

    # ------------------------------------------------------------------
    # BaseTransformer contract
    # ------------------------------------------------------------------

    def get_domain(self) -> str:
        return "readability"

    def transform_extraction(self, keywords: List[Keyword]) -> List[Keyword]:
        """
        Score each keyword for readability, blend with original score, re-rank.

        The original score is preserved in keyword.metadata["original_score"]
        so callers can always recover it. The computed readability score is
        stored in keyword.metadata["readability_score"].
        """
        if not keywords:
            return keywords

        results: List[Keyword] = []

        for kw in keywords:
            r_score = _readability_score(kw.text)

            # Apply min_readability filter
            if r_score < self.min_readability:
                continue

            # Blend scores
            blended = (
                (1.0 - self.readability_weight) * kw.score
                + self.readability_weight * r_score
            )
            # Clamp to valid range
            blended = min(1.0, max(0.0, blended))

            # Build updated metadata (copy to avoid mutating shared state)
            updated_meta = dict(kw.metadata)
            updated_meta["original_score"] = kw.score
            updated_meta["readability_score"] = round(r_score, 4)
            updated_meta["readability_weight"] = self.readability_weight

            # Pydantic v2 uses model_copy; v1 uses copy
            try:
                new_kw = kw.model_copy(update={"score": blended, "metadata": updated_meta})
            except AttributeError:
                new_kw = kw.copy(update={"score": blended, "metadata": updated_meta})

            results.append(new_kw)

        results.sort(key=lambda k: k.score, reverse=True)

        if self.top_k is not None:
            results = results[: self.top_k]

        return results

    def get_explanation_hooks(self) -> Dict[str, object]:
        """Expose readability score as an XAI hook."""
        return {
            "readability_reason": lambda kw: (
                f"readability={kw.metadata.get('readability_score', 'n/a'):.3f}"
                if isinstance(kw.metadata.get("readability_score"), float)
                else "readability score not computed"
            )
        }

    def __repr__(self) -> str:
        return (
            f"ReadabilityTransformer("
            f"domain={self.get_domain()!r}, "
            f"weight={self.readability_weight}, "
            f"top_k={self.top_k}, "
            f"min_readability={self.min_readability}, "
            f"engine={'attached' if self.engine is not None else 'unattached'})"
        )
