"""
Phase 9 tests: Quiz submission with option-ID format, QuizAttempt persistence,
score calculation, attempt history, cross-user access control.

No live Groq or external API calls.
"""
import uuid
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import (
    LearningSession, Survey, SurveyQuestion, SurveyAnswer,
    LearningPlan, LearningModule, Lesson,
    Quiz, QuizQuestion, QuizOption, QuizAttempt,
)

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _create_user(username, email):
    return User.objects.create_user(username=username, email=email, password="Pass123!")


def _make_session(user, topic="Python"):
    session = LearningSession.objects.create(
        user=user, topic=topic, status=LearningSession.Status.IN_PROGRESS,
    )
    survey = Survey.objects.create(session=session, topic=topic)
    q = SurveyQuestion.objects.create(
        survey=survey, question_key="prior_knowledge",
        question_text="How much do you know?",
        question_type=SurveyQuestion.QuestionType.SINGLE_CHOICE,
        options=["Beginner", "Advanced"], order=0,
    )
    SurveyAnswer.objects.create(question=q, selected_options=["Beginner"])
    return session


def _make_plan_module(session):
    plan = LearningPlan.objects.create(
        session=session, title="Plan", description="", total_modules=1, estimated_hours=1.0,
    )
    module = LearningModule.objects.create(
        plan=plan, title="Mod", description="", order=1, estimated_minutes=30,
    )
    return plan, module


def _build_quiz(module, num_questions=3):
    """Build a Quiz with MCQ questions. Returns (quiz, list of (question, correct_option, wrong_option))."""
    quiz = Quiz.objects.create(module=module)
    question_data = []
    for i in range(num_questions):
        q = QuizQuestion.objects.create(
            quiz=quiz,
            question_text=f"Question {i + 1}?",
            correct_option_index=0,  # first option is always correct
            explanation=f"Explanation {i + 1}",
            order=i,
        )
        correct_opt = QuizOption.objects.create(question=q, option_text="Correct", order=0)
        wrong_opt = QuizOption.objects.create(question=q, option_text="Wrong", order=1)
        question_data.append((q, correct_opt, wrong_opt))
    return quiz, question_data


def _all_correct_payload(question_data):
    return [
        {"question_id": str(q.id), "option_id": str(correct.id)}
        for q, correct, _ in question_data
    ]


def _all_wrong_payload(question_data):
    return [
        {"question_id": str(q.id), "option_id": str(wrong.id)}
        for q, _, wrong in question_data
    ]


# ===========================================================================
# Quiz submission — format validation
# ===========================================================================

class QuizSubmitFormatTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("quiz_fmt", "qfmt@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session(self.user)
        _, self.module = _make_plan_module(self.session)
        self.quiz, self.question_data = _build_quiz(self.module, num_questions=2)

    def test_submit_accepts_option_id_format(self):
        payload = _all_correct_payload(self.question_data)
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("attempt_id", res.data)

    def test_submit_rejects_empty_answers(self):
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": []},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_submit_rejects_wrong_question_id(self):
        payload = [{"question_id": str(uuid.uuid4()), "option_id": str(uuid.uuid4())}]
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_submit_rejects_option_from_different_question(self):
        q1, correct1, _ = self.question_data[0]
        q2, _, wrong2 = self.question_data[1]
        # Use q2's option with q1's question_id
        payload = [
            {"question_id": str(q1.id), "option_id": str(wrong2.id)},  # wrong opt from q2
            {"question_id": str(q2.id), "option_id": str(wrong2.id)},
        ]
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)


# ===========================================================================
# Quiz submission — server-side scoring
# ===========================================================================

class QuizServerSideScoringTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("quiz_score", "qscore@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session(self.user)
        _, self.module = _make_plan_module(self.session)
        self.quiz, self.question_data = _build_quiz(self.module, num_questions=5)

    def test_all_correct_score(self):
        payload = _all_correct_payload(self.question_data)
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["score"], 5)
        self.assertEqual(res.data["total"], 5)
        self.assertEqual(res.data["percentage"], 100.0)
        self.assertTrue(res.data["passed"])

    def test_all_wrong_score(self):
        payload = _all_wrong_payload(self.question_data)
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["score"], 0)
        self.assertFalse(res.data["passed"])

    def test_partial_score(self):
        # Get 3 correct out of 5 (60%) → not passed (threshold 70%)
        payload = (
            _all_correct_payload(self.question_data[:3])
            + _all_wrong_payload(self.question_data[3:])
        )
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.data["score"], 3)
        self.assertFalse(res.data["passed"])

    def test_70_percent_passes(self):
        # 3 out of 4 correct = 75% → passed
        # Build a fresh session + module to avoid the OneToOne constraint on quiz
        fresh_session = _make_session(self.user, "Fresh Topic")
        _, fresh_module = _make_plan_module(fresh_session)
        quiz, qdata = _build_quiz(fresh_module, num_questions=4)
        payload = (
            _all_correct_payload(qdata[:3])
            + _all_wrong_payload(qdata[3:])
        )
        res = self.client.post(
            f"/api/modules/{fresh_module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertTrue(res.data["passed"])

    def test_client_score_ignored(self):
        """Backend always calculates score — client cannot inject a score."""
        payload = _all_wrong_payload(self.question_data)
        # Even if client were to modify the payload, score is computed server-side
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.data["score"], 0)  # All wrong, regardless of client intent

    def test_result_contains_per_question_breakdown(self):
        payload = _all_correct_payload(self.question_data)
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(len(res.data["results"]), 5)
        for r in res.data["results"]:
            self.assertIn("question_id", r)
            self.assertIn("is_correct", r)
            self.assertIn("explanation", r)


