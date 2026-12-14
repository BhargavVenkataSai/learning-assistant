"""
Regression tests for the production-hardening pass.

Covers:
1. Destructive plan/lesson/quiz regeneration is guarded against silently
   wiping learner progress (completed lessons, quiz attempts).
2. A genuine Groq API call failure surfaces as a real error response
   instead of being silently persisted as fake "successful" content.
"""
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import (
    LearningSession, Survey, SurveyQuestion, SurveyAnswer,
    LearningPlan, LearningModule, Lesson, Quiz, QuizQuestion, QuizOption, QuizAttempt,
)
from apps.research.models import ResearchSource

User = get_user_model()


def _create_user(username, email, password="Password123!"):
    return User.objects.create_user(username=username, email=email, password=password)


def _make_session_with_completed_survey(user, topic="Python"):
    session = LearningSession.objects.create(
        user=user, topic=topic,
        objective="Learn it well",
        status=LearningSession.Status.IN_PROGRESS,
    )
    survey = Survey.objects.create(session=session, topic=topic)
    q = SurveyQuestion.objects.create(
        survey=survey, question_key="prior_knowledge",
        question_text="How much do you know?",
        question_type=SurveyQuestion.QuestionType.SINGLE_CHOICE,
        options=["Beginner", "Intermediate"], order=0,
    )
    SurveyAnswer.objects.create(question=q, selected_options=["Beginner"])
    return session


def _make_research_source(session, title="Test Source"):
    return ResearchSource.objects.create(
        session=session, source_type="WIKIPEDIA",
        title=title, summary="Some content.",
    )


def _make_plan_with_module(session):
    plan = LearningPlan.objects.create(
        session=session, title="Test Plan", description="desc",
        total_modules=1, estimated_hours=1.0,
    )
    module = LearningModule.objects.create(
        plan=plan, title="Module 1", description="desc", order=1, estimated_minutes=30,
    )
    return plan, module


def _make_lesson(module, is_completed=False):
    return Lesson.objects.create(
        module=module, title="Lesson 1",
        content_markdown="# Hello\nThis is a test lesson.",
        order=1, is_completed=is_completed,
    )


def _make_quiz_with_question(module):
    quiz = Quiz.objects.create(module=module)
    question = QuizQuestion.objects.create(
        quiz=quiz, question_text="Q1?", correct_option_index=0,
        explanation="Because.", order=1,
    )
    QuizOption.objects.create(question=question, option_text="Right", order=0)
    QuizOption.objects.create(question=question, option_text="Wrong", order=1)
    return quiz


# ===========================================================================
# Destructive regeneration guards
# ===========================================================================

class PlanRegenerationGuardTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("plan_regen", "plan_regen@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session_with_completed_survey(self.user)
        _make_research_source(self.session)

    @patch("apps.learning.views.index_sources")
    @patch("apps.learning.views.generate_curriculum")
    def test_regeneration_blocked_when_lesson_completed(self, mock_gen, mock_index):
        plan, module = _make_plan_with_module(self.session)
        _make_lesson(module, is_completed=True)

        res = self.client.post(f"/api/learning-sessions/{self.session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        mock_gen.assert_not_called()
        # The existing plan must survive untouched.
        self.assertTrue(LearningPlan.objects.filter(id=plan.id).exists())

    @patch("apps.learning.views.index_sources")
    @patch("apps.learning.views.generate_curriculum")
    def test_regeneration_blocked_when_quiz_attempts_exist(self, mock_gen, mock_index):
        plan, module = _make_plan_with_module(self.session)
        quiz = _make_quiz_with_question(module)
        QuizAttempt.objects.create(
            quiz=quiz, user=self.user, score=1, total_questions=1,
            correct_answers=1, passed=True, user_answers={},
        )

        res = self.client.post(f"/api/learning-sessions/{self.session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        mock_gen.assert_not_called()

    @patch("apps.learning.views.index_sources")
    @patch("apps.learning.views.generate_curriculum")
    def test_regeneration_allowed_with_force(self, mock_gen, mock_index):
        # The real generate_curriculum deletes the old plan before creating a
        # new one; since it's mocked here, just hand back the existing plan
        # object rather than inserting a second row for the same session
        # (would violate the OneToOneField uniqueness).
        plan, module = _make_plan_with_module(self.session)
        _make_lesson(module, is_completed=True)
        mock_gen.return_value = plan

        res = self.client.post(f"/api/learning-sessions/{self.session.id}/plan/generate/?force=true")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        mock_gen.assert_called_once()

    @patch("apps.learning.views.index_sources")
    @patch("apps.learning.views.generate_curriculum")
    def test_regeneration_allowed_without_force_when_no_progress(self, mock_gen, mock_index):
        """A plan that exists but has no completed lessons/attempts can regenerate freely."""
        plan, module = _make_plan_with_module(self.session)
        _make_lesson(module, is_completed=False)
        mock_gen.return_value = plan

        res = self.client.post(f"/api/learning-sessions/{self.session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        mock_gen.assert_called_once()


class LessonRegenerationGuardTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("lesson_regen", "lesson_regen@test.com")
        self.client.force_authenticate(user=self.user)
        session = _make_session_with_completed_survey(self.user)
        _, self.module = _make_plan_with_module(session)

    @patch("apps.learning.views.generate_lesson")
    def test_regeneration_blocked_when_lesson_completed(self, mock_gen):
        _make_lesson(self.module, is_completed=True)
        res = self.client.post(f"/api/modules/{self.module.id}/lesson/generate/")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        mock_gen.assert_not_called()

    @patch("apps.learning.views.generate_lesson")
    def test_regeneration_allowed_with_force(self, mock_gen):
        lesson = _make_lesson(self.module, is_completed=True)
        mock_gen.return_value = lesson
        res = self.client.post(f"/api/modules/{self.module.id}/lesson/generate/?force=true")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        mock_gen.assert_called_once()

    @patch("apps.learning.views.generate_lesson")
    def test_first_generation_not_blocked(self, mock_gen):
        """No existing lesson at all — must proceed without needing force."""
        mock_gen.return_value = _make_lesson(self.module, is_completed=False)
        res = self.client.post(f"/api/modules/{self.module.id}/lesson/generate/")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        mock_gen.assert_called_once()


class QuizRegenerationGuardTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("quiz_regen", "quiz_regen@test.com")
        self.client.force_authenticate(user=self.user)
        session = _make_session_with_completed_survey(self.user)
        _, self.module = _make_plan_with_module(session)

    @patch("apps.learning.views.generate_module_quiz")
    def test_regeneration_blocked_when_attempts_exist(self, mock_gen):
        quiz = _make_quiz_with_question(self.module)
        QuizAttempt.objects.create(
            quiz=quiz, user=self.user, score=1, total_questions=1,
            correct_answers=1, passed=True, user_answers={},
        )
        res = self.client.post(f"/api/modules/{self.module.id}/quiz/generate/")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        mock_gen.assert_not_called()
        # Attempt history must survive untouched.
        self.assertEqual(QuizAttempt.objects.filter(quiz=quiz).count(), 1)

    @patch("apps.learning.views.generate_module_quiz")
    def test_regeneration_allowed_with_force(self, mock_gen):
        quiz = _make_quiz_with_question(self.module)
        QuizAttempt.objects.create(
            quiz=quiz, user=self.user, score=1, total_questions=1,
            correct_answers=1, passed=True, user_answers={},
        )
        mock_gen.return_value = quiz
        res = self.client.post(f"/api/modules/{self.module.id}/quiz/generate/?force=true")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        mock_gen.assert_called_once()

    @patch("apps.learning.views.generate_module_quiz")
    def test_regeneration_allowed_without_force_when_no_attempts(self, mock_gen):
        quiz = _make_quiz_with_question(self.module)
        mock_gen.return_value = quiz
        res = self.client.post(f"/api/modules/{self.module.id}/quiz/generate/")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        mock_gen.assert_called_once()


# ===========================================================================
# Silent AI/Groq failure surfacing
# ===========================================================================

class SilentAIFailureTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("ai_failure", "ai_failure@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session_with_completed_survey(self.user)
        _make_research_source(self.session)
        retrieval = patch(
            "apps.ai_service.generators.lesson_engine.retrieve_context",
            return_value=[{"content": "Test source", "source_id": "test", "title": "Test"}],
        )
        self.retrieve_context = retrieval.start()
        self.addCleanup(retrieval.stop)

    @patch("apps.ai_service.generators.lesson_engine.call_groq_json")
    def test_retrieval_failure_prevents_lesson_generation(self, mock_call):
        _, module = _make_plan_with_module(self.session)
        self.retrieve_context.side_effect = RuntimeError("Index unavailable")
        res = self.client.post(f"/api/modules/{module.id}/lesson/generate/")
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(Lesson.objects.filter(module=module).exists())
        mock_call.assert_not_called()

    @patch("apps.learning.views.index_sources", side_effect=RuntimeError("Index unavailable"))
    @patch("apps.learning.views.generate_curriculum")
    def test_index_failure_prevents_curriculum_generation(self, mock_generate, _mock_index):
        res = self.client.post(f"/api/learning-sessions/{self.session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        mock_generate.assert_not_called()

    @patch("apps.ai_service.generators.lesson_engine.call_groq_json", return_value={})
    def test_invalid_generated_content_is_not_persisted(self, _mock_call):
        _, module = _make_plan_with_module(self.session)
        for kind, model in (("lesson", Lesson), ("quiz", Quiz)):
            with self.subTest(kind=kind):
                res = self.client.post(f"/api/modules/{module.id}/{kind}/generate/")
                self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
                self.assertFalse(model.objects.filter(module=module).exists())

    @patch("apps.learning.views.index_sources")
    @patch("apps.ai_service.generators.curriculum_engine.call_groq_json")
    def test_curriculum_groq_failure_returns_error_not_fake_success(self, mock_call, mock_index):
        mock_call.side_effect = RuntimeError("Groq API unreachable")

        res = self.client.post(f"/api/learning-sessions/{self.session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertFalse(LearningPlan.objects.filter(session=self.session).exists())

    @patch("apps.ai_service.generators.lesson_engine.call_groq_json")
    def test_lesson_groq_failure_returns_error_not_fake_success(self, mock_call):
        session = self.session
        _, module = _make_plan_with_module(session)
        mock_call.side_effect = RuntimeError("Groq API unreachable")

        res = self.client.post(f"/api/modules/{module.id}/lesson/generate/")
        self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertFalse(Lesson.objects.filter(module=module).exists())

    @patch("apps.ai_service.generators.lesson_engine.call_groq_json")
    def test_quiz_groq_failure_returns_error_not_fake_success(self, mock_call):
        _, module = _make_plan_with_module(self.session)
        mock_call.side_effect = RuntimeError("Groq API unreachable")

        res = self.client.post(f"/api/modules/{module.id}/quiz/generate/")
        self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertFalse(Quiz.objects.filter(module=module).exists())

    @override_settings(DEBUG=False)
    @patch("apps.ai_service.generators.lesson_engine.call_groq_json")
    def test_error_detail_hides_internal_exception_text_in_production(self, mock_call):
        _, module = _make_plan_with_module(self.session)
        mock_call.side_effect = RuntimeError("super-secret-internal-detail")

        res = self.client.post(f"/api/modules/{module.id}/lesson/generate/")
        self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertNotIn("super-secret-internal-detail", str(res.data))

    @override_settings(DEBUG=True)
    @patch("apps.ai_service.generators.lesson_engine.call_groq_json")
    def test_error_detail_includes_internal_exception_text_in_debug(self, mock_call):
        # Django's test runner forces DEBUG=False for all tests unless
        # explicitly overridden — override it here since this test verifies
        # the DEBUG=True behavior specifically.
        _, module = _make_plan_with_module(self.session)
        mock_call.side_effect = RuntimeError("helpful-debug-detail")

        res = self.client.post(f"/api/modules/{module.id}/lesson/generate/")
        self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertIn("helpful-debug-detail", str(res.data))
