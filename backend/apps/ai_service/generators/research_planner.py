"""Research planner generator."""
import logging
from typing import Dict, Any

from pydantic import ValidationError

from apps.learning.models import LearningSession
from apps.research.models import ResearchPlan
from apps.ai_service.groq_client import call_groq_json
from apps.ai_service.prompts.research_prompts import build_research_plan_prompt
from apps.ai_service.schemas import ResearchPlanSchema
from apps.research.services.research_orchestrator import _build_survey_context

logger = logging.getLogger(__name__)


def generate_research_plan(session: LearningSession) -> ResearchPlan:
    """
    Generate a research plan using Groq and persist it to PostgreSQL.
    Extracts survey answers and learner profile for context.
    """
    logger.info("Generating research plan for session %s", session.id)

    # 1. Gather context
    survey_context = _build_survey_context(session)
    learner_level = "beginner"
    try:
        profile = session.user.learner_profile
        learner_level = profile.knowledge_level.lower()
    except Exception:
        pass

    # 2. Build prompt
    prompt = build_research_plan_prompt(
        topic=session.topic,
        objective=session.objective,
        survey_answers=survey_context.get("survey_answers", {}),
        learner_level=learner_level,
    )
    messages = [{"role": "user", "content": prompt}]

    # 3. Call Groq
    try:
        raw_json = call_groq_json(messages=messages, temperature=0.3)
    except Exception as e:
        logger.error("Failed to call Groq for research plan: %s", e)
        raw_json = {}

    # 4. Validate output with Pydantic
    try:
        validated_plan = ResearchPlanSchema.model_validate(raw_json)
    except ValidationError as e:
        logger.warning("Groq output failed validation, using fallback: %s", e)
        # Fallback to topic queries if validation fails
        validated_plan = ResearchPlanSchema(
            focus_areas=[session.topic],
            web_queries=[session.topic],
            academic_queries=[],
            video_queries=[session.topic],
            learner_level=learner_level,
        )

    # 5. Persist to DB
    # Update or create to handle retry cases
    plan, _ = ResearchPlan.objects.update_or_create(
        session=session,
        defaults={
            "focus_areas": validated_plan.focus_areas,
            "web_queries": validated_plan.web_queries,
            "academic_queries": validated_plan.academic_queries,
            "video_queries": validated_plan.video_queries,
            "learner_level": validated_plan.learner_level,
            "raw_plan": raw_json,
        }
    )
    logger.info("Saved ResearchPlan for session %s", session.id)
    return plan
