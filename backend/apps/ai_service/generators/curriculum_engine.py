"""Curriculum engine."""
import logging
from typing import List

from django.db import transaction
from pydantic import ValidationError

from apps.learning.models import LearningSession, LearningPlan, LearningModule
from apps.research.models import ResearchSource
from apps.ai_service.groq_client import call_groq_json
from apps.ai_service.prompts.curriculum_prompts import build_curriculum_prompt
from apps.ai_service.schemas import LearningPlanSchema
from apps.research.services.research_orchestrator import _build_survey_context

logger = logging.getLogger(__name__)


def generate_curriculum(session: LearningSession) -> LearningPlan:
    """
    Generate a full LearningPlan and LearningModules from research sources.
    """
    logger.info("Generating curriculum for session %s", session.id)

    # 1. Gather context
    survey_context = _build_survey_context(session)
    learner_level = "beginner"
    try:
        profile = session.user.learner_profile
        learner_level = profile.knowledge_level.lower()
    except Exception:
        pass

    # Gather top research summaries
    sources = list(ResearchSource.objects.filter(session=session).order_by("-relevance_score")[:5])
    research_summaries = [s.summary for s in sources if s.summary]

    # 2. Build prompt
    prompt = build_curriculum_prompt(
        topic=session.topic,
        objective=session.objective,
        survey_answers=survey_context.get("survey_answers", {}),
        learner_level=learner_level,
        research_summaries=research_summaries,
    )
    messages = [{"role": "user", "content": prompt}]

    # 3. Call Groq
    # NOTE: intentionally not caught here. A Groq call failure (bad key,
    # network, rate limit) is a hard failure, not something to paper over
    # with a placeholder curriculum — let it propagate so the view returns
    # a real error instead of silently persisting fallback content as if
    # generation had succeeded. A malformed-but-received response is a
    # separate, softer failure mode handled by the ValidationError fallback
    # below.
    raw_json = call_groq_json(messages=messages, temperature=0.4)

    # 4. Validate output
    try:
        validated_plan = LearningPlanSchema.model_validate(raw_json)
    except ValidationError as e:
        logger.warning("Groq curriculum output failed validation: %s", e)
        # Fallback curriculum
        validated_plan = LearningPlanSchema(
            title=f"Learning Plan: {session.topic}",
            overview="Generated fallback plan.",
            estimated_total_hours=1.0,
            modules=[
                {
                    "title": "Introduction",
                    "description": "Basic concepts",
                    "order": 1,
                    "estimated_minutes": 30,
                    "key_concepts": [],
                }
            ]
        )

    # 5. Persist to DB
    with transaction.atomic():
        # Clean up any existing plan/modules for this session if regenerating
        LearningPlan.objects.filter(session=session).delete()

        plan = LearningPlan.objects.create(
            session=session,
            title=validated_plan.title,
            description=validated_plan.overview,
            total_modules=len(validated_plan.modules),
            estimated_hours=validated_plan.estimated_total_hours,
        )

        for mod_data in validated_plan.modules:
            LearningModule.objects.create(
                plan=plan,
                title=mod_data.title,
                description=mod_data.description,
                order=mod_data.order,
                estimated_minutes=mod_data.estimated_minutes,
            )

    logger.info("Saved LearningPlan with %d modules for session %s", len(validated_plan.modules), session.id)
    return plan
