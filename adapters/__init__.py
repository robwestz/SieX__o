"""
SIE-X Adapter Pattern — "FÖR VEM" (For Whom)

Adapters answer the question "who consumes this extraction?" by converting a
PipelineResult into a domain-specific deliverable.

Architecture distinction
------------------------
- **Transformers** (`transformers/`) reshape *keywords* — they operate on the
  extraction signal itself, reordering, re-scoring, or enriching Keyword objects
  before the pipeline finishes.

- **Adapters** (`adapters/`) reshape *output* — they receive the completed
  PipelineResult and translate it into whatever a specific consumer domain needs:
  structured constraints JSON for an LLM writer, a medical briefing object for a
  clinical decision-support system, a legal citation checklist for a compliance
  tool, etc.

The separation keeps the extraction pipeline domain-agnostic while making new
consumer verticals cheap: each new vertical is ~200 LOC that subclasses
BaseAdapter and pairs with a prompt template.

Layering
--------
  Extraction → PipelineResult
                    ↓
               BaseAdapter.adapt()
                    ↓
               AdapterOutput
                    ↓
         to_prompt_context() / constraints JSON / API response

Registry
--------
Use AdapterRegistry to register and look up adapters by domain string:

    from sie_x.adapters.base import AdapterRegistry
    from sie_x.adapters.content_writer import ContentWriterAdapter

    AdapterRegistry.register("content-writing", ContentWriterAdapter)
    adapter = AdapterRegistry.get("content-writing")()

Public surface
--------------
    from sie_x.adapters.base import BaseAdapter, AdapterOutput, AdapterRegistry
    from sie_x.adapters.content_writer import ContentWriterAdapter
"""

from sie_x.adapters.base import BaseAdapter, AdapterOutput, AdapterRegistry
from sie_x.adapters.content_writer import ContentWriterAdapter
from sie_x.adapters.writer import WriterAdapter

# Register built-in adapters at import time
AdapterRegistry.register("content-writing", ContentWriterAdapter)
# WriterAdapter registers its three genre domains at its own import time

__all__ = [
    "BaseAdapter",
    "AdapterOutput",
    "AdapterRegistry",
    "ContentWriterAdapter",
    "WriterAdapter",
]
