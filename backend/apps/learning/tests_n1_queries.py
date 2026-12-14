"""
Regression tests for N+1 query fixes in the production-hardening pass.

1. LearningSessionListCreateView must compute is_survey_completed via
   annotation, not 2 extra queries per session.
2. SessionProgressView must aggregate module/lesson counts in 2 queries
   total, not 1 + N (one lesson query per module).
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.test.utils import CaptureQueriesContext
from django.db import connection
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import (
    LearningSession, Survey, SurveyQuestion, SurveyAnswer,
    LearningPlan, LearningModule, Lesson,
)

User = get_user_model()


def _make_session_with_survey(user, topic, answered=True):
    session = LearningSession.objects.create(user=user, topic=topic)
    survey = Survey.objects.create(session=session, topic=topic)
    q = SurveyQuestion.objects.create(
        survey=survey, question_key="prior_knowledge",
        question_text="How much do you know?",
        question_type=SurveyQuestion.QuestionType.SINGLE_CHOICE,
        options=["Beginner", "Intermediate"], order=0,
    )
    if answered:
        SurveyAnswer.objects.create(question=q, selected_options=["Beginner"])
    return session


class SessionListQueryCountTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="n1_user", email="n1@test.com", password="Password123!",
        )
        self.client.force_authenticate(user=self.user)

    def test_is_survey_completed_correct_for_mixed_sessions(self):
        completed = _make_session_with_survey(self.user, "Topic A", answered=True)
        pending = _make_session_with_survey(self.user, "Topic B", answered=False)
        no_survey = LearningSession.objects.create(user=self.user, topic="Topic C")

        res = self.client.get("/api/learning-sessions/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        by_id = {row["id"]: row for row in res.data["results"]}

        self.assertTrue(by_id[str(completed.id)]["is_survey_completed"])
        self.assertFalse(by_id[str(pending.id)]["is_survey_completed"])
        self.assertFalse(by_id[str(no_survey.id)]["is_survey_completed"])

    def test_session_list_query_count_does_not_scale_with_session_count(self):
        for i in range(5):
            _make_session_with_survey(self.user, f"Topic {i}", answered=(i % 2 == 0))

        with CaptureQueriesContext(connection) as small:
            self.client.get("/api/learning-sessions/")
        small_count = len(small.captured_queries)

        for i in range(5, 15):
            _make_session_with_survey(self.user, f"Topic {i}", answered=(i % 2 == 0))

        with CaptureQueriesContext(connection) as large:
            self.client.get("/api/learning-sessions/")
        large_count = len(large.captured_queries)

        # Previously: 2 extra queries per session (N+1). With the fix, the
        # query count must stay flat regardless of how many sessions exist.
        self.assertEqual(small_count, large_count)


class SessionProgressQueryCountTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="n1_progress_user", email="n1_progress@test.com", password="Password123!",
        )
        self.client.force_authenticate(user=self.user)
        self.session = LearningSession.objects.create(user=self.user, topic="Topic")
        self.plan = LearningPlan.objects.create(
            session=self.session, title="Plan", description="",
            total_modules=3, estimated_hours=1.0,
        )

    def _add_module_with_lessons(self, order, n_lessons=2, n_completed=1):
        module = LearningModule.objects.create(
            plan=self.plan, title=f"Module {order}", order=order, estimated_minutes=30,
        )
        for i in range(n_lessons):
            Lesson.objects.create(
                module=module, title=f"Lesson {i}",
                content_markdown="content", order=i,
                is_completed=(i < n_completed),
            )
        return module

    def test_progress_query_count_does_not_scale_with_module_count(self):
        self._add_module_with_lessons(1)

        with CaptureQueriesContext(connection) as small:
            self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        small_count = len(small.captured_queries)

        for order in range(2, 8):
            self._add_module_with_lessons(order)

        with CaptureQueriesContext(connection) as large:
            self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        large_count = len(large.captured_queries)

        # Previously: 1 lesson query per module (1 + N). With the fix, the
        # query count must stay flat regardless of how many modules exist.
        self.assertEqual(small_count, large_count)

    def test_progress_counts_still_correct(self):
        self._add_module_with_lessons(1, n_lessons=2, n_completed=1)
        completed_module = self._add_module_with_lessons(2, n_lessons=3, n_completed=3)
        completed_module.is_completed = True
        completed_module.save(update_fields=["is_completed"])

        res = self.client.get(f"/api/learning-sessions/{self.session.id}/progress/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["total_modules"], 2)
        self.assertEqual(res.data["total_lessons"], 5)
        self.assertEqual(res.data["completed_lessons"], 4)
        self.assertEqual(res.data["progress_percentage"], 50.0)
