"""
SIE-X Pipeline Engine — composable extraction workflow.

Chains extraction steps together in a linear sequence, passing a shared
PipelineContext from step to step. Each step may read and mutate the context.
Steps that fail do NOT crash the pipeline — errors are collected in
context.errors and execution continues.

Usage::

    import asyncio, sys
    sys.path.insert(0, "D:/")

    from sie_x.core.simple_engine import SimpleSemanticEngine
    from sie_x.core.pipeline import Pipeline, ExtractStep

    engine = SimpleSemanticEngine()
    result = Pipeline("demo").add_step(ExtractStep(engine)).run_sync("Your text here")
    for kw in result.keywords:
        print(kw.text, kw.score)
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from sie_x.core.models import Keyword

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# PipelineContext — data bus shared between steps
# ---------------------------------------------------------------------------

@dataclass
class PipelineContext:
    """
    Mutable data envelope passed from step to step.

    Each step reads whatever it needs from the context and writes its
    output back into it before returning.  Non-fatal issues are appended
    to ``errors``; timing is recorded in ``timings``.
    """

    text: str
    """Input text to extract from."""

    language: str = "en"
    """ISO 639-1 language code for the input text."""

    keywords: list[Keyword] = field(default_factory=list)
    """Accumulated / transformed keyword list. Grows through extraction steps."""

    metadata: dict[str, Any] = field(default_factory=dict)
    """Arbitrary step-to-step data (e.g. extraction stats, transformer domain)."""

    explanations: dict[str, Any] = field(default_factory=dict)
    """XAI output from ExplainStep, if it ran."""

    audit_id: str | None = None
    """Audit trail ID produced by AuditStep, if it ran."""

    errors: list[str] = field(default_factory=list)
    """Non-fatal issues collected during the run. Pipeline always continues."""

    timings: dict[str, float] = field(default_factory=dict)
    """Per-step wall-clock duration in seconds."""


# ---------------------------------------------------------------------------
# PipelineStep — abstract base
# ---------------------------------------------------------------------------

class PipelineStep(ABC):
    """
    Abstract base class for all pipeline steps.

    Sub-class this to create a custom step. Implement ``execute`` to do
    the work and ``validate`` to report whether the step can run.
    """

    def __init__(self, name: str | None = None) -> None:
        self._name: str = name or self.__class__.__name__

    @property
    def name(self) -> str:
        """Human-readable step identifier."""
        return self._name

    @abstractmethod
    async def execute(self, context: PipelineContext) -> PipelineContext:
        """
        Run the step against the current context and return the (mutated) context.

        Implementations MUST NOT raise — catch internal exceptions, append to
        ``context.errors``, and return the context unmodified on failure.
        """

    def validate(self) -> bool:
        """
        Return True if this step is ready to run (dependencies satisfied).

        The default implementation always returns True. Override to check for
        optional dependencies (model loaded, config present, etc.).
        """
        return True

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self._name!r}, valid={self.validate()})"


# ---------------------------------------------------------------------------
# PipelineResult — final output
# ---------------------------------------------------------------------------

@dataclass
class PipelineResult:
    """
    Immutable result object returned by ``Pipeline.run()`` / ``run_sync()``.
    """

    keywords: list[Keyword]
    """Final keyword list after all steps have executed."""

    metadata: dict[str, Any]
    """Accumulated metadata from all steps."""

    explanations: dict[str, Any]
    """XAI explanations, if ExplainStep ran."""

    audit_id: str | None
    """Audit trail ID, if AuditStep ran."""

    timings: dict[str, float]
    """Per-step wall-clock durations in seconds."""

    errors: list[str]
    """Non-fatal issues collected during the run."""

    pipeline_name: str
    """Name of the pipeline that produced this result."""

    steps_executed: list[str]
    """Ordered list of step names that were executed."""

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation of this result."""
        return {
            "pipeline_name": self.pipeline_name,
            "steps_executed": self.steps_executed,
            "keywords": [
                kw.model_dump() if hasattr(kw, "model_dump") else kw.__dict__
                for kw in self.keywords
            ],
            "metadata": self.metadata,
            "explanations": self.explanations,
            "audit_id": self.audit_id,
            "timings": self.timings,
            "errors": self.errors,
        }


# ---------------------------------------------------------------------------
# Pipeline — orchestrator
# ---------------------------------------------------------------------------

