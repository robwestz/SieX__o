"""
SIE-X Transformers - Domain-specific keyword extraction pipelines.

Concrete transformers archived 2026-04-15; use TransformerLoader.register() to add new ones.

Example:
    from sie_x.transformers import TransformerLoader

    TransformerLoader.register("my_domain", MyDomainTransformer)
"""

from .loader import TransformerLoader

__all__ = [
    "TransformerLoader",
]
