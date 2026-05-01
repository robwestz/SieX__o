"""
BaseAdapter and AdapterOutput — the adapter contract for SIE-X.

An adapter converts a PipelineResult into a domain-specific deliverable.
It is the "FÖR VEM" primitive: extraction is domain-agnostic, adapters are not.

Creating a new adapter
----------------------
1. Subclass BaseAdapter.
2. Implement get_domain(), get_prompt_template_path(), and adapt().
3. Register it:  AdapterRegistry.register("my-domain", MyAdapter)
4. Pair with a prompt template at the path returned by get_prompt_template_path().

The three methods that MUST be implemented are small:

    class MedicalBriefingAdapter(BaseAdapter):
        def get_domain(self) -> str:
            return "medical-briefing"

        def get_prompt_template_path(self) -> Path | None:
            return Path(__file__).parent.parent / "prompts" / "medical_briefing.md"

        def adapt(self, result: PipelineResult, context: dict = {}) -> AdapterOutput:
            ...  # ~150 LOC of domain logic

Validation and constraints
--------------------------
validate_result() provides a base check (keywords present) that subclasses can
extend.  get_smart_constraints() is a convenience wrapper that returns only the
constraints dict — useful when an external caller just wants the JSON blob.
"""

from __future__ import annotations

import logging
import textwrap
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sie_x.core.pipeline import PipelineResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# AdapterOutput — structured return value
# ---------------------------------------------------------------------------

@dataclass
class AdapterOutput:
    """
    Structured output produced by BaseAdapter.adapt().

    Fields
    ------
    domain : str
        The domain identifier that produced this output, e.g. "content-writing".
    constraints : dict
        Domain-specific rules and constraints as a JSON-serialisable dict.
        This is the primary deliverable — it drives the downstream LLM or tool.
    prompt_variables : dict
        Variables ready for injection into the paired prompt template.
        Keys match ``{{VARIABLE}}`` placeholders in the template.
    metadata : dict
        Adapter-specific context that is not part of the constraints but may be
        useful for logging, debugging, or downstream routing.
    warnings : list[str]
        Non-fatal issues discovered during adaptation (e.g. low keyword count,
        missing entity types).  Does not prevent the adapter from producing output.
    """

    domain: str
    constraints: dict = field(default_factory=dict)
    prompt_variables: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------
    # Serialisation helpers
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "domain": self.domain,
            "constraints": self.constraints,
            "prompt_variables": self.prompt_variables,
            "metadata": self.metadata,
            "warnings": self.warnings,
        }

    def to_prompt_context(self) -> str:
        """
        Render as a context block suitable for LLM prompt injection.

        The rendered block uses a simple key: value format wrapped in a
        fenced section so downstream prompts can extract it cleanly.

        Example output::

            --- ADAPTER CONTEXT: content-writing ---
            Domain: content-writing
            Warnings: none
            Constraints:
              semantic_keywords: [machine learning, ...]
              must_mention_entities: [OpenAI, ...]
            ---
        """
        lines: list[str] = [
            f"--- ADAPTER CONTEXT: {self.domain} ---",
            f"Domain: {self.domain}",
        ]

        if self.warnings:
            lines.append("Warnings:")
            for w in self.warnings:
                lines.append(f"  - {w}")
        else:
            lines.append("Warnings: none")

        lines.append("Constraints:")
        for key, value in self.constraints.items():
            if isinstance(value, list):
                preview = ", ".join(str(v) for v in value[:5])
                suffix = "..." if len(value) > 5 else ""
                lines.append(f"  {key}: [{preview}{suffix}]")
            elif isinstance(value, dict):
                lines.append(f"  {key}:")
                for k2, v2 in value.items():
                    lines.append(f"    {k2}: {v2}")
            else:
                lines.append(f"  {key}: {value}")

        lines.append("---")
        return "\n".join(lines)

    def __repr__(self) -> str:
        n_constraints = len(self.constraints)
        n_warnings = len(self.warnings)
        return (
            f"AdapterOutput(domain={self.domain!r}, "
            f"constraints={n_constraints}, warnings={n_warnings})"
        )


# ---------------------------------------------------------------------------
# BaseAdapter — abstract base
# ---------------------------------------------------------------------------

