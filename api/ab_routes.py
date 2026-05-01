"""
A/B testing API routes for SIE-X.

Wires testing/ab_framework.py into FastAPI endpoints.
In-memory experiment store — production would use Redis or PostgreSQL.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

try:
    from sie_x.testing.ab_framework import (
        ABTestingFramework,
        AllocationStrategy,
        Experiment,
        ExperimentStatus,
        Variant,
    )
except ModuleNotFoundError:
    # When running from within the sie_x directory (e.g. during tests)
    from testing.ab_framework import (  # type: ignore[no-redef]
        ABTestingFramework,
        AllocationStrategy,
        Experiment,
        ExperimentStatus,
        Variant,
    )

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ab", tags=["ab-testing"])

# ---------------------------------------------------------------------------
# In-memory store
# Production replacement: Redis (experiment state) + PostgreSQL (metric rows).
# ---------------------------------------------------------------------------
_store: "ABTestingFramework" = ABTestingFramework(engine=None)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ExperimentCreateRequest(BaseModel):
    name: str
    description: str = ""
    variants: List[str]          # e.g. ["control", "treatment"]
    metric: str                  # primary metric name
    allocation_strategy: str = "deterministic"
    minimum_sample_size: int = 30


class RecordObservationRequest(BaseModel):
    variant: str
    metric: str
    value: float


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strategy_from_str(s: str) -> AllocationStrategy:
    mapping = {
        "random": AllocationStrategy.RANDOM,
        "deterministic": AllocationStrategy.DETERMINISTIC,
        "adaptive": AllocationStrategy.ADAPTIVE,
    }
    strat = mapping.get(s.lower())
    if strat is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown allocation_strategy '{s}'. Choose: random, deterministic, adaptive",
        )
    return strat


def _get_experiment(name: str) -> Experiment:
    for exp in _store.experiments.values():
        if exp.name == name:
            return exp
    raise HTTPException(status_code=404, detail=f"Experiment '{name}' not found")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/experiment", status_code=201)
def create_experiment(req: ExperimentCreateRequest) -> Dict[str, Any]:
    """Create and start a new A/B experiment."""
    # Build treatment list (everything except first variant which becomes control)
    if len(req.variants) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 variants required (first is control)"
        )

    control_name = req.variants[0]
    treatments = [(v, {"variant_name": v}) for v in req.variants[1:]]

    exp = _store.create_experiment(
        name=req.name,
        description=req.description,
        control_config={"variant_name": control_name},
        treatment_configs=treatments,
        metrics=[req.metric],
        allocation_strategy=_strategy_from_str(req.allocation_strategy),
        minimum_sample_size=req.minimum_sample_size,
    )
    # Rename auto-generated "control" variant to user's actual name
    exp.variants[0].name = control_name

    # Start immediately
    exp.status = ExperimentStatus.RUNNING
    exp.start_time = datetime.now()
    _store.active_experiments.append(exp.experiment_id)

    logger.info("Created and started experiment '%s' (%s)", req.name, exp.experiment_id)
    return {
        "experiment_id": exp.experiment_id,
        "name": exp.name,
        "status": exp.status.value,
        "variants": [v.name for v in exp.variants],
        "metric": req.metric,
        "allocation_strategy": req.allocation_strategy,
    }


@router.get("/assign/{experiment_name}/{user_id}")
def assign_variant(experiment_name: str, user_id: str) -> Dict[str, Any]:
    """
    Deterministic variant assignment for a user.
    Same user_id always returns the same variant for the same experiment.
    """
    exp = _get_experiment(experiment_name)
    variant = _store.get_variant(exp.experiment_id, user_id)
    if variant is None:
        raise HTTPException(
            status_code=409,
            detail=f"Experiment '{experiment_name}' is not running (status: {exp.status.value})"
        )
    return {
        "experiment": experiment_name,
        "user_id": user_id,
        "variant": variant.name,
        "allocation_strategy": exp.allocation_strategy.value,
    }


@router.post("/record/{experiment_name}", status_code=201)
async def record_observation(
    experiment_name: str, req: RecordObservationRequest
) -> Dict[str, Any]:
    """Record a metric observation for a variant."""
    exp = _get_experiment(experiment_name)
    if exp.status != ExperimentStatus.RUNNING:
        raise HTTPException(
            status_code=409,
            detail=f"Experiment is not running (status: {exp.status.value})"
        )

    # Find the variant by name
    variant = next((v for v in exp.variants if v.name == req.variant), None)
    if variant is None:
        raise HTTPException(status_code=404, detail=f"Variant '{req.variant}' not found")

    if req.metric not in variant.metrics:
        variant.metrics[req.metric] = []
    variant.metrics[req.metric].append(req.value)

    # Check auto-stop
    should_stop = await _store._should_end_experiment(exp)
    if should_stop:
        await _store.stop_experiment(exp.experiment_id)
        logger.info("Auto-stopped experiment '%s'", experiment_name)

    return {
        "recorded": True,
        "experiment": experiment_name,
        "variant": req.variant,
        "metric": req.metric,
        "value": req.value,
        "auto_stopped": should_stop,
    }


@router.get("/results/{experiment_name}")
def get_results(experiment_name: str) -> Dict[str, Any]:
    """
    Current results: Thompson sampling scores, t-test p-value,
    Cohen's d, confidence intervals, and auto-stop recommendation.
    """
    exp = _get_experiment(experiment_name)
    analysis = _store.analyze_experiment(exp)

    # Thompson sampling scores (per variant)
    thompson_scores: Dict[str, float] = {}
    for variant in exp.variants:
        successes = len([m for m in variant.metrics.get(exp.metrics[0], []) if m > 0])
        trials = len(variant.metrics.get(exp.metrics[0], []))
        failures = trials - successes
        import numpy as np
        score = float(np.random.beta(successes + 1, failures + 1)) if trials > 0 else 0.5
        thompson_scores[variant.name] = round(score, 4)

    # Auto-stop recommendation
    sample_counts = {
        v.name: sum(len(vals) for vals in v.metrics.values())
        for v in exp.variants
    }
    min_samples = min(sample_counts.values()) if sample_counts else 0
    auto_stop_recommendation = "insufficient_data"
    if analysis.get("conclusions"):
        c = analysis["conclusions"][0]
        if c.get("significant"):
            auto_stop_recommendation = (
                "stop_winner_found" if abs(c.get("improvement", 0)) > 0
                else "stop_no_winner"
            )
        elif min_samples >= exp.minimum_sample_size:
            auto_stop_recommendation = "continue_not_significant"

    return {
        "experiment": experiment_name,
        "status": exp.status.value,
        "sample_counts": sample_counts,
        "thompson_sampling_scores": thompson_scores,
        "statistical_analysis": analysis.get("conclusions", []),
        "auto_stop_recommendation": auto_stop_recommendation,
        "minimum_sample_size": exp.minimum_sample_size,
    }


@router.delete("/experiment/{experiment_name}")
async def archive_experiment(experiment_name: str) -> Dict[str, Any]:
    """Archive (stop and mark completed) an experiment."""
    exp = _get_experiment(experiment_name)
    if exp.status == ExperimentStatus.RUNNING:
        await _store.stop_experiment(exp.experiment_id)
    exp.status = ExperimentStatus.CANCELLED
    logger.info("Archived experiment '%s'", experiment_name)
    return {"archived": True, "experiment": experiment_name, "experiment_id": exp.experiment_id}
