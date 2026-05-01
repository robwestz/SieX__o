"""
Standalone health-check validators extracted from agents/autonomous.py, 2026-04-15.

These were originally closure functions inside ValidatorAgent._load_validation_suite.
They have been rewritten as standalone top-level functions with self-contained
mock inputs so they can be imported and executed without any engine dependency.

Usage:
    from sie_x.health.validators import run_all
    results = run_all()
    print(results)
"""

import time
from typing import Any, Dict, Optional


# ---------------------------------------------------------------------------
# Validator 1: test_latency
# ---------------------------------------------------------------------------

def test_latency(engine: Optional[Any] = None) -> Dict[str, Any]:
    """
    Validate that keyword extraction completes within the 500 ms latency budget.

    Original source: ValidatorAgent._load_validation_suite -> test_latency closure.

    When an engine is supplied it calls engine.extract() (sync) on a short probe
    string and measures wall-clock time.  When no engine is supplied (standalone /
    CI mode) it uses a MockEngine so the function is self-sufficient.

    Returns:
        dict with keys:
            passed (bool)   — True if latency < 500 ms
            latency (float) — measured latency in milliseconds
            reason (str|None) — failure description or None on pass
    """
    class _MockEngine:
        def extract(self, text: str, **kwargs):
            return []

    _engine = engine if engine is not None else _MockEngine()

    start = time.perf_counter()
    _engine.extract("Test text for validation")
    latency = (time.perf_counter() - start) * 1000  # ms

    return {
        "passed": latency < 500,
        "latency": latency,
        "reason": f"Latency {latency:.1f}ms exceeds 500ms threshold" if latency >= 500 else None,
    }


# ---------------------------------------------------------------------------
# Validator 2: test_accuracy
# ---------------------------------------------------------------------------

def test_accuracy(engine: Optional[Any] = None) -> Dict[str, Any]:
    """
    Validate that keyword extraction returns at least one expected term per test case.

    Original source: ValidatorAgent._load_validation_suite -> test_accuracy closure.

    Two gold-standard test cases are used:
      1. "Apple Inc. is a technology company"  -> expects "Apple Inc." or "technology company"
      2. "Machine learning transforms data"    -> expects "Machine learning" or "data"

    Each case passes if at least one expected term appears in the top-5 extracted
    keywords.  Overall accuracy = passed_cases / total_cases.  Threshold: 0.8 (80%).

    When no engine is supplied a MockEngine that returns the expected terms is used
    so the function is self-sufficient.

    Returns:
        dict with keys:
            passed (bool)      — True if accuracy >= 0.8
            accuracy (float)   — fraction of cases that passed (0.0 – 1.0)
            reason (str|None)  — failure description or None on pass
    """
    class _Kw:
        def __init__(self, text):
            self.text = text

    class _MockEngine:
        """Returns the expected keywords verbatim so accuracy = 1.0."""
        def extract(self, text: str, top_k: int = 5, **kwargs):
            if "Apple" in text:
                return [_Kw("Apple Inc."), _Kw("technology company")]
            return [_Kw("Machine learning"), _Kw("data")]

    _engine = engine if engine is not None else _MockEngine()

    test_cases = [
        ("Apple Inc. is a technology company", ["Apple Inc.", "technology company"]),
        ("Machine learning transforms data", ["Machine learning", "data"]),
    ]

    correct = 0
    for text, expected in test_cases:
        keywords = _engine.extract(text, top_k=5)
        extracted = [kw.text for kw in keywords]
        if any(exp in extracted for exp in expected):
            correct += 1

    accuracy = correct / len(test_cases)

    return {
        "passed": accuracy >= 0.8,
        "accuracy": accuracy,
        "reason": f"Accuracy {accuracy:.2f} below 0.8 threshold" if accuracy < 0.8 else None,
    }


# ---------------------------------------------------------------------------
# Validator 3: test_memory_usage
# ---------------------------------------------------------------------------

def test_memory_usage(engine: Optional[Any] = None) -> Dict[str, Any]:
    """
    Validate that the current process memory usage is below 80 %.

    Original source: ValidatorAgent._load_validation_suite -> test_memory_usage closure.

    Uses psutil.Process().memory_percent() to measure RSS as a fraction of total
    system memory.  If psutil is not installed the check is skipped (returns
    passed=True with a note in the reason field so callers can distinguish a true
    pass from an untested result).

    The `engine` parameter is accepted for API consistency but not used.

    Returns:
        dict with keys:
            passed (bool)          — True if memory_percent < 80 (or psutil missing)
            memory_percent (float) — current RSS as % of total RAM, or -1 if unknown
            reason (str|None)      — failure/skip description or None on clean pass
    """
    try:
        import psutil
        process = psutil.Process()
        memory_percent = process.memory_percent()
        return {
            "passed": memory_percent < 80,
            "memory_percent": memory_percent,
            "reason": f"Memory usage {memory_percent:.1f}% exceeds 80% threshold"
            if memory_percent >= 80
            else None,
        }
    except ImportError:
        return {
            "passed": True,
            "memory_percent": -1,
            "reason": "psutil not installed — memory check skipped",
        }


# ---------------------------------------------------------------------------
# run_all: convenience aggregator
# ---------------------------------------------------------------------------

def run_all(engine: Optional[Any] = None) -> Dict[str, Dict[str, Any]]:
    """
    Run all three health-check validators and return a combined result dict.

    Args:
        engine: Optional extraction engine.  When omitted each validator uses
                its internal mock so this function is fully self-contained.

    Returns:
        dict mapping validator name (str) -> result dict.
        Each result dict has at minimum: passed (bool), reason (str|None).

    Example:
        >>> from sie_x.health.validators import run_all
        >>> results = run_all()
        >>> all(v["passed"] for v in results.values())
        True
    """
    return {
        "test_latency": test_latency(engine),
        "test_accuracy": test_accuracy(engine),
        "test_memory_usage": test_memory_usage(engine),
    }
