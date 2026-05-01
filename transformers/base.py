"""
Abstract base class for SIE-X transformers.

A transformer is a domain-specific plugin that post-processes extracted keywords.
It attaches to a SemanticIntelligenceEngine instance and reshapes keyword lists
according to domain rules (e.g., legal terminology weighting, SEO signal boosts).

Contract summary
----------------
Every transformer subclass MUST implement:
  - get_domain() -> str          domain identifier, e.g. "legal", "seo"
  - transform_extraction(...)    the core keyword reshaping logic

Every transformer subclass MAY override:
  - get_explanation_hooks()      XAI hook registration (default: empty dict)

The inject() method is provided by this base class and handles engine attachment.
Subclasses should not override inject() unless they have a specific reason; if
they do, they MUST call super().inject(engine) to keep the self.engine reference.

Usage example
-------------
    from sie_x.transformers.base import BaseTransformer
    from sie_x.core.models import Keyword
    from typing import List

    class LegalTransformer(BaseTransformer):

        def get_domain(self) -> str:
            return "legal"

        def transform_extraction(self, keywords: List[Keyword]) -> List[Keyword]:
            # Boost keywords that match known legal terms
            LEGAL_TERMS = {"contract", "liability", "jurisdiction"}
            for kw in keywords:
                if kw.text.lower() in LEGAL_TERMS:
                    kw.score = min(1.0, kw.score * 1.5)
            keywords.sort(key=lambda k: k.score, reverse=True)
            return keywords

        def get_explanation_hooks(self) -> dict:
            return {
                "boost_reason": lambda kw: "legal-term-boost"
                if kw.text.lower() in {"contract", "liability"}
                else None
            }

    # Attach to engine and use
    transformer = LegalTransformer().inject(engine)
    keywords = engine.extract("The contract outlines liability clauses.", top_k=10)
    transformed = transformer.transform_extraction(keywords)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Dict, List

from sie_x.core.models import Keyword

if TYPE_CHECKING:
    # Avoid circular import at runtime; used only for type hints.
    from sie_x.core.engine import SemanticIntelligenceEngine


class BaseTransformer(ABC):
    """
    Abstract base class defining the transformer contract for SIE-X.

    Subclass this to implement a domain-specific transformer.
    """

    def __init__(self) -> None:
        """Initialise the transformer. engine is attached later via inject()."""
        self.engine: "SemanticIntelligenceEngine | None" = None

    # ------------------------------------------------------------------
    # Concrete methods (provided by base; do not override without reason)
    # ------------------------------------------------------------------

    def inject(self, engine: "SemanticIntelligenceEngine") -> "BaseTransformer":
        """
        Attach this transformer to a SemanticIntelligenceEngine.

        Called by TransformerLoader before the transformer is used. Returns
        self so the call can be chained:

            transformer = MyTransformer().inject(engine)

        Args:
            engine: A SemanticIntelligenceEngine instance to attach to.

        Returns:
            self, enabling method chaining.
        """
        self.engine = engine
        return self

    # ------------------------------------------------------------------
    # Abstract methods (every subclass MUST implement)
    # ------------------------------------------------------------------

    @abstractmethod
    def get_domain(self) -> str:
        """
        Return the domain identifier for this transformer.

        Must be a short, lowercase, URL-safe string, e.g. "legal", "seo",
        "medical", "financial", "creative".

        Returns:
            str: Domain identifier.
        """

    @abstractmethod
    def transform_extraction(self, keywords: List[Keyword]) -> List[Keyword]:
        """
        Apply domain-specific transformations to a list of extracted keywords.

        This is the primary extension point. Implementations may reorder,
        re-score, filter, enrich, or replace keywords.

        The input list must not be mutated in-place in a way that breaks the
        caller — return a new list or sort/modify and return the same list.
        The engine's extraction pipeline is not re-run inside this method.

        Args:
            keywords: Keywords produced by SemanticIntelligenceEngine.extract()
                      or extract_async(). Items are core.models.Keyword instances.

        Returns:
            List[Keyword]: The transformed (and typically re-sorted) keyword list.
        """

    # ------------------------------------------------------------------
    # Optional methods (subclass MAY override)
    # ------------------------------------------------------------------

    def get_explanation_hooks(self) -> Dict[str, object]:
        """
        Return XAI explanation hooks for this transformer.

        Hooks are callables keyed by a string label. The XAI integration layer
        (Phase 3) will call each hook with individual Keyword objects to
        generate human-readable explanations for transformer decisions.

        Default implementation returns an empty dict (no hooks registered).

        Returns:
            Dict[str, callable]: Mapping of hook name to callable.
                Example: {"boost_reason": lambda kw: "legal-term" if ... else None}
        """
        return {}

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        engine_status = "attached" if self.engine is not None else "unattached"
        return f"{self.__class__.__name__}(domain={self.get_domain()!r}, engine={engine_status})"
