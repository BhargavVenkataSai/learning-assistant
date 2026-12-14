"""
Phase 8 tests: Research plan API, plan generation guards, lesson/module completion,
progress calculation, and session status lifecycle.

All AI and external API calls are mocked.
"""
import uuid
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import (
    LearningSession, Survey, SurveyQuestion, SurveyAnswer,
    LearningPlan, LearningModule, Lesson,
)
from apps.research.models import ResearchSource, ResearchPlan

User = get_user_model()


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _create_user(username, email, password="Password123!"):
    return User.objects.create_user(username=username, email=email, password=password)


def _make_session_with_completed_survey(user, topic="Python"):
    """Create a session + survey + all answers so survey is 'completed'."""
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
        module=module,
        title="Lesson 1",
        content_markdown="# Hello\nThis is a test lesson.",
        order=1,
        is_completed=is_completed,
    )


def _make_research_source(session, title="Test Source"):
    return ResearchSource.objects.create(
        session=session, source_type="WIKIPEDIA",
        title=title, summary="Some content.",
    )


# ===========================================================================
# Phase 8.1 — Research Plan API
# ===========================================================================

class GenerateResearchPlanTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("rp_user", "rp@test.com")
        self.other_user = _create_user("rp_other", "rpother@test.com")
        self.client.force_authenticate(user=self.user)

    @patch("apps.research.views.generate_research_plan")
    def test_generate_research_plan_success(self, mock_gen):
        session = _make_session_with_completed_survey(self.user, "FastAPI")
        mock_plan = ResearchPlan.objects.create(
            session=session,
            focus_areas=["REST", "async"],
            web_queries=["FastAPI tutorial"],
            academic_queries=[],
            video_queries=["FastAPI video"],
            learner_level="beginner",
        )
        mock_gen.return_value = mock_plan

        res = self.client.post(f"/api/learning-sessions/{session.id}/research/plan/")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("web_queries", res.data)
        mock_gen.assert_called_once()

    def test_generate_research_plan_requires_survey_completion(self):
        """Survey not completed → 400."""
        session = LearningSession.objects.create(
            user=self.user, topic="Topic",
            status=LearningSession.Status.SURVEY_PENDING,
        )
        Survey.objects.create(session=session, topic="Topic")
        # No answers added → survey not complete

        res = self.client.post(f"/api/learning-sessions/{session.id}/research/plan/")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Survey must be completed", res.data["detail"])

    def test_generate_research_plan_requires_survey_exists(self):
        """No survey at all → 400."""
        session = LearningSession.objects.create(
            user=self.user, topic="Topic",
            status=LearningSession.Status.SURVEY_PENDING,
        )
        res = self.client.post(f"/api/learning-sessions/{session.id}/research/plan/")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_generate_research_plan_enforces_ownership(self):
        """Other user's session → 404."""
        session = _make_session_with_completed_survey(self.other_user, "Go")
        self.client.force_authenticate(user=self.user)
        res = self.client.post(f"/api/learning-sessions/{session.id}/research/plan/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_research_plan_returns_existing(self):
        session = _make_session_with_completed_survey(self.user)
        plan = ResearchPlan.objects.create(
            session=session, focus_areas=["A"],
            web_queries=["q1"], academic_queries=[], video_queries=[], learner_level="beginner",
        )
        res = self.client.get(f"/api/learning-sessions/{session.id}/research/plan/detail/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["focus_areas"], ["A"])

    def test_get_research_plan_404_when_none(self):
        session = _make_session_with_completed_survey(self.user)
        res = self.client.get(f"/api/learning-sessions/{session.id}/research/plan/detail/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


# ===========================================================================
# Phase 8.2 — Plan generation requires research sources
# ===========================================================================

class GenerateLearningPlanGuardTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("plan_user", "plan@test.com")
        self.client.force_authenticate(user=self.user)

    def test_plan_generation_blocked_without_survey(self):
        session = LearningSession.objects.create(
            user=self.user, topic="Topic",
            status=LearningSession.Status.SURVEY_PENDING,
        )
        Survey.objects.create(session=session, topic="Topic")
        res = self.client.post(f"/api/learning-sessions/{session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Survey must be completed", res.data["detail"])

    def test_plan_generation_blocked_without_research_sources(self):
        session = _make_session_with_completed_survey(self.user)
        # No ResearchSource rows → should return 400
        res = self.client.post(f"/api/learning-sessions/{session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("research", res.data["detail"].lower())

    @patch("apps.learning.views.index_sources")
    @patch("apps.learning.views.generate_curriculum")
    def test_plan_generation_succeeds_with_sources(self, mock_gen, mock_index):
        session = _make_session_with_completed_survey(self.user)
        _make_research_source(session)

        mock_plan = LearningPlan.objects.create(
            session=session, title="Plan", description="",
            total_modules=1, estimated_hours=1.0,
        )
        mock_gen.return_value = mock_plan
        mock_index.return_value = 5

        res = self.client.post(f"/api/learning-sessions/{session.id}/plan/generate/")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["title"], "Plan")
        mock_index.assert_called_once()
        mock_gen.assert_called_once()


# ===========================================================================
# Phase 8.3 — Lesson & Module Completion
# ===========================================================================

class LessonCompletionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("lc_user", "lc@test.com")
        self.other_user = _create_user("lc_other", "lcother@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session_with_completed_survey(self.user)
        _, self.module = _make_plan_with_module(self.session)
        self.lesson = _make_lesson(self.module)

    def test_complete_lesson_marks_completed(self):
        self.assertFalse(self.lesson.is_completed)
        res = self.client.post(f"/api/lessons/{self.lesson.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["lesson_completed"])

        self.lesson.refresh_from_db()
        self.assertTrue(self.lesson.is_completed)
        self.assertIsNotNone(self.lesson.completed_at)

    def test_complete_lesson_sets_completed_at(self):
        res = self.client.post(f"/api/lessons/{self.lesson.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.lesson.refresh_from_db()
        self.assertIsNotNone(self.lesson.completed_at)

    def test_complete_lesson_idempotent(self):
        """Calling complete twice should not error."""
        self.client.post(f"/api/lessons/{self.lesson.id}/complete/")
        res = self.client.post(f"/api/lessons/{self.lesson.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_complete_lesson_auto_completes_module_when_all_done(self):
        """When the only lesson in a module is completed, the module is also marked complete."""
        res = self.client.post(f"/api/lessons/{self.lesson.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["module_completed"])
        self.module.refresh_from_db()
        self.assertTrue(self.module.is_completed)

    def test_complete_lesson_does_not_auto_complete_module_with_pending_lessons(self):
        """Module stays incomplete while another lesson is still pending."""
        lesson2 = _make_lesson(self.module)
        res = self.client.post(f"/api/lessons/{self.lesson.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data["module_completed"])
        self.module.refresh_from_db()
        self.assertFalse(self.module.is_completed)

    def test_complete_lesson_enforces_ownership(self):
        self.client.force_authenticate(user=self.other_user)
        res = self.client.post(f"/api/lessons/{self.lesson.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_unfinished_module_cannot_be_completed_directly(self):
        res = self.client.post(f"/api/modules/{self.module.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        self.module.refresh_from_db()
        self.assertFalse(self.module.is_completed)

    def test_complete_module_enforces_ownership(self):
        self.client.force_authenticate(user=self.other_user)
        res = self.client.post(f"/api/modules/{self.module.id}/complete/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


# ===========================================================================
# Phase 8.4 — Progress Calculation
# ===========================================================================

class SessionProgressTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("prog_user", "prog@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session_with_completed_survey(self.user)

    def test_progress_zero_without_plan(self):
        res = self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["total_modules"], 0)
        self.assertEqual(res.data["progress_percentage"], 0.0)

    def test_progress_reflects_db_state(self):
        plan = LearningPlan.objects.create(
            session=self.session, title="P", description="",
            total_modules=2, estimated_hours=2.0,
        )
        mod1 = LearningModule.objects.create(plan=plan, title="M1", order=1, estimated_minutes=30, is_completed=True)
        mod2 = LearningModule.objects.create(plan=plan, title="M2", order=2, estimated_minutes=30)
        lesson1 = _make_lesson(mod1, is_completed=True)
        lesson2 = _make_lesson(mod2, is_completed=False)

        res = self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["total_modules"], 2)
        self.assertEqual(res.data["total_lessons"], 2)
        self.assertEqual(res.data["completed_lessons"], 1)
        self.assertEqual(res.data["progress_percentage"], 50.0)

    def test_progress_includes_modules_whose_lessons_are_not_generated(self):
        plan = LearningPlan.objects.create(session=self.session, title="P", total_modules=2)
        module = LearningModule.objects.create(plan=plan, title="M1", is_completed=True)
        LearningModule.objects.create(plan=plan, title="M2")
        _make_lesson(module, is_completed=True)
        res = self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        self.assertEqual(res.data["total_lessons"], 1)
        self.assertEqual(res.data["progress_percentage"], 50.0)

    def test_progress_100_when_all_complete(self):
        plan = LearningPlan.objects.create(
            session=self.session, title="P", description="",
            total_modules=1, estimated_hours=1.0,
        )
        mod = LearningModule.objects.create(plan=plan, title="M", order=1, estimated_minutes=20, is_completed=True)
        _make_lesson(mod, is_completed=True)

        res = self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        self.assertEqual(res.data["progress_percentage"], 100.0)

    def test_progress_enforces_ownership(self):
        other = _create_user("other_prog", "other_prog@test.com")
        other_session = _make_session_with_completed_survey(other)
        res = self.client.get(f"/api/learning-sessions/{other_session.id}/progress/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_progress_survives_browser_refresh(self):
        """Progress comes from DB — re-fetching returns same values."""
        plan = LearningPlan.objects.create(
            session=self.session, title="P", description="",
            total_modules=1, estimated_hours=1.0,
        )
        mod = LearningModule.objects.create(plan=plan, title="M", order=1, estimated_minutes=20)
        lesson = _make_lesson(mod)
        lesson.is_completed = True
        lesson.save()

        # First fetch
        r1 = self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        # Second fetch (simulating refresh)
        r2 = self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        self.assertEqual(r1.data["completed_lessons"], r2.data["completed_lessons"])
        self.assertEqual(r1.data["progress_percentage"], r2.data["progress_percentage"])


# ===========================================================================
# Phase 8.5 — Session status lifecycle
# ===========================================================================

class SessionStatusLifecycleTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("status_user", "status@test.com")
        self.client.force_authenticate(user=self.user)

    def test_session_moves_to_in_progress_after_survey(self):
        res = self.client.post(
            "/api/learning-sessions/",
            {"topic": "Django", "objective": "Learn"},
            format="json",
        )
        session_id = res.data["id"]
        questions = res.data["survey"]["questions"]

        answers = [
            {"question_id": q["id"], "selected_options": q["options"][:1] or [], "text_response": ""}
            for q in questions
        ]
        submit_res = self.client.post(
            f"/api/learning-sessions/{session_id}/survey/submit/",
            {"answers": answers},
            format="json",
        )
        self.assertEqual(submit_res.data["status"], LearningSession.Status.IN_PROGRESS)
