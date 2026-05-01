"""
Tests for ReadabilityTransformer.

Run with:
    cd D:/sie_x
    python -m pytest tests/test_readability_transformer.py -v

Or without pytest:
    python tests/test_readability_transformer.py
"""

import sys
import os

# Allow running from repo root or directly
# D:/sie_x/ is the package itself; its parent (D:/) must be on sys.path
_this_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_parent_dir = os.path.dirname(_this_dir)
for _p in (_parent_dir, _this_dir):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sie_x.transformers.readability_transformer import (
    ReadabilityTransformer,
    _readability_score,
    _count_syllables,
)
from sie_x.transformers.loader import TransformerLoader
from sie_x.core.models import Keyword


# ---------------------------------------------------------------------------
# Helper: build a Keyword with minimal required fields
# ---------------------------------------------------------------------------

def make_kw(text: str, score: float = 0.8, kw_type: str = "CONCEPT") -> Keyword:
    return Keyword(text=text, score=score, type=kw_type)


# ---------------------------------------------------------------------------
# Unit tests — syllable counter
# ---------------------------------------------------------------------------

def test_syllable_single():
    assert _count_syllables("cat") == 1
    assert _count_syllables("dog") == 1


def test_syllable_multi():
    assert _count_syllables("machine") >= 2
    assert _count_syllables("information") >= 4


def test_syllable_empty():
    assert _count_syllables("") == 0


# ---------------------------------------------------------------------------
# Unit tests — readability score function
# ---------------------------------------------------------------------------

def test_readability_plain_word():
    score = _readability_score("data")
    assert 0.0 <= score <= 1.0
    assert score > 0.5, f"'data' should be readable, got {score}"


def test_readability_acronym_lower():
    plain = _readability_score("analysis")
    acronym = _readability_score("NLP")
    # NLP is a 3-char uppercase acronym — should score lower than plain word
    assert acronym < plain, f"acronym {acronym:.3f} should < plain {plain:.3f}"


def test_readability_long_jargon():
    jargon = _readability_score("electroencephalography")
    simple = _readability_score("brain scan")
    assert simple > jargon, f"'brain scan' {simple:.3f} should > jargon {jargon:.3f}"


def test_readability_slash_compound():
    no_slash = _readability_score("input output")
    slash = _readability_score("input/output")
    assert no_slash >= slash, "slash compound should not score higher than plain equivalent"


def test_readability_bounds():
    for text in ["a", "the", "data", "artificial intelligence", "GDPR", "NLP/ML-pipeline"]:
        s = _readability_score(text)
        assert 0.0 <= s <= 1.0, f"score out of bounds for {text!r}: {s}"


# ---------------------------------------------------------------------------
# Transformer tests
# ---------------------------------------------------------------------------

def test_get_domain():
    t = ReadabilityTransformer()
    assert t.get_domain() == "readability"


def test_transform_empty():
    t = ReadabilityTransformer()
    assert t.transform_extraction([]) == []


def test_transform_preserves_metadata():
    t = ReadabilityTransformer(readability_weight=0.5)
    kw = make_kw("data", score=0.9)
    result = t.transform_extraction([kw])
    assert len(result) == 1
    assert "original_score" in result[0].metadata
    assert result[0].metadata["original_score"] == 0.9
    assert "readability_score" in result[0].metadata


def test_transform_scores_in_range():
    t = ReadabilityTransformer(readability_weight=0.5)
    keywords = [
        make_kw("machine learning", score=0.9),
        make_kw("API", score=0.8),
        make_kw("data", score=0.7),
        make_kw("GDPR compliance framework", score=0.85),
        make_kw("network", score=0.75),
    ]
    result = t.transform_extraction(keywords)
    for kw in result:
        assert 0.0 <= kw.score <= 1.0, f"score out of range for {kw.text!r}: {kw.score}"


def test_transform_reranks_readable_higher():
    """
    With high readability weight, a plain short keyword should outscore
    a jargon-heavy keyword even if the jargon keyword had higher original score.
    """
    t = ReadabilityTransformer(readability_weight=0.9)
    jargon_kw = make_kw("NLP/ML-pipeline", score=0.95)
    plain_kw = make_kw("language tool", score=0.60)
    result = t.transform_extraction([jargon_kw, plain_kw])
    # plain_kw should rank first after readability boosting
    assert result[0].text == "language tool", (
        f"Expected 'language tool' first, got {result[0].text!r} "
        f"(scores: plain={plain_kw.score}, jargon={jargon_kw.score})"
    )


