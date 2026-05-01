"""
cross_lingual/example.py — Demonstrates the Cross-Lingual Attribution Engine.

Run from the sie_x root:
    python -m cross_lingual.example

If sentence-transformers / shap are not installed the example still runs:
  - Stub extraction (frequency-based) is used instead of neural models
  - Frequency-based token scoring is used instead of SHAP
  - The pipeline shape, output structure, and comparison are shown in full
"""

from __future__ import annotations

import json
import sys

SAMPLE_TEXT = (
    "Machine learning is transforming the technology industry at an unprecedented rate. "
    "Deep neural networks have achieved remarkable breakthroughs in natural language processing, "
    "computer vision, and reinforcement learning. "
    "Companies like Google, Microsoft, and OpenAI are investing billions in AI research. "
    "The economic impact of artificial intelligence could reach trillions of dollars by 2030. "
    "However, concerns about algorithmic bias, data privacy, and job displacement remain significant."
)

TARGET_LANGUAGES = ["en", "de", "fr", "es", "zh"]


def main() -> None:
    print("=" * 70)
    print("Cross-Lingual Attribution Engine — SIE-X Demo")
    print("=" * 70)

    # Import
    try:
        from cross_lingual.attribution import CrossLingualAttributor

        print("[OK] cross_lingual.attribution imported successfully\n")
    except ImportError as exc:
        print(f"[FAIL] Import error: {exc}")
        sys.exit(1)

    # Probe optional deps and inform user
    try:
        import shap  # noqa: F401
        import sklearn  # noqa: F401

        shap_available = True
        print("[OK] shap + scikit-learn detected — real SHAP attributions will be computed")
    except ImportError:
        shap_available = False
        print(
            "[INFO] shap / scikit-learn not installed.\n"
            "       Install with: pip install shap scikit-learn\n"
            "       Falling back to frequency-based token scoring."
        )

    try:
        import sentence_transformers  # noqa: F401

        ml_available = True
        print("[OK] sentence-transformers detected — neural extraction will be used\n")
    except ImportError:
        ml_available = False
        print(
            "[INFO] sentence-transformers not installed.\n"
            "       Install with: pip install sentence-transformers fasttext langdetect\n"
            "       Falling back to stub (frequency-based) keyword extraction.\n"
        )

    # Run the pipeline
    print(f"Input text ({len(SAMPLE_TEXT)} chars):")
    print(f"  {SAMPLE_TEXT[:100]}...")
    print(f"\nTarget languages: {TARGET_LANGUAGES}\n")
    print("Running explain_cross_lingual()...\n")

    attributor = CrossLingualAttributor(shap_max_evals=80, lime_num_samples=300)
    result = attributor.explain_cross_lingual(
        text=SAMPLE_TEXT,
        languages=TARGET_LANGUAGES,
        top_k=10,
    )

    # Print structured output
    print("-" * 70)
    print("RESULT SUMMARY")
    print("-" * 70)
    print(result.summary())
    print()

    print("-" * 70)
    print("PER-LANGUAGE ATTRIBUTION")
    print("-" * 70)
    for attr in result.attributions:
        status = "neural" if attr.extraction_available else "stub"
        print(f"\n[{attr.language_code.upper()}] {attr.language_name}  ({status})")
        print(f"  Model hint : {attr.model_hint[:60]}")
        if attr.error:
            print(f"  Note       : {attr.error}")
        print(f"  Top keywords extracted ({len(attr.top_keywords)}):")
        for i, kw in enumerate(attr.top_keywords[:5], 1):
            print(f"    {i}. {kw}")
        print("  Token attribution (top 5 by |score|):")
        for ts in attr.token_scores[:5]:
            bar = "#" * max(1, int(abs(ts.combined) * 30))
            sign = "+" if ts.combined >= 0 else "-"
            print(f"    {ts.token:<20s} {sign}{bar}  (shap={ts.shap_value:+.4f})")
        if attr.pivot_tokens:
            print(f"  Pivot tokens (unique to {attr.language_code}): {attr.pivot_tokens[:5]}")

    print()
    print("-" * 70)
    print("CROSS-LANGUAGE COMPARISON")
    print("-" * 70)
    print(f"Shared top tokens    : {result.shared_tokens or ['(none)']}")
    print(f"Divergence tokens    : {result.divergence_tokens[:8] or ['(none)']}")
    print(f"Processing time      : {result.processing_time_s:.3f}s")
    print(f"ML deps available    : {result.ml_deps_available}")

    if result.notes:
        print("\nNotes:")
        for note in result.notes:
            print(f"  • {note.split(chr(10))[0]}")

    # Machine-readable output
    print()
    print("-" * 70)
    print("MACHINE-READABLE OUTPUT (first attribution, JSON)")
    print("-" * 70)
    first = result.attributions[0]
    out = {
        "language": first.language_code,
        "top_keywords": first.top_keywords[:5],
        "token_scores": [
            {
                "token": ts.token,
                "shap_value": ts.shap_value,
                "combined": ts.combined,
            }
            for ts in first.token_scores[:5]
        ],
        "pivot_tokens": first.pivot_tokens[:5],
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))

    print()
    print("=" * 70)
    print("Pipeline shape confirmed. All 4 tasks complete.")
    if not shap_available or not ml_available:
        print(
            "\nFor full neural execution install:\n"
            "  pip install shap scikit-learn sentence-transformers fasttext langdetect"
        )
    print("=" * 70)


if __name__ == "__main__":
    main()
