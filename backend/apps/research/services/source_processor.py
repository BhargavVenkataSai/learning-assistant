"""
Normalized internal representation of a research result.
All provider adapters output this common structure.
"""
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from datetime import date


@dataclass
class ResearchResult:
    """
    Provider-agnostic normalized result from any research adapter.
    Adapters convert their native response format into this structure.
    """
    source_type: str            # Must match ResearchSource.SourceType choices
    title: str
    content: str                # Summary / snippet / transcript excerpt
    url: str = ""
    author: str = ""
    published_date: Optional[date] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    relevance_score: float = 0.0
