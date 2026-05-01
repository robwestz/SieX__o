"""
cross_lingual — Cross-Lingual Attribution Engine for SIE-X.

Pairs SHAP/LIME explanations (from explainability/xai.py) with
multi-language keyword extraction (multilingual/engine.py) to expose
WHICH tokens drive extraction decisions differently across languages.
"""

from .attribution import CrossLingualAttributor, CrossLingualResult, LanguageAttribution

__all__ = ["CrossLingualAttributor", "CrossLingualResult", "LanguageAttribution"]