class Pipeline:
    """
    Composable extraction pipeline.

    Steps are executed in the order they were added via ``add_step()``.
    The context flows through every step regardless of previous failures;
    errors accumulate in ``context.errors`` without aborting the run.

    Example::

        result = (
            Pipeline("seo-pipeline")
            .add_step(ExtractStep(engine, top_k=20))
            .add_step(TransformStep(seo_transformer))
            .add_step(ExportStep())
            .run_sync("Your article text here…")
        )
    """

    def __init__(self, name: str = "pipeline") -> None:
        self._name = name
        self._steps: list[PipelineStep] = []

    # ------------------------------------------------------------------
    # Step management
    # ------------------------------------------------------------------

    def add_step(self, step: PipelineStep) -> "Pipeline":
        """
        Append a step to the end of the pipeline.

        Returns ``self`` to allow method chaining.
        """
        self._steps.append(step)
        return self

    def remove_step(self, name: str) -> "Pipeline":
        """
        Remove the first step whose ``name`` matches *name*.

        Returns ``self``; no-op if the name is not found.
        """
        self._steps = [s for s in self._steps if s.name != name]
        return self

    def validate_all(self) -> list[str]:
        """
        Validate every step and return a list of problem descriptions.

        A step whose ``validate()`` returns False is reported as
        ``"<name>: validation failed"``.  Returns an empty list when all
        steps are healthy.
        """
        issues: list[str] = []
        for step in self._steps:
            try:
                ok = step.validate()
            except Exception as exc:
                ok = False
                issues.append(f"{step.name}: validate() raised {exc!r}")
            if not ok:
                issues.append(f"{step.name}: validation failed")
        return issues

    def describe(self) -> str:
        """
        Return a human-readable description of this pipeline.

        Shows each step's name and validation status.
        """
        lines = [f"Pipeline: {self._name!r}  ({len(self._steps)} steps)"]
        for i, step in enumerate(self._steps, start=1):
            try:
                valid = step.validate()
                status = "OK" if valid else "INVALID"
            except Exception as exc:
                status = f"ERROR ({exc})"
            lines.append(f"  {i:2d}. {step.name:<32s}  [{status}]")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    async def run(
        self,
        text: str,
        language: str = "en",
        **kwargs: Any,
    ) -> PipelineResult:
        """
        Execute all steps asynchronously and return a ``PipelineResult``.

        Any per-step exceptions are caught, logged, and appended to
        ``context.errors``.  The pipeline always returns a result.

        Args:
            text: Input document text.
            language: ISO 639-1 language code (default ``"en"``).
            **kwargs: Extra key-value pairs merged into ``context.metadata``.
        """
        context = PipelineContext(text=text, language=language, metadata=dict(kwargs))
        steps_executed: list[str] = []

        for step in self._steps:
            # Skip steps that are not valid (optional deps missing, etc.)
            if not step.validate():
                context.errors.append(
                    f"{step.name} skipped: validate() returned False"
                )
                logger.debug("Skipping step %r (validate=False)", step.name)
                continue

            t_start = time.perf_counter()
            try:
                context = await step.execute(context)
                steps_executed.append(step.name)
            except Exception as exc:
                msg = f"{step.name} failed: {type(exc).__name__}: {exc}"
                context.errors.append(msg)
                logger.error(msg, exc_info=True)
            finally:
                context.timings[step.name] = time.perf_counter() - t_start

        return PipelineResult(
            keywords=context.keywords,
            metadata=context.metadata,
            explanations=context.explanations,
            audit_id=context.audit_id,
            timings=context.timings,
            errors=context.errors,
            pipeline_name=self._name,
            steps_executed=steps_executed,
        )

    def run_sync(
        self,
        text: str,
        language: str = "en",
        **kwargs: Any,
    ) -> PipelineResult:
        """
        Synchronous wrapper around ``run()``.

        Uses ``asyncio.run()`` internally, so it cannot be called from
        within an already-running event loop.  Use ``await run()`` in
        async contexts.
        """
        return asyncio.run(self.run(text, language=language, **kwargs))

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        return f"Pipeline(name={self._name!r}, steps={len(self._steps)})"

    def __len__(self) -> int:
        return len(self._steps)


# ---------------------------------------------------------------------------
# Built-in step: ExtractStep
# ---------------------------------------------------------------------------