class BaseAdapter(ABC):
    """
    Abstract base class for all SIE-X adapters.

    An adapter converts a completed PipelineResult into a domain-specific
    deliverable (AdapterOutput).  Transformers reshape keywords; adapters
    reshape the final output for a specific consumer.

    Subclass contract
    -----------------
    MUST implement:
      - get_domain()               → domain identifier string
      - get_prompt_template_path() → Path to prompt template or None
      - adapt()                    → produce AdapterOutput from PipelineResult

    MAY override:
      - validate_result()          → extend base keyword-presence check
    """

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abstractmethod
    def get_domain(self) -> str:
        """
        Return the domain identifier for this adapter.

        Must be a short, lowercase, hyphen-separated string that uniquely
        identifies the consumer domain.  Used as the registry key.

        Examples: "content-writing", "medical-briefing", "legal-review",
                  "financial-analyst"
        """

    @abstractmethod
    def get_prompt_template_path(self) -> Path | None:
        """
        Return the path to this adapter's paired prompt template.

        The template is a markdown file with ``{{VARIABLE}}`` placeholders
        that AdapterOutput.to_prompt_context() can fill.  Return None if
        this adapter does not pair with a prompt template.
        """

    @abstractmethod
    def adapt(self, result: PipelineResult, context: dict = {}) -> AdapterOutput:
        """
        Transform a PipelineResult into a domain-specific AdapterOutput.

        This is the primary extension point.  Implementations should:
          1. Extract relevant signals from result.keywords / result.metadata.
          2. Build a domain-specific constraints dict.
          3. Populate prompt_variables for template injection.
          4. Append any non-fatal issues to warnings.
          5. Return a populated AdapterOutput.

        Args:
            result:  Completed PipelineResult from Pipeline.run() / run_sync().
            context: Optional caller-supplied overrides or hints (e.g. target
                     audience, platform, language override).

        Returns:
            AdapterOutput with domain, constraints, prompt_variables, metadata,
            and warnings populated.
        """

    # ------------------------------------------------------------------
    # Provided helpers (subclasses may call or override)
    # ------------------------------------------------------------------

    def validate_result(self, result: PipelineResult) -> list[str]:
        """
        Check whether the pipeline result contains what this adapter needs.

        Returns a list of issue strings.  An empty list means the result is
        usable.  Subclasses should call super().validate_result(result) and
        append their own domain-specific checks.

        Default checks:
          - At least one keyword present.
          - No pipeline errors that would indicate a partial result.
        """
        issues: list[str] = []

        if not result.keywords:
            issues.append("PipelineResult has no keywords — adapter output will be empty")

        if result.errors:
            for err in result.errors:
                issues.append(f"Pipeline reported error: {err}")

        return issues

    def get_smart_constraints(self, result: PipelineResult, **kwargs: Any) -> dict:
        """
        Convenience wrapper: run adapt() and return only the constraints dict.

        This mirrors the pattern in the original BACOWR adapter where the
        primary deliverable was the constraints JSON blob.

        Args:
            result: Completed PipelineResult.
            **kwargs: Passed through to adapt() as the context dict.

        Returns:
            The constraints dict from AdapterOutput.
        """
        output = self.adapt(result, context=kwargs)
        return output.constraints

    def load_prompt_template(self) -> str | None:
        """
        Load the prompt template from disk.

        Returns the template text, or None if no template path is configured
        or the file does not exist.
        """
        path = self.get_prompt_template_path()
        if path is None:
            return None
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            logger.warning(
                "Adapter %r: prompt template not found at %s", self.get_domain(), path
            )
            return None

    def render_prompt(self, output: AdapterOutput) -> str | None:
        """
        Render the prompt template by substituting AdapterOutput.prompt_variables.

        Substitutes ``{{VARIABLE}}`` placeholders with values from
        output.prompt_variables.  Returns None if no template is configured.

        Args:
            output: AdapterOutput produced by adapt().

        Returns:
            Rendered prompt string, or None if no template.
        """
        template = self.load_prompt_template()
        if template is None:
            return None

        rendered = template
        for key, value in output.prompt_variables.items():
            placeholder = f"{{{{{key}}}}}"
            rendered = rendered.replace(placeholder, str(value))

        return rendered

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(domain={self.get_domain()!r})"


# ---------------------------------------------------------------------------
# AdapterRegistry — simple dict-based lookup
# ---------------------------------------------------------------------------

class AdapterRegistry:
    """
    Registry mapping domain strings to BaseAdapter subclasses.

    Usage::

        AdapterRegistry.register("content-writing", ContentWriterAdapter)
        adapter_cls = AdapterRegistry.get("content-writing")
        if adapter_cls:
            adapter = adapter_cls()
            output = adapter.adapt(pipeline_result)

    Registration happens automatically when ``sie_x.adapters`` is imported,
    because ``adapters/__init__.py`` registers the built-in adapters.
    """

    _adapters: dict[str, type[BaseAdapter]] = {}

    @classmethod
    def register(cls, domain: str, adapter_class: type[BaseAdapter]) -> None:
        """
        Register an adapter class under a domain key.

        Args:
            domain: Domain identifier, e.g. "content-writing".
            adapter_class: The BaseAdapter subclass (not an instance).
        """
        if domain in cls._adapters:
            logger.debug(
                "AdapterRegistry: overwriting existing adapter for %r", domain
            )
        cls._adapters[domain] = adapter_class
        logger.debug("AdapterRegistry: registered %r → %s", domain, adapter_class.__name__)

    @classmethod
    def get(cls, domain: str) -> type[BaseAdapter] | None:
        """
        Look up an adapter class by domain key.

        Args:
            domain: Domain identifier.

        Returns:
            The registered adapter class, or None if not found.
        """
        return cls._adapters.get(domain)

    @classmethod
    def list_domains(cls) -> list[str]:
        """Return a sorted list of all registered domain keys."""
        return sorted(cls._adapters.keys())

    @classmethod
    def clear(cls) -> None:
        """Remove all registered adapters.  Useful in tests."""
        cls._adapters.clear()
