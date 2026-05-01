# -*- coding: utf-8 -*-
"""
SIE-X Configuration Management
================================
Typed, environment-driven configuration for the Semantic Intelligence Engine.

Resolves issue #9: no configuration management — hardcoded defaults everywhere.

Usage
-----
    from sie_x.core.config import get_config

    cfg = get_config()
    print(cfg.engine_mode)   # "BALANCED"
    print(cfg.api_port)      # 8000

Environment variables
---------------------
All settings can be overridden via environment variables with the ``SIEX_``
prefix, for example::

    SIEX_ENGINE_MODE=FAST
    SIEX_API_PORT=9000
    SIEX_REDIS_URL=redis://myhost:6379/1

A ``.env`` file in the working directory is loaded automatically when the
``pydantic-settings`` package is available (it always is in this environment).

Singleton
---------
``get_config()`` returns a cached instance.  Call ``reset_config()`` to clear
the cache — useful in tests that need to vary settings.

Pydantic version notes
----------------------
Uses ``pydantic-settings`` BaseSettings (v2 API).  Falls back gracefully to a
plain ``BaseModel`` + ``os.environ`` implementation if ``pydantic-settings`` is
absent (e.g. minimal CI containers).
"""

from __future__ import annotations

import logging
import os
import secrets
from typing import List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Try pydantic-settings (preferred) — fall back to plain BaseModel + os.environ
# ---------------------------------------------------------------------------

try:
    from pydantic_settings import BaseSettings
    from pydantic import field_validator

    _USE_PYDANTIC_SETTINGS = True
    logger.debug("SIE-X config: using pydantic-settings BaseSettings")

except ImportError:  # pragma: no cover
    from pydantic import BaseModel as BaseSettings  # type: ignore[assignment]
    from pydantic import field_validator  # type: ignore[no-redef]

    _USE_PYDANTIC_SETTINGS = False
    logger.warning(
        "pydantic-settings not installed — env-var overrides will use os.environ fallback"
    )


# ---------------------------------------------------------------------------
# Config model
# ---------------------------------------------------------------------------

