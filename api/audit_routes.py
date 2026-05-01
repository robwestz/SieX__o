"""
Compliance Audit Trail routes for SIE-X.

Wires audit/lineage.py into the API layer:
- Middleware-style helper to log every extraction call (fire-and-forget)
- GET /audit/search          — look up by request hash
- GET /audit/lineage/{id}    — trace full lineage
- GET /audit/compliance/report — GDPR/CCPA/HIPAA summary

Toggle:
  Header  X-Audit-Enabled: true   (per-request)
  Env var SIEX_AUDIT_ENABLED=true (global default)

The audit calls never block the response — they are submitted as
BackgroundTasks and written to the DB by the background worker in AuditManager.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, status

from sie_x.audit.lineage import AuditEventType, get_audit_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/audit", tags=["audit"])

# Global default — can be overridden per-request via header X-Audit-Enabled
_AUDIT_ENABLED_DEFAULT: bool = os.environ.get("SIEX_AUDIT_ENABLED", "true").lower() == "true"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _audit_enabled(request: Request) -> bool:
    """Check whether audit logging is active for this request."""
    header_val = request.headers.get("X-Audit-Enabled")
    if header_val is not None:
        return header_val.lower() == "true"
    return _AUDIT_ENABLED_DEFAULT


async def _ensure_initialized() -> None:
    """Initialize the audit manager DB tables on first use."""
    manager = get_audit_manager()
    if not manager._running:
        await manager.initialize()


# ---------------------------------------------------------------------------
# Public helper — called from extraction endpoints (fire-and-forget)
# ---------------------------------------------------------------------------

async def log_extraction_audit(
    request: Request,
    input_text: str,
    keywords: List[Any],
    model_used: str = "simple_semantic_engine",
    duration_ms: float = 0.0,
    background_tasks: Optional[BackgroundTasks] = None,
) -> None:
    """
    Record a single extraction decision to the audit trail.

    Pass this as a BackgroundTask from an extraction endpoint so it never
    blocks the HTTP response.

    Args:
        request:          FastAPI Request (for IP, user-agent, headers)
        input_text:       Raw text submitted for extraction
        keywords:         List of Keyword objects returned
        model_used:       Engine/model identifier string
        duration_ms:      Processing time in milliseconds
        background_tasks: If supplied, schedules the write as a background task;
                          otherwise runs inline (e.g. from middleware).
    """
    if not _audit_enabled(request):
        return

    async def _write() -> None:
        try:
            await _ensure_initialized()
            manager = get_audit_manager()

            request_hash = _sha256(input_text)
            # Privacy-safe: store hash of input, not the raw text
            input_hash = request_hash

            keyword_summary = [
                {
                    "text": kw.text if hasattr(kw, "text") else str(kw),
                    "score": float(getattr(kw, "score", 0.0)),
                    "type": str(getattr(kw, "type", "UNKNOWN")),
                }
                for kw in (keywords or [])
            ]

            # Determine user info from request
            user_id = None
            if hasattr(request.state, "user"):
                user_id = getattr(request.state.user, "username", None)

            # Log the audit event
            await manager.log_event(
                event_type=AuditEventType.EXTRACTION_COMPLETED,
                user_id=user_id,
                session_id=request.headers.get("X-Session-ID"),
                resource_id=request_hash,
                resource_type="text_extraction",
                action="extract_keywords",
                status="success",
                duration_ms=duration_ms,
                metadata={
                    "request_hash": request_hash,
                    "input_hash": input_hash,
                    "text_length": len(input_text),
                    "keyword_count": len(keyword_summary),
                    "keywords": keyword_summary,
                    "model_used": model_used,
                    "timestamp": datetime.utcnow().isoformat(),
                },
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )

            # Track lineage node
            await manager.track_lineage(
                node_type="output",
                operation="keyword_extraction",
                input_data=input_hash,
                output_data=keyword_summary,
                metadata={
                    "model": model_used,
                    "keyword_count": len(keyword_summary),
                    "request_hash": request_hash,
                },
            )

            # GDPR compliance log — purpose: keyword extraction service
            await manager.log_compliance_event(
                regulation="GDPR",
                event_type="data_processing",
                data_subject=user_id or "anonymous",
                purpose="keyword_extraction",
                legal_basis="legitimate_interest",
                retention_period=90,
                metadata={"request_hash": request_hash, "model": model_used},
            )

        except Exception as exc:
            logger.warning(f"Audit log write failed (non-fatal): {exc}")

    if background_tasks is not None:
        background_tasks.add_task(_write)
    else:
        import asyncio
        asyncio.create_task(_write())


# ---------------------------------------------------------------------------
# Endpoint: search by hash
# ---------------------------------------------------------------------------

@router.get("/search", summary="Look up extraction by SHA-256 request hash")
async def audit_search(
    hash: str = Query(..., description="SHA-256 hash of the input text"),
    limit: int = Query(10, ge=1, le=100),
) -> Dict[str, Any]:
    """
    Return all audit log entries whose resource_id matches the given SHA-256 hash.

    The hash is computed as sha256(input_text). Use the X-Request-Hash header
    returned by extraction endpoints to retrieve it.
    """
    try:
        await _ensure_initialized()
        manager = get_audit_manager()
        logs = await manager.query_audit_logs(
            filters={"resource_id": hash},
            limit=limit,
        )
        return {
            "hash": hash,
            "count": len(logs),
            "entries": logs,
        }
    except Exception as exc:
        logger.error(f"audit_search error: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# Endpoint: lineage trace
# ---------------------------------------------------------------------------

@router.get(
    "/lineage/{extraction_id}",
    summary="Trace full lineage of an extraction node",
)
async def audit_lineage(
    extraction_id: str,
    direction: str = Query("both", regex="^(upstream|downstream|both)$"),
    max_depth: int = Query(10, ge=1, le=50),
) -> Dict[str, Any]:
    """
    Trace upstream and/or downstream lineage for a lineage node ID.

    The node_id is returned in the metadata of each audit log entry.
    """
    try:
        await _ensure_initialized()
        manager = get_audit_manager()
        trace = await manager.get_lineage_trace(
            node_id=extraction_id,
            direction=direction,
            max_depth=max_depth,
        )
        return trace
    except Exception as exc:
        logger.error(f"audit_lineage error: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# Endpoint: compliance report
# ---------------------------------------------------------------------------

@router.get(
    "/compliance/report",
    summary="Generate GDPR / CCPA / HIPAA compliance summary",
)
async def audit_compliance_report(
    standard: str = Query(
        ...,
        regex="^(gdpr|ccpa|hipaa|GDPR|CCPA|HIPAA)$",
        description="Compliance standard: gdpr, ccpa, or hipaa",
    ),
    days: int = Query(30, ge=1, le=365, description="Report window in days"),
) -> Dict[str, Any]:
    """
    Generate a compliance summary report for the given regulatory standard.

    Returns event counts grouped by type, purpose, and legal basis, plus
    the raw event list for the requested time window.
    """
    try:
        await _ensure_initialized()
        manager = get_audit_manager()

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)

        report = await manager.generate_compliance_report(
            regulation=standard.upper(),
            start_date=start_date,
            end_date=end_date,
        )
        return report
    except Exception as exc:
        logger.error(f"audit_compliance_report error: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# Endpoint: audit health / status
# ---------------------------------------------------------------------------

@router.get("/status", summary="Audit subsystem health check")
async def audit_status() -> Dict[str, Any]:
    """Return the current state of the audit manager (queue depth, running state)."""
    try:
        await _ensure_initialized()
        manager = get_audit_manager()
        return {
            "running": manager._running,
            "queue_depth": manager._audit_queue.qsize(),
            "audit_enabled_default": _AUDIT_ENABLED_DEFAULT,
            "graph_nodes": manager.lineage_graph.number_of_nodes(),
            "graph_edges": manager.lineage_graph.number_of_edges(),
        }
    except Exception as exc:
        return {"running": False, "error": str(exc)}
