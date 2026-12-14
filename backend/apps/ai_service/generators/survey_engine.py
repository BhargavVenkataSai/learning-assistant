"""AI-powered Survey Generator."""
import logging
from typing import List, Dict, Any, Optional

from pydantic import ValidationError

from apps.learning.services.survey_generator import BaseSurveyGenerator, default_survey_generator
from apps.profiles.models import LearnerProfile
from apps.ai_service.groq_client import call_groq_json
from apps.ai_service.prompts.survey_prompts import build_survey_prompt
from apps.ai_service.schemas import SurveySchema

logger = logging.getLogger(__name__)


class GroqSurveyGenerator(BaseSurveyGenerator):
    """
    Dynamically generates personalized survey questions using Groq.
    Falls back to deterministic generator if API call fails.
    """
    def generate_questions(
        self,
        topic: str,
        objective: str = "",
        learner_profile: Optional[LearnerProfile] = None
    ) -> List[Dict[str, Any]]:
        
        learner_level = "unknown"
        if learner_profile:
            learner_level = learner_profile.knowledge_level.lower()

        prompt = build_survey_prompt(topic, objective, learner_level)
        messages = [{"role": "user", "content": prompt}]

        try:
            raw_json = call_groq_json(messages=messages, temperature=0.3)
        except Exception as e:
            logger.error("Groq survey generation failed, using deterministic fallback: %s", e)
            return default_survey_generator.generate_questions(topic, objective, learner_profile)

        try:
            validated_survey = SurveySchema.model_validate(raw_json)
        except ValidationError as e:
            logger.warning("Groq survey output failed validation, using fallback: %s", e)
            return default_survey_generator.generate_questions(topic, objective, learner_profile)

        # Convert back to simple dicts as expected by the caller
        questions = []
        for i, q in enumerate(validated_survey.questions):
            questions.append({
                "question_key": q.question_key,
                "question_text": q.question_text,
                "question_type": q.question_type,
                "options": q.options,
                "order": q.order if q.order is not None else i,
            })
            
        logger.info("Successfully generated %d survey questions using Groq", len(questions))
        return questions

# Export singleton
groq_survey_generator = GroqSurveyGenerator()