class ExtractStep(PipelineStep):
    """
    Runs keyword extraction via ``SemanticIntelligenceEngine`` or
    ``SimpleSemanticEngine`` (any engine that exposes ``.extract()`` or
    ``extract_async()``).

    Stores raw keywords in ``context.keywords`` and extraction metadata
    in ``context.metadata["extraction"]``.
    """

    def __init__(
        self,
        engine: Any,
        top_k: int = 10,
        min_confidence: float = 0.3,
        name: str = "ExtractStep",
    ) -> None:
        super().__init__(name=name)
        self._engine = engine
        self._top_k = top_k
        self._min_confidence = min_confidence

    def validate(self) -> bool:
        return self._engine is not None

    async def execute(self, context: PipelineContext) -> PipelineContext:
        """Call the engine and populate context.keywords."""
        engine = self._engine

        try:
            if asyncio.iscoroutinefunction(getattr(engine, "extract_async", None)):
                keywords = await engine.extract_async(
                    context.text,
                    top_k=self._top_k,
                )
            else:
                # Synchronous engines — run in executor to avoid blocking
                loop = asyncio.get_event_loop()
                keywords = await loop.run_in_executor(
                    None,
                    lambda: engine.extract(context.text, top_k=self._top_k),
                )

            # Filter by confidence where the attribute exists
            if keywords and hasattr(keywords[0], "confidence"):
                keywords = [
                    kw for kw in keywords if kw.confidence >= self._min_confidence
                ]

            context.keywords = list(keywords)
            context.metadata["extraction"] = {
                "top_k": self._top_k,
                "min_confidence": self._min_confidence,
                "keywords_returned": len(context.keywords),
            }
        except Exception as exc:
            context.errors.append(f"ExtractStep error: {exc}")
            logger.error("ExtractStep failed: %s", exc, exc_info=True)

        return context


# ---------------------------------------------------------------------------
# Built-in step: TransformStep
# ---------------------------------------------------------------------------

class TransformStep(PipelineStep):
    """
    Applies a ``BaseTransformer`` subclass to the keyword list in-context.

    Calls ``transformer.transform_extraction(context.keywords)`` and stores
    the result back in ``context.keywords``.  Records the transformer domain
    in ``context.metadata["transform_domain"]``.
    """

    def __init__(self, transformer: Any, name: str = "TransformStep") -> None:
        super().__init__(name=name)
        self._transformer = transformer

    def validate(self) -> bool:
        return (
            self._transformer is not None
            and callable(getattr(self._transformer, "transform_extraction", None))
        )

    async def execute(self, context: PipelineContext) -> PipelineContext:
        """Apply the transformer to context.keywords."""
        try:
            transformed = self._transformer.transform_extraction(context.keywords)
            context.keywords = list(transformed)
            context.metadata["transform_domain"] = getattr(
                self._transformer, "get_domain", lambda: "unknown"
            )()
        except Exception as exc:
            context.errors.append(f"TransformStep error: {exc}")
            logger.error("TransformStep failed: %s", exc, exc_info=True)

        return context


# ---------------------------------------------------------------------------
# Built-in step: ExplainStep
# ---------------------------------------------------------------------------

class ExplainStep(PipelineStep):
    """
    Wraps ``ExplainableExtractor`` to annotate the top keyword(s) with
    XAI explanations.

    This step is optional — if ``shap`` or ``lime`` are not installed, it
    appends a note to ``context.errors`` and continues without crashing.
    The ``ExplainableExtractor`` instance must be provided at construction
    time (lazy construction to keep this step self-contained is not
    supported due to the heavy initialisation cost).

    Results are stored in ``context.explanations``.
    """

    def __init__(
        self,
        explainer: Any | None = None,
        top_n: int = 3,
        name: str = "ExplainStep",
    ) -> None:
        super().__init__(name=name)
        self._explainer = explainer
        self._top_n = top_n
        self._available: bool | None = None  # lazy check

    def validate(self) -> bool:
        """Return True only if the explainer is present and deps are available."""
        if self._explainer is None:
            return False
        if self._available is None:
            try:
                import shap  # noqa: F401
                import lime   # noqa: F401
                self._available = True
            except ImportError:
                self._available = False
        return self._available

    async def execute(self, context: PipelineContext) -> PipelineContext:
        """Generate XAI explanations for the top-N keywords."""
        if not context.keywords:
            context.errors.append("ExplainStep skipped: no keywords to explain")
            return context

        results: dict[str, Any] = {}
        for kw in context.keywords[: self._top_n]:
            try:
                explanation = await self._explainer.explain_extraction(
                    context.text, kw.text
                )
                # Store a serialisable summary
                results[kw.text] = {
                    "score": kw.score,
                    "confidence": getattr(explanation, "confidence", None),
                    "decision_path": getattr(explanation, "decision_path", []),
                }
            except Exception as exc:
                results[kw.text] = {"error": str(exc)}

        context.explanations = results
        context.metadata["explained_keywords"] = list(results.keys())
        return context


