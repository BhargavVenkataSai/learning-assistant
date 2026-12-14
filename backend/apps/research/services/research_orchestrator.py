"""
Research Orchestrator: coordinates multi-source research for a LearningSession.

Pipeline:
  LearningSession (+ survey answers + learner profile)
        ↓
  Research adapters (Wikipedia, arXiv, Apify Web, Apify Video)
        ↓
  Normalize results → ResearchResult dataclass
        ↓
  Save ResearchSource rows to PostgreSQL
"""
import logging
from typing import List, Optional, Dict, Any

from django.db import transaction

from apps.learning.models import LearningSession, SurveyAnswer
from apps.research.models import ResearchSource
from apps.research.services.source_processor import ResearchResult
from apps.research.services import wikipedia_service, arxiv_service, apify_service

logger = logging.getLogger(__name__)


def _build_survey_context(session: LearningSession) -> Dict[str, Any]:
    """Extract persisted survey answers as a structured context dict."""
    context: Dict[str, Any] = {
        "topic": session.topic,
        "objective": session.objective,
        "survey_answers": {},
    }
    try:
        survey = session.survey
        for q in survey.questions.prefetch_related("answers"):
            ans = q.answers.first()
            if ans:
                context["survey_answers"][q.question_key] = {
                    "selected_options": ans.selected_options,
                    "text_response": ans.text_response,
                }
    except Exception:
        pass
    return context


def _save_sources(session: LearningSession, results: List[ResearchResult]) -> List[ResearchSource]:
    """Persist normalized ResearchResult objects as ResearchSource rows."""
    saved: List[ResearchSource] = []
    with transaction.atomic():
        for r in results:
            if not r.title or not r.content:
                continue
            source = ResearchSource.objects.create(
                session=session,
                source_type=r.source_type,
                title=r.title[:500],
                url=r.url[:2000],
                author=r.author,
                published_date=r.published_date,
                summary=r.content[:2000],
                raw_content=r.content,
                metadata=r.metadata,
                relevance_score=r.relevance_score,
            )
            saved.append(source)
    return saved


def conduct_research(
    session: LearningSession,
    web_queries: Optional[List[str]] = None,
    academic_queries: Optional[List[str]] = None,
    video_queries: Optional[List[str]] = None,
    wiki_results: int = 3,
    arxiv_results: int = 3,
    web_results: int = 4,
    video_results: int = 2,
) -> List[ResearchSource]:
    """
    Orchestrate multi-source research for a LearningSession.
    
    Each adapter failure is isolated — if Apify fails, Wikipedia still succeeds.
    All results are normalized to ResearchResult before DB persistence.
    """
    topic = session.topic
    objective = session.objective

    # Default queries fall back to the topic itself
    wq = web_queries or [topic]
    aq = academic_queries or [topic]
    vq = video_queries or [topic]

    all_results: List[ResearchResult] = []

    # --- Wikipedia ---
    try:
        wiki = wikipedia_service.search_wikipedia(topic, num_results=wiki_results)
        logger.info("Wikipedia: %d results for '%s'", len(wiki), topic)
        all_results.extend(wiki)
    except Exception as e:
        logger.error("Wikipedia adapter error: %s", e)

    # --- arXiv ---
    try:
        for query in aq[:2]:
            arxiv = arxiv_service.search_arxiv(query, num_results=arxiv_results)
            logger.info("arXiv: %d results for '%s'", len(arxiv), query)
            all_results.extend(arxiv)
    except Exception as e:
        logger.error("arXiv adapter error: %s", e)

    # --- Apify Web ---
    try:
        for query in wq[:2]:
            web = apify_service.search_web(query, num_results=web_results)
            logger.info("Apify web: %d results for '%s'", len(web), query)
            all_results.extend(web)
    except Exception as e:
        logger.error("Apify web adapter error: %s", e)

    # --- Apify Video ---
    try:
        for query in vq[:1]:
            video = apify_service.search_videos(query, num_results=video_results)
            logger.info("Apify video: %d results for '%s'", len(video), query)
            all_results.extend(video)
    except Exception as e:
        logger.error("Apify video adapter error: %s", e)

    logger.info("Total raw results gathered: %d", len(all_results))

    # Persist to PostgreSQL
    saved = _save_sources(session, all_results)
    logger.info("Saved %d ResearchSource records for session %s", len(saved), session.id)
    return saved


def get_session_sources(session: LearningSession) -> List[ResearchSource]:
    """Return all ResearchSource records for a session ordered by relevance."""
    return list(
        ResearchSource.objects.filter(session=session).order_by("-relevance_score", "retrieved_at")
    )