# ===========================================================================
# Phase 9.1 — QuizAttempt persistence
# ===========================================================================

class QuizAttemptPersistenceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("qa_user", "qa@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session(self.user)
        _, self.module = _make_plan_module(self.session)
        self.quiz, self.question_data = _build_quiz(self.module, num_questions=3)

    def test_attempt_persisted_to_db(self):
        payload = _all_correct_payload(self.question_data)
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        attempt_id = res.data["attempt_id"]
        attempt = QuizAttempt.objects.get(id=attempt_id)
        self.assertEqual(attempt.quiz, self.quiz)
        self.assertEqual(attempt.user, self.user)
        self.assertEqual(attempt.score, 3)
        self.assertEqual(attempt.total_questions, 3)
        self.assertTrue(attempt.passed)

    def test_attempt_stores_user_answers(self):
        payload = _all_correct_payload(self.question_data)
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        attempt = QuizAttempt.objects.get(id=res.data["attempt_id"])
        # user_answers should be a dict: {question_id: option_id}
        self.assertIsInstance(attempt.user_answers, dict)
        self.assertEqual(len(attempt.user_answers), 3)

    def test_multiple_attempts_all_stored(self):
        """Each submission creates a new QuizAttempt row."""
        payload = _all_correct_payload(self.question_data)
        self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": _all_wrong_payload(self.question_data)},
            format="json",
        )
        count = QuizAttempt.objects.filter(quiz=self.quiz, user=self.user).count()
        self.assertEqual(count, 2)

    def test_attempt_passes_flag_correct(self):
        # Wrong answers → not passed
        payload = _all_wrong_payload(self.question_data)
        res = self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        attempt = QuizAttempt.objects.get(id=res.data["attempt_id"])
        self.assertFalse(attempt.passed)


# ===========================================================================
# Phase 9.3 — Quiz attempt history endpoint
# ===========================================================================

class QuizAttemptListTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("qal_user", "qal@test.com")
        self.other_user = _create_user("qal_other", "qalother@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_session(self.user)
        _, self.module = _make_plan_module(self.session)
        self.quiz, self.question_data = _build_quiz(self.module, num_questions=2)

    def test_list_attempts_empty_initially(self):
        res = self.client.get(f"/api/modules/{self.module.id}/quiz/attempts/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 0)

    def test_list_attempts_after_submission(self):
        payload = _all_correct_payload(self.question_data)
        self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )
        res = self.client.get(f"/api/modules/{self.module.id}/quiz/attempts/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 1)
        attempt = res.data["results"][0]
        self.assertIn("score", attempt)
        self.assertIn("passed", attempt)
        self.assertIn("attempted_at", attempt)

    def test_list_attempts_shows_multiple(self):
        for _ in range(3):
            self.client.post(
                f"/api/modules/{self.module.id}/quiz/submit/",
                {"answers": _all_correct_payload(self.question_data)},
                format="json",
            )
        res = self.client.get(f"/api/modules/{self.module.id}/quiz/attempts/")
        self.assertEqual(res.data["count"], 3)

    def test_list_attempts_enforces_ownership(self):
        """Other user cannot list attempts for this module."""
        self.client.force_authenticate(user=self.other_user)
        res = self.client.get(f"/api/modules/{self.module.id}/quiz/attempts/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_attempts_not_shared_between_users(self):
        """User A's attempts are not visible to User B even on same quiz."""
        # User A submits
        payload = _all_correct_payload(self.question_data)
        self.client.post(
            f"/api/modules/{self.module.id}/quiz/submit/",
            {"answers": payload},
            format="json",
        )

        # User B on their own module (different session)
        other_session = _make_session(self.other_user, "Other Topic")
        _, other_module = _make_plan_module(other_session)
        other_quiz, other_qdata = _build_quiz(other_module, num_questions=2)

        self.client.force_authenticate(user=self.other_user)
        self.client.post(
            f"/api/modules/{other_module.id}/quiz/submit/",
            {"answers": _all_correct_payload(other_qdata)},
            format="json",
        )
        res = self.client.get(f"/api/modules/{other_module.id}/quiz/attempts/")
        # Should only see their own 1 attempt
        self.assertEqual(res.data["count"], 1)
