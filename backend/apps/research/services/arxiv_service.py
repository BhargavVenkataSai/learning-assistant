"""
arXiv research adapter.
Migrated and improved from the legacy researcher.py.
Returns List[ResearchResult] — no provider-specific formats leak out.
"""
import logging
from typing import List

logger = logging.getLogger(__name__)


def search_arxiv(query: str, num_results: int = 3) -> List:
    """
    Search arXiv for academic papers and return normalized ResearchResult objects.
    """
    from apps.research.services.source_processor import ResearchResult

    results: List[ResearchResult] = []
    try:
        import arxiv as arxiv_lib
        client = arxiv_lib.Client()
        search = arxiv_lib.Search(
            query=query,
            max_results=num_results,
            sort_by=arxiv_lib.SortCriterion.Relevance,
        )
        for paper in client.results(search):
            authors = ", ".join(a.name for a in paper.authors[:5])
            summary = paper.summary
            if len(summary) > 600:
                summary = summary[:600] + "..."
            pub_date = paper.published.date() if paper.published else None
            results.append(ResearchResult(
                source_type="ARXIV",
                title=paper.title,
                content=summary,
                url=paper.pdf_url or str(paper.entry_id),
                author=authors,
                published_date=pub_date,
                metadata={
                    "arxiv_id": str(paper.entry_id),
                    "categories": paper.categories,
                },
                relevance_score=0.85,
            ))
    except Exception as e:
        logger.error("arXiv search failed for query '%s': %s", query, e)

    return results