class SIEXConfig(BaseSettings):
    """
    Full typed configuration for SIE-X.

    All fields can be set via ``SIEX_<FIELD_NAME>`` environment variables
    (case-insensitive) or via a ``.env`` file in the working directory.

    Section: Engine
    ---------------
    engine_mode : str
        Extraction quality tier.  One of FAST, BALANCED, ADVANCED, ULTRA.
        FAST = CPU only, latency-optimised.
        BALANCED = default production (FAISS + clustering).
        ADVANCED = full GPU, SVO triplets, graph optimization.
        ULTRA = multi-GPU, enterprise scale.
    default_top_k : int
        Maximum number of keywords returned per extraction call.
    min_confidence : float
        Minimum keyword confidence score (0–1) before a candidate is kept.
    max_keywords : int
        Hard cap on candidate keywords evaluated before ranking.

    Section: API
    ------------
    api_host : str
        Host/address the Uvicorn server listens on.
    api_port : int
        TCP port the API server listens on.
    api_cors_origins : list[str]
        Allowed CORS origins.  Use ["*"] for development only.

    Section: Cache
    --------------
    cache_backend : str
        Active cache strategy: ``memory`` (in-process LRU),
        ``redis``, or ``memcached``.
    redis_url : str
        Redis connection URL used by RedisCache / FallbackCache.
    cache_max_size : int
        Maximum number of entries in the in-memory LRU cache.
    cache_ttl : int
        Default TTL in seconds for distributed cache entries (1 hour = 3600).

    Section: Audit
    --------------
    audit_enabled : bool
        Master switch for the compliance audit trail.  When False, all
        ``/audit/*`` endpoints return 503 and no DB writes occur.
    audit_db_url : str
        SQLAlchemy async database URL for the audit trail.
        Default: local SQLite via aiosqlite.
    audit_hash_algorithm : str
        Algorithm used to hash extraction inputs for deduplication.

    Section: Telemetry
    ------------------
    telemetry_enabled : bool
        Master switch for OpenTelemetry tracing.  Prometheus metrics are
        always active (separate from OTel).
    prometheus_port : int | None
        Port for a standalone Prometheus scrape endpoint.
        None = reuse api_port (metrics mounted at ``/metrics``).
    otel_endpoint : str | None
        OTLP gRPC endpoint for span export.  None = disabled.

    Section: A/B Testing
    --------------------
    ab_testing_enabled : bool
        Whether the A/B testing subsystem is active.
    ab_auto_stop_pvalue : float
        Welch's t-test p-value threshold triggering automatic experiment stop.
    ab_max_duration_days : int
        Maximum experiment lifetime in days before forced archival.

    Section: Multilingual
    ---------------------
    default_language : str
        ISO 639-1 code for the default extraction language.
    multilingual_model : str
        Sentence-Transformer model used for cross-lingual embeddings.

    Section: Explainability
    -----------------------
    xai_enabled : bool
        Whether LIME / SHAP explainability features are active.
    shap_background_samples : int
        Number of background samples for SHAP KernelExplainer.
    """

    # ------------------------------------------------------------------
    # Environment
    # ------------------------------------------------------------------
    # SIEX_ENVIRONMENT: "development" | "staging" | "production"
    # Controls security enforcement — non-development environments require
    # explicit secret_key and do not allow wildcard CORS.
    environment: str = "development"

    # JWT / session signing key.
    # Production: REQUIRE SIEX_SECRET_KEY to be set explicitly (non-empty).
    # Development: auto-generates a random key with a warning when left empty.
    secret_key: str = ""

    # ------------------------------------------------------------------
    # Engine
    # ------------------------------------------------------------------
    engine_mode: str = "BALANCED"
    default_top_k: int = 10
    min_confidence: float = 0.3
    max_keywords: int = 50

    # ------------------------------------------------------------------
    # API
    # ------------------------------------------------------------------
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    # Production: set SIEX_API_CORS_ORIGINS explicitly, e.g.:
    #   SIEX_API_CORS_ORIGINS=["https://app.example.com"]
    # Development: auto-populated with localhost origins when left empty.
    api_cors_origins: List[str] = []

    # ------------------------------------------------------------------
    # Cache
    # ------------------------------------------------------------------
    cache_backend: str = "memory"
    redis_url: str = "redis://localhost:6379/0"
    cache_max_size: int = 10000
    cache_ttl: int = 3600

    # ------------------------------------------------------------------
    # Audit
    # ------------------------------------------------------------------
    audit_enabled: bool = False
    audit_db_url: str = "sqlite+aiosqlite:///./siex_audit.db"
    audit_hash_algorithm: str = "sha256"

    # ------------------------------------------------------------------
    # Telemetry
    # ------------------------------------------------------------------
    telemetry_enabled: bool = False
    prometheus_port: Optional[int] = None
    otel_endpoint: Optional[str] = None

    # ------------------------------------------------------------------
    # A/B Testing
    # ------------------------------------------------------------------
    ab_testing_enabled: bool = False
    ab_auto_stop_pvalue: float = 0.001
    ab_max_duration_days: int = 30

    # ------------------------------------------------------------------
    # Multilingual
    # ------------------------------------------------------------------
    default_language: str = "en"
    multilingual_model: str = "LaBSE"

    # ------------------------------------------------------------------
    # Explainability
    # ------------------------------------------------------------------
    xai_enabled: bool = False
    shap_background_samples: int = 100

    # ------------------------------------------------------------------
    # Pydantic v2 settings config
    # ------------------------------------------------------------------
    if _USE_PYDANTIC_SETTINGS:
        model_config = {  # type: ignore[misc]
            "env_prefix": "SIEX_",
            "env_file": ".env",
            "env_file_encoding": "utf-8",
            "case_sensitive": False,
            # Allow extra fields from env without raising validation errors
            "extra": "ignore",
        }

    # ------------------------------------------------------------------
    # Validators
    # ------------------------------------------------------------------

    @field_validator("engine_mode")
    @classmethod
    def _validate_engine_mode(cls, v: str) -> str:
        allowed = {"FAST", "BALANCED", "ADVANCED", "ULTRA"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(
                f"engine_mode must be one of {sorted(allowed)}, got {v!r}"
            )
        return upper

    @field_validator("min_confidence")
    @classmethod
    def _validate_min_confidence(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"min_confidence must be between 0 and 1, got {v}")
        return v

    @field_validator("ab_auto_stop_pvalue")
    @classmethod
    def _validate_pvalue(cls, v: float) -> float:
        if not (0.0 < v < 1.0):
            raise ValueError(f"ab_auto_stop_pvalue must be in (0, 1), got {v}")
        return v

    @field_validator("environment")
    @classmethod
    def _validate_environment(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        lower = v.lower()
        if lower not in allowed:
            raise ValueError(
                f"environment must be one of {sorted(allowed)}, got {v!r}"
            )
        return lower

    @field_validator("audit_hash_algorithm")
    @classmethod
    def _validate_hash_algorithm(cls, v: str) -> str:
        import hashlib
        available = hashlib.algorithms_available
        if v not in available:
            raise ValueError(
                f"audit_hash_algorithm {v!r} is not available on this system. "
                f"Try: sha256, sha512, md5"
            )
        return v


# ---------------------------------------------------------------------------
# Manual env-var fallback (only used when pydantic-settings is absent)
# ---------------------------------------------------------------------------

def _load_from_env() -> SIEXConfig:  # pragma: no cover
    """
    Build a SIEXConfig by reading ``SIEX_*`` variables from ``os.environ``.
    Only called when ``pydantic-settings`` is not installed.
    """
    import json

    prefix = "SIEX_"

    def _get(key: str, default):  # type: ignore[return]
        raw = os.environ.get(prefix + key.upper())
        if raw is None:
            return default
        # Coerce to the type of the default value
        if isinstance(default, bool):
            return raw.strip().lower() in ("1", "true", "yes", "on")
        if isinstance(default, int):
            return int(raw)
        if isinstance(default, float):
            return float(raw)
        if isinstance(default, list):
            try:
                parsed = json.loads(raw)
                return parsed if isinstance(parsed, list) else [raw]
            except json.JSONDecodeError:
                return [s.strip() for s in raw.split(",")]
        return raw  # str

    return SIEXConfig(
        environment=_get("environment", "development"),
        secret_key=_get("secret_key", ""),
        engine_mode=_get("engine_mode", "BALANCED"),
        default_top_k=_get("default_top_k", 10),
        min_confidence=_get("min_confidence", 0.3),
        max_keywords=_get("max_keywords", 50),
        api_host=_get("api_host", "0.0.0.0"),
        api_port=_get("api_port", 8000),
        api_cors_origins=_get("api_cors_origins", []),
        cache_backend=_get("cache_backend", "memory"),
        redis_url=_get("redis_url", "redis://localhost:6379/0"),
        cache_max_size=_get("cache_max_size", 10000),
        cache_ttl=_get("cache_ttl", 3600),
        audit_enabled=_get("audit_enabled", False),
        audit_db_url=_get("audit_db_url", "sqlite+aiosqlite:///./siex_audit.db"),
        audit_hash_algorithm=_get("audit_hash_algorithm", "sha256"),
        telemetry_enabled=_get("telemetry_enabled", False),
        prometheus_port=_get("prometheus_port", None),
        otel_endpoint=_get("otel_endpoint", None),
        ab_testing_enabled=_get("ab_testing_enabled", False),
        ab_auto_stop_pvalue=_get("ab_auto_stop_pvalue", 0.001),
        ab_max_duration_days=_get("ab_max_duration_days", 30),
        default_language=_get("default_language", "en"),
        multilingual_model=_get("multilingual_model", "LaBSE"),
        xai_enabled=_get("xai_enabled", False),
        shap_background_samples=_get("shap_background_samples", 100),
    )


# ---------------------------------------------------------------------------
# Singleton getter
# ---------------------------------------------------------------------------

_config_instance: Optional[SIEXConfig] = None


def _apply_security_defaults(cfg: SIEXConfig) -> None:
    """
    Apply environment-aware security defaults after initial load.

    - secret_key: auto-generate in development (with warning); require explicit
      value in staging/production (raises ValueError if empty).
    - api_cors_origins: auto-populate localhost origins in development when
      empty; leave empty in staging/production to force explicit configuration.
    """
    is_dev = cfg.environment == "development"

    # --- secret_key ---
    if not cfg.secret_key:
        if is_dev:
            generated = secrets.token_hex(32)
            object.__setattr__(cfg, "secret_key", generated)
            logger.warning(
                "SIE-X security: SIEX_SECRET_KEY not set — "
                "auto-generated a random key for development. "
                "This key changes every restart. Set SIEX_SECRET_KEY "
                "explicitly for persistent sessions."
            )
        else:
            raise ValueError(
                f"SIEX_SECRET_KEY must be set explicitly in "
                f"'{cfg.environment}' environment. "
                "Set a strong random value via the SIEX_SECRET_KEY "
                "environment variable before starting the server."
            )

    # --- api_cors_origins ---
    if not cfg.api_cors_origins:
        if is_dev:
            object.__setattr__(
                cfg,
                "api_cors_origins",
                ["http://localhost:3000", "http://localhost:8000"],
            )
            logger.info(
                "SIE-X config: SIEX_API_CORS_ORIGINS not set — "
                "defaulting to localhost origins for development."
            )
        else:
            logger.warning(
                "SIE-X config: SIEX_API_CORS_ORIGINS is empty in "
                f"'{cfg.environment}' environment — all cross-origin "
                "requests will be blocked. Set SIEX_API_CORS_ORIGINS "
                "explicitly for your production domain(s)."
            )


def get_config() -> SIEXConfig:
    """
    Return the global ``SIEXConfig`` singleton.

    The first call loads configuration from environment variables and (if
    available) a ``.env`` file in the current working directory.  Subsequent
    calls return the cached instance.

    Returns
    -------
    SIEXConfig
        The active configuration object.

    Examples
    --------
    >>> from sie_x.core.config import get_config
    >>> cfg = get_config()
    >>> cfg.engine_mode
    'BALANCED'
    >>> cfg.api_port
    8000
    """
    global _config_instance
    if _config_instance is None:
        if _USE_PYDANTIC_SETTINGS:
            _config_instance = SIEXConfig()
        else:  # pragma: no cover
            _config_instance = _load_from_env()

        _apply_security_defaults(_config_instance)

        logger.debug(
            "SIE-X config loaded: mode=%s port=%s audit=%s env=%s",
            _config_instance.engine_mode,
            _config_instance.api_port,
            _config_instance.audit_enabled,
            _config_instance.environment,
        )
    return _config_instance


def reset_config() -> None:
    """
    Clear the cached config singleton.

    Useful in tests that need to vary ``SIEX_*`` environment variables
    between test cases::

        import os
        from sie_x.core.config import get_config, reset_config

        os.environ["SIEX_ENGINE_MODE"] = "FAST"
        reset_config()
        assert get_config().engine_mode == "FAST"
    """
    global _config_instance
    _config_instance = None
    logger.debug("SIE-X config reset")
