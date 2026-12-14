"""
Wikipedia research adapter.
Migrated and improved from the legacy researcher.py.
Returns List[ResearchResult] — no provider-specific formats leak out.
"""
import logging
from typing import List

logger = logging.getLogger(__name__)


def search_wikipedia(query: str, num_results: int = 3) -> List:
    """
    Search Wikipedia and return normalized ResearchResult objects.
    Import is deferred to avoid import errors if wikipedia package is missing.
    """
    from apps.research.services.source_processor import ResearchResult

    results: List[ResearchResult] = []
    try:
        import wikipedia as wiki_lib
        search_hits = wiki_lib.search(query, results=num_results)
        for title in search_hits:
            try:
                page = wiki_lib.page(title, auto_suggest=False)
                summary = wiki_lib.summary(title, sentences=5, auto_suggest=False)
                results.append(ResearchResult(
                    source_type="WIKIPEDIA",
                    title=page.title,
                    content=summary,
                    url=page.url,
                    author="",
                    metadata={"wikipedia_page_id": page.pageid},
                    relevance_score=0.8,
                ))
            except wiki_lib.exceptions.DisambiguationError as e:
                logger.warning("Wikipedia disambiguation for '%s': %s", title, e)
            except wiki_lib.exceptions.PageError as e:
                logger.warning("Wikipedia page error for '%s': %s", title, e)
            except Exception as e:
                logger.warning("Wikipedia error for '%s': %s", title, e)
    except Exception as e:
        logger.error("Wikipedia search failed for query '%s': %s", query, e)

    return results