# ---------------------------------------------------------------------------
# Built-in step: AuditStep
# ---------------------------------------------------------------------------

class AuditStep(PipelineStep):
    """
    Logs the pipeline run to the SIE-X audit trail via ``AuditManager``.

    This step is optional — it skips gracefully if no ``AuditManager``
    is provided or if ``sqlalchemy`` / ``aiosqlite`` are not installed.
    On success it sets ``context.audit_id`` to the generated UUID.
    """

    def __init__(
        self,
        audit_manager: Any | None = None,
        user_id: str | None = None,
        name: str = "AuditStep",
    ) -> None:
        super().__init__(name=name)
        self._audit_manager = audit_manager
        self._user_id = user_id

    def validate(self) -> bool:
        if self._audit_manager is None:
            return False
        try:
            import sqlalchemy  # noqa: F401
            return True
        except ImportError:
            return False

    async def execute(self, context: PipelineContext) -> PipelineContext:
        """Emit an audit event and record the ID in context."""
        try:
            from sie_x.audit.lineage import AuditEventType

            session_id = str(uuid.uuid4())
            await self._audit_manager.log_event(
                event_type=AuditEventType.EXTRACTION_COMPLETED,
                user_id=self._user_id,
                session_id=session_id,
                resource_type="pipeline",
                action="run",
                status="success",
                metadata={
                    "pipeline": context.metadata,
                    "keywords_count": len(context.keywords),
                    "errors": context.errors,
                },
            )
            context.audit_id = session_id
            context.metadata["audit_session_id"] = session_id
        except Exception as exc:
            context.errors.append(f"AuditStep error: {exc}")
            logger.error("AuditStep failed: %s", exc, exc_info=True)

        return context


# ---------------------------------------------------------------------------
# Built-in step: TelemetryStep
# ---------------------------------------------------------------------------

class TelemetryStep(PipelineStep):
    """
    Records pipeline execution metrics via Prometheus counters / histograms.

    This step is optional — if ``prometheus_client`` is not installed the
    step appends a note to ``context.errors`` and continues.
    """

    def __init__(
        self,
        name: str = "TelemetryStep",
    ) -> None:
        super().__init__(name=name)
        self._prometheus_available: bool | None = None

    def validate(self) -> bool:
        if self._prometheus_available is None:
            try:
                import prometheus_client  # noqa: F401
                self._prometheus_available = True
            except ImportError:
                self._prometheus_available = False
        return self._prometheus_available

    async def execute(self, context: PipelineContext) -> PipelineContext:
        """Increment extraction counters and observe duration."""
        try:
            from sie_x.monitoring.metrics import (
                EXTRACTION_TOTAL,
                KEYWORDS_EXTRACTED,
            )
            total_duration = sum(context.timings.values())
            mode = context.metadata.get("engine_mode", "pipeline")
            EXTRACTION_TOTAL.labels(mode=mode, status="success").inc()
            KEYWORDS_EXTRACTED.inc(len(context.keywords))
            context.metadata["telemetry"] = {
                "total_pipeline_duration_s": total_duration,
                "keywords_emitted": len(context.keywords),
            }
        except Exception as exc:
            context.errors.append(f"TelemetryStep skipped: {exc}")

        return context


# ---------------------------------------------------------------------------
# Built-in step: ExportStep
# ---------------------------------------------------------------------------

class ExportStep(PipelineStep):
    """
    Serialises the current keyword list to a JSON-ready dict stored in
    ``context.metadata["export"]``.

    This step has no external dependencies and always passes validation.
    It is useful as a final step to materialise the result for downstream
    consumers that do not want to call ``result.to_dict()`` themselves.
    """

    def __init__(
        self,
        include_metadata: bool = True,
        include_explanations: bool = True,
        name: str = "ExportStep",
    ) -> None:
        super().__init__(name=name)
        self._include_metadata = include_metadata
        self._include_explanations = include_explanations

    def validate(self) -> bool:
        return True

    async def execute(self, context: PipelineContext) -> PipelineContext:
        """Serialise keywords and optional extras into context.metadata['export']."""
        export: dict[str, Any] = {
            "keywords": [
                kw.model_dump() if hasattr(kw, "model_dump") else kw.__dict__
                for kw in context.keywords
            ],
        }
        if self._include_metadata:
            export["metadata"] = dict(context.metadata)
        if self._include_explanations and context.explanations:
            export["explanations"] = dict(context.explanations)
        if context.audit_id:
            export["audit_id"] = context.audit_id

        context.metadata["export"] = export
        return context
