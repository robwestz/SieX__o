"""
TransformerLoader — registry and factory for BaseTransformer subclasses.

This module is PREPARATORY: the 5 original concrete transformers (legal,
medical, financial, creative, seo) were archived on 2026-04-15. The loader
is ready to accept future transformers authored via the transformer-authoring
skill-package.

Key design decisions
--------------------
- Registration is explicit: call TransformerLoader.register() before load().
- No concrete transformers are hard-coded here.
- Empty-registry and unknown-domain cases return IdentityTransformer (safe
  pass-through) rather than raising, so callers never crash on a missing domain.
- create_hybrid_system() accepts an empty list and handles it gracefully.
- All informative errors are raised as ValueError with clear messages so
  callers can distinguish configuration mistakes from runtime failures.

Usage example
-------------
    from sie_x.transformers.loader import TransformerLoader
    from my_package.seo_transformer import SEOTransformer

    loader = TransformerLoader(engine)
    TransformerLoader.register("seo", SEOTransformer)

    seo = loader.load("seo")
    hybrid = loader.create_hybrid_system(["seo"])
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import TYPE_CHECKING

from sie_x.core.models import Keyword
from sie_x.transformers.base import BaseTransformer

if TYPE_CHECKING:
    from sie_x.core.engine import SemanticIntelligenceEngine

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Identity transformer — safe empty-behaviour sentinel
# ---------------------------------------------------------------------------


class IdentityTransformer(BaseTransformer):
    """
    Pass-through transformer used when no real transformer is registered.

    Returns the keyword list unchanged. Never raises.
    """

    def get_domain(self) -> str:
        return "identity"

    def transform_extraction(self, keywords: list[Keyword]) -> list[Keyword]:
        return keywords


# ---------------------------------------------------------------------------
# HybridTransformer — composed result of multiple transformers
# ---------------------------------------------------------------------------


class HybridTransformer(BaseTransformer):
    """
    Chains multiple transformers in order, passing keywords through each.

    If the list of member transformers is empty, behaves like IdentityTransformer.
    """

    def __init__(self, transformers: list[BaseTransformer]) -> None:
        super().__init__()
        self._transformers = transformers

    def get_domain(self) -> str:
        if not self._transformers:
            return "hybrid:empty"
        domains = "+".join(t.get_domain() for t in self._transformers)
        return f"hybrid:{domains}"

    def transform_extraction(self, keywords: list[Keyword]) -> list[Keyword]:
        """Apply each member transformer in registration order."""
        result = keywords
        for transformer in self._transformers:
            try:
                result = transformer.transform_extraction(result)
            except Exception as exc:
                logger.error(
                    "Transformer %r raised during transform_extraction; "
                    "skipping and continuing with unmodified keywords. Error: %s",
                    transformer.get_domain(),
                    exc,
                )
        return result

    def get_explanation_hooks(self) -> dict[str, object]:
        """Merge hooks from all member transformers. Later entries win on collision."""
        merged: dict[str, object] = {}
        for t in self._transformers:
            merged.update(t.get_explanation_hooks())
        return merged

    @property
    def members(self) -> list[BaseTransformer]:
        return list(self._transformers)


# ---------------------------------------------------------------------------
# TransformerLoader
# ---------------------------------------------------------------------------


class TransformerLoader:
    """
    Registry and factory for BaseTransformer subclasses.

    Class-level registry (TransformerLoader._registry) is shared across all
    instances so that transformers registered at import time are available to
    any loader. Instance-level active list tracks which transformers have been
    loaded into a specific engine session.

    Class methods
    -------------
    register(domain, cls)       — register a transformer class
    unregister(domain)          — remove a registration
    list_registered()           — return registered domain names

    Instance methods
    ----------------
    load(domain)                — instantiate, inject into engine, track
    create_hybrid_system(...)   — compose multiple transformers
    active_domains()            — domains loaded in this session
    """

    _registry: dict[str, type[BaseTransformer]] = {}

    # ------------------------------------------------------------------
    # Class-level registry management
    # ------------------------------------------------------------------

    @classmethod
    def register(cls, domain: str, transformer_cls: type[BaseTransformer]) -> None:
        """
        Register a transformer class under a domain name.

        Args:
            domain: Domain identifier string (e.g. "legal", "seo").
            transformer_cls: A concrete subclass of BaseTransformer.

        Raises:
            TypeError: If transformer_cls is not a BaseTransformer subclass.
        """
        if not (isinstance(transformer_cls, type) and issubclass(transformer_cls, BaseTransformer)):
            raise TypeError(
                f"transformer_cls must be a subclass of BaseTransformer, "
                f"got {transformer_cls!r}"
            )
        if domain in cls._registry:
            logger.warning(
                "Domain %r already registered; overwriting with %r.",
                domain,
                transformer_cls.__name__,
            )
        cls._registry[domain] = transformer_cls
        logger.info("Registered transformer: domain=%r class=%r", domain, transformer_cls.__name__)

    @classmethod
    def unregister(cls, domain: str) -> None:
        """Remove a domain from the registry. No-op if domain is not registered."""
        cls._registry.pop(domain, None)

    @classmethod
    def list_registered(cls) -> list[str]:
        """Return sorted list of registered domain names."""
        return sorted(cls._registry.keys())

    # ------------------------------------------------------------------
    # Instance lifecycle
    # ------------------------------------------------------------------

    def __init__(self, engine: SemanticIntelligenceEngine) -> None:
        """
        Args:
            engine: The SemanticIntelligenceEngine instance that loaded
                    transformers will be injected into.
        """
        self.engine = engine
        self._active: list[dict] = []

    # ------------------------------------------------------------------
    # Instance methods
    # ------------------------------------------------------------------

    def load(self, domain: str) -> BaseTransformer:
        """
        Instantiate and inject the transformer registered for *domain*.

        If no transformer is registered for *domain*, logs a warning and
        returns an IdentityTransformer rather than raising, so callers remain
        operational while the transformer-authoring skill-package is pending.

        Args:
            domain: Domain name to load (e.g. "seo", "legal").

        Returns:
            An injected BaseTransformer instance.

        Raises:
            AttributeError: If the registered class is missing required methods
                            (get_domain, transform_extraction) — signals a
                            badly authored transformer, not a missing domain.
        """
        transformer_cls = self._registry.get(domain)

        if transformer_cls is None:
            logger.warning(
                "No transformer registered for domain %r. "
                "Returning IdentityTransformer. "
                "Register a transformer via TransformerLoader.register(%r, YourClass).",
                domain,
                domain,
            )
            transformer: BaseTransformer = IdentityTransformer()
        else:
            # Validate that required abstract methods are present on the class
            for required in ("get_domain", "transform_extraction"):
                if not callable(getattr(transformer_cls, required, None)):
                    raise AttributeError(
                        f"Transformer class {transformer_cls.__name__!r} registered for "
                        f"domain {domain!r} is missing required method {required!r}. "
                        f"Ensure it subclasses BaseTransformer correctly."
                    )
            transformer = transformer_cls()

        transformer.inject(self.engine)

        self._active.append(
            {
                "domain": domain,
                "instance": transformer,
                "loaded_at": datetime.now(),
            }
        )

        logger.info("Loaded transformer: domain=%r class=%r", domain, type(transformer).__name__)
        return transformer

    def create_hybrid_system(self, domains: list[str]) -> HybridTransformer:
        """
        Load and compose multiple transformers into a single HybridTransformer.

        Safe on empty input — returns an empty HybridTransformer (identity
        behaviour) rather than crashing. Individual missing domains fall back
        to IdentityTransformer (see load()).

        Args:
            domains: List of domain names to compose.

        Returns:
            HybridTransformer wrapping all successfully loaded transformers.
        """
        if not domains:
            logger.warning(
                "create_hybrid_system called with empty domain list. "
                "Returning empty HybridTransformer (identity behaviour)."
            )
            return HybridTransformer([])

        loaded: list[BaseTransformer] = []
        for domain in domains:
            transformer = self.load(domain)
            loaded.append(transformer)

        hybrid = HybridTransformer(loaded)
        hybrid.inject(self.engine)

        logger.info(
            "Hybrid system created: %s",
            hybrid.get_domain(),
        )
        return hybrid

    def active_domains(self) -> list[str]:
        """Return domain names of all transformers loaded in this session."""
        return [entry["domain"] for entry in self._active]
