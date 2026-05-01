"""
test_config.py — tests for sie_x.core.config

Covers: get_config singleton, reset_config, env-var overrides,
        validator failures, field types.
"""

import sys
if "D:/" not in sys.path:
    sys.path.insert(0, "D:/")

import os
import pytest

from sie_x.core.config import get_config, reset_config, SIEXConfig


# ---------------------------------------------------------------------------
# Singleton behaviour
# ---------------------------------------------------------------------------

class TestSingleton:
    def test_get_config_returns_siexconfig_instance(self, clean_config):
        cfg = get_config()
        assert isinstance(cfg, SIEXConfig)

    def test_get_config_returns_same_object_on_repeat_calls(self, clean_config):
        cfg1 = get_config()
        cfg2 = get_config()
        assert cfg1 is cfg2

    def test_reset_config_clears_singleton(self, clean_config):
        cfg1 = get_config()
        reset_config()
        cfg2 = get_config()
        # After reset a brand-new instance is created
        assert cfg1 is not cfg2

    def test_reset_config_called_twice_does_not_raise(self, clean_config):
        reset_config()
        reset_config()  # idempotent


# ---------------------------------------------------------------------------
# Default values
# ---------------------------------------------------------------------------

class TestDefaults:
    def test_default_engine_mode_is_balanced(self, clean_config):
        cfg = get_config()
        assert cfg.engine_mode == "BALANCED"

    def test_default_api_port(self, clean_config):
        cfg = get_config()
        assert cfg.api_port == 8000

    def test_default_min_confidence(self, clean_config):
        cfg = get_config()
        assert cfg.min_confidence == pytest.approx(0.3)

    def test_default_audit_enabled_is_false(self, clean_config):
        cfg = get_config()
        assert cfg.audit_enabled is False

    def test_default_cache_backend(self, clean_config):
        cfg = get_config()
        assert cfg.cache_backend == "memory"

    def test_default_language_is_en(self, clean_config):
        cfg = get_config()
        assert cfg.default_language == "en"

    def test_default_top_k_is_ten(self, clean_config):
        cfg = get_config()
        assert cfg.default_top_k == 10

    def test_default_max_keywords(self, clean_config):
        cfg = get_config()
        assert cfg.max_keywords == 50


# ---------------------------------------------------------------------------
# Environment variable overrides
# ---------------------------------------------------------------------------

class TestEnvVarOverrides:
    def test_engine_mode_env_override(self, clean_config, monkeypatch):
        monkeypatch.setenv("SIEX_ENGINE_MODE", "FAST")
        reset_config()
        cfg = get_config()
        assert cfg.engine_mode == "FAST"

    def test_api_port_env_override(self, clean_config, monkeypatch):
        monkeypatch.setenv("SIEX_API_PORT", "9999")
        reset_config()
        cfg = get_config()
        assert cfg.api_port == 9999

    def test_min_confidence_env_override(self, clean_config, monkeypatch):
        monkeypatch.setenv("SIEX_MIN_CONFIDENCE", "0.7")
        reset_config()
        cfg = get_config()
        assert cfg.min_confidence == pytest.approx(0.7)

    def test_engine_mode_case_insensitive(self, clean_config, monkeypatch):
        monkeypatch.setenv("SIEX_ENGINE_MODE", "advanced")
        reset_config()
        cfg = get_config()
        assert cfg.engine_mode == "ADVANCED"

    def test_audit_enabled_env_override(self, clean_config, monkeypatch):
        monkeypatch.setenv("SIEX_AUDIT_ENABLED", "true")
        reset_config()
        cfg = get_config()
        assert cfg.audit_enabled is True

    def test_env_var_persists_across_multiple_get_config_calls(self, clean_config, monkeypatch):
        monkeypatch.setenv("SIEX_ENGINE_MODE", "ULTRA")
        reset_config()
        # Both calls should see the same override
        assert get_config().engine_mode == "ULTRA"
        assert get_config().engine_mode == "ULTRA"


# ---------------------------------------------------------------------------
# Validators — invalid values must raise
# ---------------------------------------------------------------------------

class TestValidators:
    def test_invalid_engine_mode_raises_valueerror(self):
        with pytest.raises((ValueError, Exception)):
            SIEXConfig(engine_mode="TURBO")

    def test_min_confidence_below_zero_raises(self):
        with pytest.raises((ValueError, Exception)):
            SIEXConfig(min_confidence=-0.1)

    def test_min_confidence_above_one_raises(self):
        with pytest.raises((ValueError, Exception)):
            SIEXConfig(min_confidence=1.5)

    def test_min_confidence_exactly_zero_is_valid(self):
        cfg = SIEXConfig(min_confidence=0.0)
        assert cfg.min_confidence == pytest.approx(0.0)

    def test_min_confidence_exactly_one_is_valid(self):
        cfg = SIEXConfig(min_confidence=1.0)
        assert cfg.min_confidence == pytest.approx(1.0)

    def test_all_valid_engine_modes(self):
        for mode in ("FAST", "BALANCED", "ADVANCED", "ULTRA"):
            cfg = SIEXConfig(engine_mode=mode)
            assert cfg.engine_mode == mode

    def test_ab_auto_stop_pvalue_zero_raises(self):
        """p-value must be strictly between 0 and 1."""
        with pytest.raises((ValueError, Exception)):
            SIEXConfig(ab_auto_stop_pvalue=0.0)

    def test_ab_auto_stop_pvalue_one_raises(self):
        with pytest.raises((ValueError, Exception)):
            SIEXConfig(ab_auto_stop_pvalue=1.0)


# ---------------------------------------------------------------------------
# Field types
# ---------------------------------------------------------------------------

class TestFieldTypes:
    def test_engine_mode_is_str(self, clean_config):
        assert isinstance(get_config().engine_mode, str)

    def test_api_port_is_int(self, clean_config):
        assert isinstance(get_config().api_port, int)

    def test_min_confidence_is_float(self, clean_config):
        assert isinstance(get_config().min_confidence, float)

    def test_api_cors_origins_is_list(self, clean_config):
        assert isinstance(get_config().api_cors_origins, list)

    def test_audit_enabled_is_bool(self, clean_config):
        assert isinstance(get_config().audit_enabled, bool)

    def test_telemetry_enabled_is_bool(self, clean_config):
        assert isinstance(get_config().telemetry_enabled, bool)

    def test_cache_max_size_is_int(self, clean_config):
        assert isinstance(get_config().cache_max_size, int)

    def test_cache_ttl_is_int(self, clean_config):
        assert isinstance(get_config().cache_ttl, int)
