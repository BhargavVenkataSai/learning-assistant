"""Lesson and Quiz engine."""
import logging
from typing import List

from django.db import transaction
from apps.ai_service.errors import RetrievalUnavailable

from apps.learning.models import LearningModule, Lesson, Citation, Quiz, QuizQuestion, QuizOption
from apps.research.models import ResearchSource
from apps.ai_service.groq_client import call_groq_json
from apps.ai_service.prompts.lesson_prompts import build_lesson_prompt, build_quiz_prompt
from apps.ai_service.schemas import LessonSchema, QuizSchema
from apps.research.services.research_orchestrator import _build_survey_context
from apps.research.services.rag_service import index_sources, retrieve_context

logger = logging.getLogger(__name__)


def generate_lesson(module: LearningModule) -> Lesson:
    """
    Generate a Lesson for a LearningModule using RAG context.
    """
    session = module.plan.session
    logger.info("Generating lesson for module %s (session %s)", module.id, session.id)

    # 1. Gather context
    survey_context = _build_survey_context(session)
    learner_level = "beginner"
    try:
        profile = session.user.learner_profile
        learner_level = profile.knowledge_level.lower()
    except Exception:
        pass

    # 2. Retrieve RAG context (Phase 7 RAG service)
    query = f"{module.title}: {module.description}"
    try:
        rag_chunks = retrieve_context(session, query, n_results=5)
        if not rag_chunks and index_sources(session, list(session.research_sources.all())):
            rag_chunks = retrieve_context(session, query, n_results=5)
    except Exception as e:
        raise RetrievalUnavailable("Research retrieval is temporarily unavailable. Try again.") from e
    if not rag_chunks:
        raise RetrievalUnavailable("No indexed research is available for this lesson. Run research again and retry.")

    # 3. Build prompt
    prompt = build_lesson_prompt(
        topic=session.topic,
        objective=session.objective,
        survey_answers=survey_context.get("survey_answers", {}),
        learner_level=learner_level,
        module_title=module.title,
        module_description=module.description,
        rag_context=rag_chunks,
    )
    messages = [{"role": "user", "content": prompt}]

    # 4. Call Groq
    # NOTE: intentionally not caught here — a Groq call failure must not be
    # silently persisted as a fake "successful" lesson (see generate_module_quiz
    # and generate_curriculum for the same reasoning). Let it propagate to the
    # view so the client gets a real error instead of a broken placeholder
    # lesson saved with a 201.
    raw_json = call_groq_json(messages=messages, temperature=0.3, max_tokens=6000)

    # 5. Validate output
    validated_lesson = LessonSchema.model_validate(raw_json)

    # 6. Persist to DB
    with transaction.atomic():
        # Clear existing lesson if regenerating
        Lesson.objects.filter(module=module).delete()

        lesson = Lesson.objects.create(
            module=module,
            title=validated_lesson.title,
            content_markdown=validated_lesson.content_markdown,
            mermaid_diagram=validated_lesson.mermaid_diagram,
            practical_exercise=validated_lesson.practical_exercise,
            order=1,  # Currently 1 lesson per module
        )

        # Save citations
        for cite_data in validated_lesson.citations:
            try:
                # Only save citation if the source_id actually exists in this session
                source = ResearchSource.objects.get(id=cite_data.source_id, session=session)
                Citation.objects.create(
                    lesson=lesson,
                    source=source,
                    claim_text=cite_data.claim_text,
                    inline_ref_id=cite_data.inline_ref_id,
                )
            except (ResearchSource.DoesNotExist, Exception) as cite_err:
                logger.warning("Skipping citation for source_id %s: %s", cite_data.source_id, cite_err)

    logger.info("Saved Lesson for module %s", module.id)
    return lesson


def generate_module_quiz(module: LearningModule) -> Quiz:
    """
    Generate a quiz for a module based on its lessons.
    """
    logger.info("Generating quiz for module %s", module.id)
    
    session = module.plan.session
    learner_level = "beginner"
    try:
        learner_level = session.user.learner_profile.knowledge_level.lower()
    except Exception:
        pass

    lessons = list(module.lesson_set.all())
    lesson_contents = [l.content_markdown for l in lessons]
    
    prompt = build_quiz_prompt(
        module_title=module.title,
        lesson_contents=lesson_contents,
        learner_level=learner_level,
    )
    
    messages = [{"role": "user", "content": prompt}]

    # NOTE: intentionally not caught here — see generate_lesson.
    raw_json = call_groq_json(messages=messages, temperature=0.3)

    validated_quiz = QuizSchema.model_validate(raw_json)

    with transaction.atomic():
        Quiz.objects.filter(module=module).delete()
        
        quiz = Quiz.objects.create(module=module)
        
        for q_data in validated_quiz.questions:
            q = QuizQuestion.objects.create(
                quiz=quiz,
                question_text=q_data.question_text,
                correct_option_index=q_data.correct_option_index,
                explanation=q_data.explanation,
                order=q_data.order,
            )
            for opt_data in q_data.options:
                QuizOption.objects.create(
                    question=q,
                    option_text=opt_data.option_text,
                    order=opt_data.order,
                )
                
    logger.info("Saved Quiz for module %s", module.id)
    return quiz
