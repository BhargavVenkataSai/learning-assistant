"""
Phase 10 tests: LearningFeedback creation, persistence, retrieval, update,
duplicate handling, validation, ownership, and session completion on submit.

No AI or external API calls.
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import LearningSession, LearningPlan, LearningModule, Survey, SurveyQuestion, SurveyAnswer, LearningFeedback

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _create_user(username, email):
    return User.objects.create_user(username=username, email=email, password="Pass123!")


def _make_in_progress_session(user, topic="Python"):
    session = LearningSession.objects.create(
        user=user, topic=topic,
        status=LearningSession.Status.IN_PROGRESS,
    )
    survey = Survey.objects.create(session=session, topic=topic)
    q = SurveyQuestion.objects.create(
        survey=survey, question_key="prior_knowledge",
        question_text="How much do you know?",
        question_type=SurveyQuestion.QuestionType.SINGLE_CHOICE,
        options=["Beginner"], order=0,
    )
    SurveyAnswer.objects.create(question=q, selected_options=["Beginner"])
    plan = LearningPlan.objects.create(session=session, title=topic, total_modules=1)
    LearningModule.objects.create(plan=plan, title=topic, is_completed=True)
    return session


def _valid_feedback_payload():
    return {
        "rating": 4,
        "clarity_rating": 4,
        "difficulty_rating": "JUST_RIGHT",
        "wants_more_examples": True,
        "wants_more_diagrams": False,
        "wants_more_practical": False,
        "too_much_theory": False,
        "wants_simpler_explanations": False,
        "free_text_feedback": "Loved the practical examples.",
    }


# ===========================================================================
# Phase 10.1/10.2 — Feedback model and API
# ===========================================================================

class FeedbackCreationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("fb_user", "fb@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_in_progress_session(self.user)

    def test_submit_feedback_creates_record(self):
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(LearningFeedback.objects.filter(session=self.session).exists())

    def test_submit_feedback_persists_all_fields(self):
        payload = _valid_feedback_payload()
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            payload,
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        feedback = LearningFeedback.objects.get(session=self.session)
        self.assertEqual(feedback.rating, 4)
        self.assertEqual(feedback.clarity_rating, 4)
        self.assertEqual(feedback.difficulty_rating, "JUST_RIGHT")
        self.assertTrue(feedback.wants_more_examples)
        self.assertFalse(feedback.wants_more_diagrams)
        self.assertEqual(feedback.free_text_feedback, "Loved the practical examples.")

    def test_submit_feedback_returns_correct_fields(self):
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        self.assertIn("rating", res.data)
        self.assertIn("difficulty_rating", res.data)
        self.assertIn("free_text_feedback", res.data)
        self.assertIn("created_at", res.data)


# ===========================================================================
# Phase 10.6 — Session completion on feedback submit
# ===========================================================================

class FeedbackSessionCompletionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("comp_user", "comp@test.com")
        self.client.force_authenticate(user=self.user)

    def test_feedback_requires_a_plan_and_all_modules_complete(self):
        session = _make_in_progress_session(self.user)
        url = f"/api/learning-sessions/{session.id}/feedback/"
        session.plan.modules.update(is_completed=False)
        self.assertEqual(self.client.post(url, _valid_feedback_payload(), format="json").status_code, 409)
        session.plan.delete()
        self.assertEqual(self.client.post(url, _valid_feedback_payload(), format="json").status_code, 409)
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.IN_PROGRESS)

    def test_feedback_marks_session_completed(self):
        session = _make_in_progress_session(self.user)
        self.assertEqual(session.status, LearningSession.Status.IN_PROGRESS)

        self.client.post(
            f"/api/learning-sessions/{session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )

        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.COMPLETED)

    def test_feedback_sets_completed_at(self):
        session = _make_in_progress_session(self.user)
        self.assertIsNone(session.completed_at)

        self.client.post(
            f"/api/learning-sessions/{session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )

        session.refresh_from_db()
        self.assertIsNotNone(session.completed_at)

    def test_feedback_on_already_completed_session_also_allowed(self):
        """Completed sessions can still receive feedback (e.g. delayed submission)."""
        session = _make_in_progress_session(self.user)
        session.status = LearningSession.Status.COMPLETED
        session.save()

        res = self.client.post(
            f"/api/learning-sessions/{session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_feedback_blocked_for_survey_pending_session(self):
        session = LearningSession.objects.create(
            user=self.user, topic="T",
            status=LearningSession.Status.SURVEY_PENDING,
        )
        res = self.client.post(
            f"/api/learning-sessions/{session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)


# ===========================================================================
# Feedback retrieval
# ===========================================================================

class FeedbackRetrievalTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("fbget_user", "fbget@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_in_progress_session(self.user)

    def test_get_feedback_404_before_submission(self):
        res = self.client.get(f"/api/learning-sessions/{self.session.id}/feedback/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_feedback_returns_after_submission(self):
        self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        res = self.client.get(f"/api/learning-sessions/{self.session.id}/feedback/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["rating"], 4)

    def test_get_feedback_survives_re_login(self):
        """Feedback persists in DB — simulated by new client instance."""
        self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        # New client (simulates new session / re-login)
        new_client = APIClient()
        new_client.force_authenticate(user=self.user)
        res = new_client.get(f"/api/learning-sessions/{self.session.id}/feedback/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["free_text_feedback"], "Loved the practical examples.")


# ===========================================================================
# Feedback update (PATCH)
# ===========================================================================

class FeedbackUpdateTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("fbpatch_user", "fbpatch@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_in_progress_session(self.user)
        # Submit initial feedback
        self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )

    def test_patch_feedback_updates_fields(self):
        res = self.client.patch(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            {"rating": 5, "free_text_feedback": "Even better on reflection."},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["rating"], 5)
        self.assertEqual(res.data["free_text_feedback"], "Even better on reflection.")

        feedback = LearningFeedback.objects.get(session=self.session)
        self.assertEqual(feedback.rating, 5)

    def test_patch_feedback_404_if_no_feedback_yet(self):
        other_session = _make_in_progress_session(self.user, topic="Other")
        res = self.client.patch(
            f"/api/learning-sessions/{other_session.id}/feedback/",
            {"rating": 3},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_patch_partial_update_leaves_other_fields_unchanged(self):
        """PATCH updates only the specified fields."""
        res = self.client.patch(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            {"rating": 2},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        # clarity_rating should remain from initial submission
        self.assertEqual(res.data["clarity_rating"], 4)


# ===========================================================================
# Duplicate submission handling
# ===========================================================================

class FeedbackDuplicateTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("fbdup_user", "fbdup@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_in_progress_session(self.user)

    def test_second_post_returns_400(self):
        self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already exists", res.data["detail"])

    def test_only_one_feedback_row_in_db(self):
        self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        count = LearningFeedback.objects.filter(session=self.session).count()
        self.assertEqual(count, 1)


# ===========================================================================
# Validation
# ===========================================================================

class FeedbackValidationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("fbval_user", "fbval@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_in_progress_session(self.user)

    def test_rating_out_of_range_rejected(self):
        payload = _valid_feedback_payload()
        payload["rating"] = 6
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            payload,
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rating_zero_rejected(self):
        payload = _valid_feedback_payload()
        payload["rating"] = 0
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            payload,
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_clarity_rating_out_of_range_rejected(self):
        payload = _valid_feedback_payload()
        payload["clarity_rating"] = 0
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            payload,
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_difficulty_choice_rejected(self):
        payload = _valid_feedback_payload()
        payload["difficulty_rating"] = "INVALID_CHOICE"
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            payload,
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_rating_rejected(self):
        payload = _valid_feedback_payload()
        del payload["rating"]
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            payload,
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_free_text_optional(self):
        """free_text_feedback is optional — blank is accepted."""
        payload = _valid_feedback_payload()
        payload["free_text_feedback"] = ""
        res = self.client.post(
            f"/api/learning-sessions/{self.session.id}/feedback/",
            payload,
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)


# ===========================================================================
# Ownership
# ===========================================================================

class FeedbackOwnershipTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = _create_user("fbown_user", "fbown@test.com")
        self.other_user = _create_user("fbown_other", "fbownother@test.com")
        self.client.force_authenticate(user=self.user)
        self.session = _make_in_progress_session(self.user)
        self.other_session = _make_in_progress_session(self.other_user)

    def test_cannot_get_other_users_feedback(self):
        LearningFeedback.objects.create(
            session=self.other_session,
            user=self.other_user,
            rating=3,
            clarity_rating=3,
            difficulty_rating="JUST_RIGHT",
        )
        res = self.client.get(f"/api/learning-sessions/{self.other_session.id}/feedback/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_post_feedback_to_other_users_session(self):
        res = self.client.post(
            f"/api/learning-sessions/{self.other_session.id}/feedback/",
            _valid_feedback_payload(),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_patch_other_users_feedback(self):
        LearningFeedback.objects.create(
            session=self.other_session,
            user=self.other_user,
            rating=3,
            clarity_rating=3,
            difficulty_rating="JUST_RIGHT",
        )
        res = self.client.patch(
            f"/api/learning-sessions/{self.other_session.id}/feedback/",
            {"rating": 1},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
