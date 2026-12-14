"""
Apify research adapter: web search and YouTube video research.
Uses real Apify when APIFY_API_TOKEN is configured.
Falls back to clearly-labelled mock data ONLY in DEBUG mode.
Never silently replaces production research with fake data.
"""
import os
import logging
from typing import List

logger = logging.getLogger(__name__)

_APIFY_TOKEN = None


def _get_token() -> str:
    global _APIFY_TOKEN
    if _APIFY_TOKEN is None:
        from django.conf import settings
        _APIFY_TOKEN = getattr(settings, "APIFY_API_TOKEN", "") or ""
    return _APIFY_TOKEN


def _is_debug() -> bool:
    from django.conf import settings
    return bool(settings.DEBUG)


# ---------------------------------------------------------------------------
# Web Search
# ---------------------------------------------------------------------------

def search_web(query: str, num_results: int = 5) -> List:
    """
    Search the web using Apify Google Search Scraper.
    Falls back to mock data ONLY in DEBUG mode when token is absent.
    """
    from apps.research.services.source_processor import ResearchResult

    token = _get_token()
    if token and token not in ("your_apify_api_token_here", ""):
        return _apify_web_search(query, num_results, token)

    if _is_debug():
        logger.warning("APIFY_API_TOKEN not set — returning mock web results (DEBUG mode).")
        return _mock_web_results(query, num_results)

    logger.error("APIFY_API_TOKEN not configured and not in DEBUG mode — skipping web search.")
    return []


def _apify_web_search(query: str, num_results: int, token: str) -> List:
    from apps.research.services.source_processor import ResearchResult
    results: List[ResearchResult] = []
    try:
        from apify_client import ApifyClient
        client = ApifyClient(token)
        run = client.actor("apify/google-search-scraper").call(run_input={
            "queries": [query],
            "resultsPerPage": num_results,
            "maxPagesPerQuery": 1,
        })
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            for organic in item.get("organicResults", [])[:num_results]:
                results.append(ResearchResult(
                    source_type="WEB_APIFY",
                    title=organic.get("title", ""),
                    content=organic.get("description", ""),
                    url=organic.get("url", ""),
                    metadata={"position": organic.get("position", 0)},
                    relevance_score=0.7,
                ))
        logger.info("Apify web search returned %d results for '%s'", len(results), query)
    except Exception as e:
        logger.error("Apify web search failed for '%s': %s", query, e)
    return results


def _mock_web_results(query: str, num_results: int) -> List:
    """Mock web results for DEBUG/test mode only."""
    from apps.research.services.source_processor import ResearchResult
    templates = [
        {
            "title": f"{query} - Comprehensive Overview",
            "content": f"A thorough examination of {query}, covering its history, key concepts, and current developments.",
            "url": f"https://example.com/{query.replace(' ', '-').lower()}-overview",
        },
        {
            "title": f"Introduction to {query}",
            "content": f"This guide breaks down the fundamentals of {query}, explaining core principles and practical applications.",
            "url": f"https://example.com/intro-{query.replace(' ', '-').lower()}",
        },
        {
            "title": f"{query}: Best Practices and Patterns",
            "content": f"Learn the industry best practices and common design patterns used with {query}.",
            "url": f"https://example.com/{query.replace(' ', '-').lower()}-best-practices",
        },
    ]
    return [
        ResearchResult(
            source_type="WEB_APIFY_MOCK",
            title=t["title"],
            content=t["content"],
            url=t["url"],
            metadata={"mock": True},
            relevance_score=0.5,
        )
        for t in templates[:num_results]
    ]


# ---------------------------------------------------------------------------
# Video Research
# ---------------------------------------------------------------------------

def search_videos(query: str, num_results: int = 3) -> List:
    """
    Search YouTube using Apify YouTube Scraper.
    Falls back to mock data ONLY in DEBUG mode when token is absent.
    """
    token = _get_token()
    if token and token not in ("your_apify_api_token_here", ""):
        return _apify_video_search(query, num_results, token)

    if _is_debug():
        logger.warning("APIFY_API_TOKEN not set — returning mock video results (DEBUG mode).")
        return _mock_video_results(query, num_results)

    logger.error("APIFY_API_TOKEN not configured and not in DEBUG mode — skipping video search.")
    return []


def _apify_video_search(query: str, num_results: int, token: str) -> List:
    from apps.research.services.source_processor import ResearchResult
    results = []
    try:
        from apify_client import ApifyClient
        client = ApifyClient(token)
        run = client.actor("streamer/youtube-scraper").call(run_input={
            "searchKeywords": query,
            "maxResults": num_results,
        })
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            text = item.get("text", "") or item.get("description", "")
            if len(text) > 600:
                text = text[:600] + "..."
            results.append(ResearchResult(
                source_type="VIDEO_APIFY",
                title=item.get("title", ""),
                content=text,
                url=item.get("url", ""),
                author=item.get("channelName", ""),
                metadata={
                    "duration": item.get("duration", ""),
                    "views": item.get("viewCount", 0),
                },
                relevance_score=0.65,
            ))
            if len(results) >= num_results:
                break
        logger.info("Apify video search returned %d results for '%s'", len(results), query)
    except Exception as e:
        logger.error("Apify video search failed for '%s': %s", query, e)
    return results


def _mock_video_results(query: str, num_results: int) -> List:
    """Mock video results for DEBUG/test mode only."""
    from apps.research.services.source_processor import ResearchResult
    return [
        ResearchResult(
            source_type="VIDEO_APIFY_MOCK",
            title=f"{query} Explained in 15 Minutes",
            content=f"[MOCK] Comprehensive video introduction to {query} covering key concepts, examples, and practical demonstrations.",
            url=f"https://youtube.com/watch?v=mock_{query.replace(' ', '_').lower()}",
            author="Mock Educational Channel",
            metadata={"duration": "15:00", "mock": True},
            relevance_score=0.5,
        )
    ][:num_results]
