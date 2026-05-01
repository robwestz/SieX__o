"""
ContentWriterAdapter — SIE-X adapter for content-writing LLMs.

Takes a PipelineResult (keywords, scores, entity types, metadata) and produces
smart_constraints that drive a content-writing LLM.

Constraint structure
--------------------
    semantic_keywords      — top keywords with score and count
    must_mention_entities  — high-confidence ORG/PERSON/LOC keywords
    tone                   — derived from entity-type distribution
    structural_hints       — suggested H2 sections from keyword clusters
    source_requirements    — keywords that warrant citation backing
    length_guidance        — word-count range based on keyword density

Pairs with: D:/sie_x/prompts/content_writer.md

Usage::

    import sys
    sys.path.insert(0, "D:/")

    from sie_x.core.simple_engine import SimpleSemanticEngine
    from sie_x.core.pipeline import Pipeline, ExtractStep
    from sie_x.adapters.content_writer import ContentWriterAdapter

    engine = SimpleSemanticEngine()
    result = Pipeline("cw").add_step(ExtractStep(engine)).run_sync(
        "Machine learning is transforming the healthcare industry."
    )
    adapter = ContentWriterAdapter()
    output = adapter.adapt(result)
    print(output.constraints["tone"])            # → "technical"
    print(output.to_prompt_context())            # inject into LLM prompt
"""

from __future__ import annotations

import logging
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from sie_x.adapters.base import AdapterOutput, BaseAdapter
from sie_x.core.models import Keyword
from sie_x.core.pipeline import PipelineResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Keyword types treated as hard entities (must-mention candidates)
_ENTITY_TYPES = frozenset({"PERSON", "ORG", "LOC", "GPE", "PRODUCT", "WORK_OF_ART", "EVENT"})

# Keyword types that indicate technical / specialised vocabulary
_TECHNICAL_TYPES = frozenset({"CONCEPT", "TECHNOLOGY", "FIELD", "METHOD", "TOOL"})

# Types that suggest a citation is warranted
_CITATION_TYPES = frozenset({"STAT", "CLAIM", "FINDING", "STUDY", "PERSON", "ORG"})

# Score threshold to qualify as a "must mention" entity
_ENTITY_THRESHOLD = 0.65

# Score threshold for top semantic keywords
_SEMANTIC_THRESHOLD = 0.40

# Score threshold for citation-warranting keywords
_CITATION_THRESHOLD = 0.55

# Default word counts
_LENGTH_BASE = 800          # baseline article length in words
_LENGTH_PER_KEYWORD = 40    # additional words per keyword above threshold
_LENGTH_MIN = 400
_LENGTH_MAX = 3000


# ---------------------------------------------------------------------------
# ContentWriterAdapter
# ---------------------------------------------------------------------------