def test_min_readability_filter():
    t = ReadabilityTransformer(min_readability=0.7)
    keywords = [
        make_kw("AAAA", score=0.9),   # 4-char acronym — jargon penalty, may fall below 0.7
        make_kw("water", score=0.5),  # plain, readable
    ]
    result = t.transform_extraction(keywords)
    texts = [k.text for k in result]
    # "water" should survive the filter; "AAAA" may or may not depending on score
    assert "water" in texts, f"'water' should pass min_readability=0.7, got: {texts}"


def test_top_k():
    t = ReadabilityTransformer(top_k=2)
    keywords = [make_kw(f"keyword{i}", score=0.5) for i in range(5)]
    result = t.transform_extraction(keywords)
    assert len(result) == 2


def test_weight_zero_identity():
    """readability_weight=0 should leave scores unchanged."""
    t = ReadabilityTransformer(readability_weight=0.0)
    keywords = [make_kw("data", score=0.77), make_kw("NLP", score=0.88)]
    result = t.transform_extraction(keywords)
    result_by_text = {k.text: k for k in result}
    assert abs(result_by_text["data"].score - 0.77) < 1e-6
    assert abs(result_by_text["NLP"].score - 0.88) < 1e-6


def test_weight_one_pure_readability():
    """readability_weight=1 should ignore original score entirely."""
    t = ReadabilityTransformer(readability_weight=1.0)
    keywords = [make_kw("data", score=0.1), make_kw("NLP", score=0.99)]
    result = t.transform_extraction(keywords)
    result_by_text = {k.text: k for k in result}
    # Score should equal readability score regardless of original
    expected_data_r = _readability_score("data")
    assert abs(result_by_text["data"].score - expected_data_r) < 1e-6


def test_explanation_hooks():
    t = ReadabilityTransformer()
    t.transform_extraction([make_kw("data")])  # populate metadata
    hooks = t.get_explanation_hooks()
    assert "readability_reason" in hooks
    assert callable(hooks["readability_reason"])


def test_invalid_weight():
    try:
        ReadabilityTransformer(readability_weight=1.5)
        assert False, "Should have raised ValueError"
    except ValueError:
        pass


# ---------------------------------------------------------------------------
# Loader integration test
# ---------------------------------------------------------------------------

def test_loader_registration():
    # Ensure registry starts with readability (or register it)
    TransformerLoader.register("readability", ReadabilityTransformer)
    assert "readability" in TransformerLoader.list_registered()


def test_loader_load_without_engine():
    """
    TransformerLoader.load() requires an engine at construction time.
    Test the transformer standalone (inject None) as a smoke test.
    """
    t = ReadabilityTransformer()
    # Manually inject None (engine is not required for transform_extraction)
    t.engine = None
    keywords = [make_kw("health data", score=0.8), make_kw("API", score=0.9)]
    result = t.transform_extraction(keywords)
    assert len(result) == 2
    print("Standalone transform OK:", [(k.text, round(k.score, 3)) for k in result])


# ---------------------------------------------------------------------------
# Entrypoint for running without pytest
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    tests = [
        test_syllable_single,
        test_syllable_multi,
        test_syllable_empty,
        test_readability_plain_word,
        test_readability_acronym_lower,
        test_readability_long_jargon,
        test_readability_slash_compound,
        test_readability_bounds,
        test_get_domain,
        test_transform_empty,
        test_transform_preserves_metadata,
        test_transform_scores_in_range,
        test_transform_reranks_readable_higher,
        test_min_readability_filter,
        test_top_k,
        test_weight_zero_identity,
        test_weight_one_pure_readability,
        test_explanation_hooks,
        test_invalid_weight,
        test_loader_registration,
        test_loader_load_without_engine,
    ]

    passed = 0
    failed = 0
    for test_fn in tests:
        try:
            test_fn()
            print(f"  PASS  {test_fn.__name__}")
            passed += 1
        except Exception as e:
            print(f"  FAIL  {test_fn.__name__}: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed out of {len(tests)} tests")
    if failed:
        sys.exit(1)
