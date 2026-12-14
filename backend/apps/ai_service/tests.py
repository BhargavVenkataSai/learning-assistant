"""
Phase 6 AI Service tests.
All Groq API calls are mocked.
"""
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.contrib.auth import get_user_model

from apps.learning.models import LearningSession
from apps.ai_service.schemas import ResearchPlanSchema, LearningPlanSchema
from apps.ai_service.generators.survey_engine import groq_survey_generator

User = get_user_model()

class AiServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="test_ai_user", email="ai@test.com", password="Password123!"
        )
        self.session = LearningSession.objects.create(
            user=self.user,
            topic="Django Signals",
            objective="Understand post_save",
        )

    @patch("apps.ai_service.generators.survey_engine.call_groq_json")
    def test_survey_generator_success(self, mock_groq):
        """Groq survey generator returns correctly formatted questions."""
        mock_groq.return_value = {
            "questions": [
                {
                    "question_key": "q1",
                    "question_text": "How much do you know?",
                    "question_type": "SINGLE_CHOICE",
                    "options": ["Nothing", "Something"],
                    "order": 1
                },
                {
                    "question_key": "q2",
                    "question_text": "Goal?",
                    "question_type": "TEXT",
                    "options": [],
                    "order": 2
                },
                {
                    "question_key": "q3",
                    "question_text": "Format?",
                    "question_type": "MULTI_CHOICE",
                    "options": ["Visual", "Text"],
                    "order": 3
                }
            ]
        }

        questions = groq_survey_generator.generate_questions("Django Signals")
        self.assertEqual(len(questions), 3)
        self.assertEqual(questions[0]["question_key"], "q1")
        self.assertEqual(questions[0]["question_type"], "SINGLE_CHOICE")

    @patch("apps.ai_service.generators.survey_engine.call_groq_json")
    def test_survey_generator_fallback_on_invalid(self, mock_groq):
        """Falls back to deterministic generator if Pydantic validation fails."""
        mock_groq.return_value = {
            "bad_format": "not what was asked"
        }
        
        # Should not raise exception, should use fallback
        questions = groq_survey_generator.generate_questions("Django")
        self.assertGreater(len(questions), 0)
        keys = [q["question_key"] for q in questions]
        self.assertIn("prior_knowledge", keys) # deterministic generator key

    @patch("apps.ai_service.generators.research_planner.call_groq_json")
    def test_research_planner(self, mock_groq):
        mock_groq.return_value = {
            "focus_areas": ["A", "B", "C"],
            "web_queries": ["Q1"],
            "academic_queries": [],
            "video_queries": [],
            "learner_level": "advanced"
        }
        
        from apps.ai_service.generators.research_planner import generate_research_plan
        plan = generate_research_plan(self.session)
        
        self.assertEqual(plan.session, self.session)
        self.assertEqual(plan.focus_areas, ["A", "B", "C"])
        self.assertEqual(plan.learner_level, "advanced")

    def test_pydantic_schema_validation(self):
        """Test Pydantic schemas reject bad data without DB hitting."""
        # Invalid: missing title
        bad_module = {"description": "desc", "order": 1}
        bad_plan = {
            "title": "Title",
            "overview": "Overview",
            "modules": [bad_module]
        }
        
        from pydantic import ValidationError
        with self.assertRaises(ValidationError):
            LearningPlanSchema.model_validate(bad_plan)

        # Valid
        good_module = {"title": "M1", "description": "desc", "order": 1, "estimated_minutes": 45}
        good_plan = {
            "title": "Title",
            "overview": "Overview",
            "estimated_total_hours": 1.5,
            "modules": [good_module]
        }
        plan = LearningPlanSchema.model_validate(good_plan)
        self.assertEqual(len(plan.modules), 1)
        self.assertEqual(plan.modules[0].estimated_minutes, 45)