class ContentWriterAdapter(BaseAdapter):
    """
    Adapter that converts PipelineResult into content-writing constraints.

    Produces a constraints dict with six fields:

    semantic_keywords
        Top-N keywords sorted by score, each with text / score / count /
        type.  These are the primary SEO signals the writer should weave
        into the text naturally.

    must_mention_entities
        Named entities (ORG, PERSON, LOC …) with confidence >= threshold.
        The writer MUST mention all of these at least once.

    tone
        "technical", "neutral", or "approachable" — derived from the ratio
        of technical-type vs entity-type keywords.

    structural_hints
        Suggested H2 headings derived from keyword clusters.  The writer
        uses these as a loose outline; they are hints, not hard requirements.

    source_requirements
        Keywords that suggest citation backing (statistical claims, study
        results, named organisations).  The writer should cite a source when
        mentioning these.

    length_guidance
        Recommended word count range and target, based on keyword density
        and count.

    Configurable via constructor kwargs:

        top_k             Max semantic_keywords (default 15)
        entity_threshold  Min score to be a must_mention entity (default 0.65)
        max_hints         Max structural_hints (default 6)
    """

    def __init__(
        self,
        top_k: int = 15,
        entity_threshold: float = _ENTITY_THRESHOLD,
        max_hints: int = 6,
    ) -> None:
        self._top_k = top_k
        self._entity_threshold = entity_threshold
        self._max_hints = max_hints

    # ------------------------------------------------------------------
    # BaseAdapter interface
    # ------------------------------------------------------------------

    def get_domain(self) -> str:
        return "content-writing"

    def get_prompt_template_path(self) -> Path | None:
        return Path(__file__).parent.parent / "prompts" / "content_writer.md"

    def adapt(self, result: PipelineResult, context: dict = {}) -> AdapterOutput:
        """
        Convert a PipelineResult into content-writing constraints.

        Args:
            result:  Completed PipelineResult.
            context: Optional overrides:
                       top_k (int)            — override default keyword count
                       min_score (float)      — override _SEMANTIC_THRESHOLD
                       target_audience (str)  — injected into prompt_variables
                       platform (str)         — "blog", "linkedin", etc.

        Returns:
            AdapterOutput with populated constraints and prompt_variables.
        """
        warnings: list[str] = []

        # --- Validate input ---
        issues = self.validate_result(result)
        for issue in issues:
            warnings.append(issue)

        keywords = result.keywords or []
        top_k = int(context.get("top_k", self._top_k))
        min_score = float(context.get("min_score", _SEMANTIC_THRESHOLD))

        # --- Build semantic_keywords ---
        semantic_keywords = self._build_semantic_keywords(keywords, top_k, min_score)
        if not semantic_keywords:
            warnings.append("No keywords met the score threshold — using all available keywords")
            semantic_keywords = self._build_semantic_keywords(keywords, top_k, 0.0)

        # --- Build must_mention_entities ---
        must_mention = self._build_must_mention_entities(keywords)

        # --- Derive tone ---
        tone = self._derive_tone(keywords)

        # --- Build structural hints ---
        structural_hints = self._build_structural_hints(keywords, self._max_hints)

        # --- Build source requirements ---
        source_requirements = self._build_source_requirements(keywords)

        # --- Build length guidance ---
        length_guidance = self._build_length_guidance(
            keywords, result.metadata, context
        )

        # --- Assemble constraints ---
        constraints: dict[str, Any] = {
            "semantic_keywords": semantic_keywords,
            "must_mention_entities": must_mention,
            "tone": tone,
            "structural_hints": structural_hints,
            "source_requirements": source_requirements,
            "length_guidance": length_guidance,
        }

        # --- Build prompt_variables ---
        primary_topic = semantic_keywords[0]["text"] if semantic_keywords else "the topic"
        entity_names = [e["text"] for e in must_mention[:5]]
        keyword_list = ", ".join(k["text"] for k in semantic_keywords[:8])

        prompt_variables: dict[str, Any] = {
            "PRIMARY_TOPIC": primary_topic,
            "KEYWORD_LIST": keyword_list,
            "ENTITY_LIST": ", ".join(entity_names) if entity_names else "none identified",
            "TONE": tone,
            "WORD_COUNT_TARGET": str(length_guidance["target"]),
            "WORD_COUNT_MIN": str(length_guidance["min"]),
            "WORD_COUNT_MAX": str(length_guidance["max"]),
            "STRUCTURAL_HINTS": "\n".join(f"- {h}" for h in structural_hints),
            "SOURCE_REQUIREMENTS": ", ".join(source_requirements[:5]) if source_requirements else "none",
            "TARGET_AUDIENCE": str(context.get("target_audience", "general readers")),
            "PLATFORM": str(context.get("platform", "web article")),
        }

        # --- Metadata ---
        metadata: dict[str, Any] = {
            "keyword_count_raw": len(keywords),
            "keyword_count_used": len(semantic_keywords),
            "entity_count": len(must_mention),
            "pipeline_name": result.pipeline_name,
            "pipeline_errors": result.errors,
            "steps_executed": result.steps_executed,
        }

        if result.metadata.get("extraction"):
            metadata["extraction_stats"] = result.metadata["extraction"]

        logger.debug(
            "ContentWriterAdapter: %d keywords → %d semantic, %d entities, tone=%s",
            len(keywords),
            len(semantic_keywords),
            len(must_mention),
            tone,
        )

        return AdapterOutput(
            domain=self.get_domain(),
            constraints=constraints,
            prompt_variables=prompt_variables,
            metadata=metadata,
            warnings=warnings,
        )

    def validate_result(self, result: PipelineResult) -> list[str]:
        """Extend base check with content-writing-specific requirements."""
        issues = super().validate_result(result)

        if result.keywords and len(result.keywords) < 3:
            issues.append(
                f"Only {len(result.keywords)} keyword(s) found — "
                "structural_hints and tone derivation will be limited"
            )

        return issues

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_semantic_keywords(
        self, keywords: list[Keyword], top_k: int, min_score: float
    ) -> list[dict[str, Any]]:
        """Return top-k keywords sorted by score, above min_score."""
        filtered = [kw for kw in keywords if kw.score >= min_score]
        filtered.sort(key=lambda k: k.score, reverse=True)
        return [
            {
                "text": kw.text,
                "score": round(kw.score, 4),
                "count": kw.count,
                "type": kw.type,
            }
            for kw in filtered[:top_k]
        ]

    def _build_must_mention_entities(
        self, keywords: list[Keyword]
    ) -> list[dict[str, Any]]:
        """Return high-confidence named entities the writer must mention."""
        entities = [
            kw for kw in keywords
            if kw.type in _ENTITY_TYPES and kw.confidence >= self._entity_threshold
        ]
        entities.sort(key=lambda k: (k.confidence, k.score), reverse=True)
        return [
            {
                "text": kw.text,
                "type": kw.type,
                "confidence": round(kw.confidence, 4),
                "score": round(kw.score, 4),
            }
            for kw in entities
        ]

    def _derive_tone(self, keywords: list[Keyword]) -> str:
        """
        Derive tone from keyword type distribution.

        - Majority technical types → "technical"
        - Majority entity types → "neutral"
        - Mixed or concept-heavy → "approachable"
        """
        if not keywords:
            return "neutral"

        technical_count = sum(1 for kw in keywords if kw.type in _TECHNICAL_TYPES)
        entity_count = sum(1 for kw in keywords if kw.type in _ENTITY_TYPES)
        total = len(keywords)

        tech_ratio = technical_count / total
        entity_ratio = entity_count / total

        if tech_ratio >= 0.35:
            return "technical"
        elif entity_ratio >= 0.40:
            return "neutral"
        else:
            return "approachable"

    def _build_structural_hints(
        self, keywords: list[Keyword], max_hints: int
    ) -> list[str]:
        """
        Suggest H2 headings from keyword clusters.

        Groups keywords by type and derives one heading suggestion per group.
        Falls back to top-keyword-based suggestions if types are too sparse.
        """
        if not keywords:
            return []

        # Group by type
        by_type: dict[str, list[Keyword]] = defaultdict(list)
        for kw in keywords:
            by_type[kw.type].append(kw)

        hints: list[str] = []

        # Generate hints from dominant types first
        dominant_types = sorted(
            by_type.items(), key=lambda x: len(x[1]), reverse=True
        )

        for kw_type, kws in dominant_types:
            if len(hints) >= max_hints:
                break
            top_kw = max(kws, key=lambda k: k.score)
            hint = self._type_to_heading(kw_type, top_kw.text)
            if hint and hint not in hints:
                hints.append(hint)

        # If we have spare slots, add top-keyword-based suggestions
        if len(hints) < max_hints and keywords:
            remaining = max_hints - len(hints)
            scored = sorted(keywords, key=lambda k: k.score, reverse=True)
            for kw in scored[:remaining * 2]:
                candidate = f"Understanding {kw.text.title()}"
                if candidate not in hints:
                    hints.append(candidate)
                if len(hints) >= max_hints:
                    break

        return hints[:max_hints]

    def _type_to_heading(self, kw_type: str, representative: str) -> str | None:
        """Map a keyword type + representative keyword to a heading suggestion."""
        type_templates = {
            "CONCEPT": f"Key Concepts: {representative.title()}",
            "TECHNOLOGY": f"How {representative.title()} Works",
            "METHOD": f"The {representative.title()} Approach",
            "PERSON": f"Perspectives from {representative.title()}",
            "ORG": f"Industry Landscape: {representative.title()}",
            "LOC": f"Context: {representative.title()}",
            "GPE": f"Regional Focus: {representative.title()}",
            "FIELD": f"Fundamentals of {representative.title()}",
            "TOOL": f"Using {representative.title()}",
            "PRODUCT": f"Spotlight: {representative.title()}",
            "EVENT": f"Context: {representative.title()}",
        }
        return type_templates.get(kw_type)

    def _build_source_requirements(
        self, keywords: list[Keyword]
    ) -> list[str]:
        """Return keywords that warrant a citation in the written content."""
        citation_worthy = [
            kw for kw in keywords
            if (kw.type in _CITATION_TYPES or kw.type in _ENTITY_TYPES)
            and kw.score >= _CITATION_THRESHOLD
        ]
        citation_worthy.sort(key=lambda k: k.score, reverse=True)
        return [kw.text for kw in citation_worthy[:8]]

    def _build_length_guidance(
        self,
        keywords: list[Keyword],
        pipeline_metadata: dict,
        context: dict,
    ) -> dict[str, int]:
        """
        Estimate appropriate article length from keyword density.

        Logic: base + (keyword_count * per_keyword_increment), clamped to
        [_LENGTH_MIN, _LENGTH_MAX].  Context can override via "word_count".
        """
        if "word_count" in context:
            target = int(context["word_count"])
            return {
                "target": target,
                "min": max(_LENGTH_MIN, int(target * 0.8)),
                "max": min(_LENGTH_MAX, int(target * 1.3)),
            }

        # Keyword-density heuristic
        high_value = [kw for kw in keywords if kw.score >= _SEMANTIC_THRESHOLD]
        target = min(
            _LENGTH_MAX,
            max(_LENGTH_MIN, _LENGTH_BASE + len(high_value) * _LENGTH_PER_KEYWORD),
        )

        return {
            "target": target,
            "min": max(_LENGTH_MIN, int(target * 0.75)),
            "max": min(_LENGTH_MAX, int(target * 1.35)),
        }
