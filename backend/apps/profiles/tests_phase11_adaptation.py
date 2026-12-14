"""
Phase 11: Learner Profile Adaptation from Feedback — regression tests.

Covers:
1.  Feedback can trigger a supported difficulty change
2.  TOO_HARD lowers difficulty when supported
3.  TOO_EASY increases difficulty when supported
4.  JUST_RIGHT does not cause unnecessary changes
5.  Repeated quiz failures can influence difficulty
6.  Repeated strong quiz performance can influence difficulty
7.  wants_more_examples maps only to an existing supported preference
8.  No history record is created when nothing changes
9.  Every actual profile change creates exactly one history record
10. History contains old value, new value, source, evidence/reason
11. Adaptation is isolated between users
12. Repeated identical feedback does not endlessly create duplicate history
13. Existing feedback API behavior remains intact
"""
import uuid

from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import (
    LearningSession, LearningPlan, LearningModule, LearningFeedback, Quiz, QuizAttempt,
)
from apps.profiles.models import LearnerProfile, LearnerPreferenceHistory
from apps.profiles.services.feedback_analyzer import analyze_and_adapt

User = get_user_model()


def make_session(user, topic="Test Topic"):
    return LearningSession.objects.create(user=user, topic=topic)


def make_feedback(user, session, difficulty=LearningFeedback.DifficultyChoices.JUST_RIGHT, **kwargs):
    return LearningFeedback.objects.create(
        session=session,
        user=user,
        rating=kwargs.pop("rating", 4),
        difficulty_rating=difficulty,
        **kwargs,
    )


def make_attempt(user, quiz, score, total):
    return QuizAttempt.objects.create(
        quiz=quiz,
        user=user,
        score=score,
        total_questions=total,
        correct_answers=score,
        passed=(score / total) >= QuizAttempt.PASS_THRESHOLD if total else False,
    )


def make_quiz(user):
    session = make_session(user, topic="Quiz Topic")
    plan = None
    from apps.learning.models import LearningPlan, LearningModule
    plan = LearningPlan.objects.create(session=session, title="P", total_modules=1)
    module = LearningModule.objects.create(plan=plan, title="M", order=0)
    quiz = Quiz.objects.create(module=module)
    return quiz


class FeedbackAnalyzerDifficultyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="adapter", email="adapter@example.com", password="Password123!"
        )
        self.profile, _ = LearnerProfile.objects.get_or_create(user=self.user)

    def test_single_too_hard_feedback_does_not_change(self):
        """One weak signal must not change the profile."""
        session = make_session(self.user)
        make_feedback(self.user, session, LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user, session=session)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)

    def test_repeated_too_hard_lowers_difficulty(self):
        """Test 2: TOO_HARD lowers difficulty when supported."""
        self.profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile.save()
        for i in range(2):
            session = make_session(self.user, topic=f"T{i}")
            make_feedback(self.user, session, LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )

    def test_repeated_too_easy_raises_difficulty(self):
        """Test 3: TOO_EASY increases difficulty when supported."""
        for i in range(2):
            session = make_session(self.user, topic=f"T{i}")
            make_feedback(self.user, session, LearningFeedback.DifficultyChoices.TOO_EASY)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        )

    def test_just_right_does_not_change_difficulty(self):
        """Test 4: JUST_RIGHT does not cause unnecessary changes."""
        for i in range(3):
            session = make_session(self.user, topic=f"T{i}")
            make_feedback(self.user, session, LearningFeedback.DifficultyChoices.JUST_RIGHT)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)

    def test_conflicting_feedback_does_not_change(self):
        """Mixed TOO_HARD/TOO_EASY evidence is inconclusive."""
        self.profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile.save()
        s1 = make_session(self.user, topic="A")
        make_feedback(self.user, s1, LearningFeedback.DifficultyChoices.TOO_HARD)
        s2 = make_session(self.user, topic="B")
        make_feedback(self.user, s2, LearningFeedback.DifficultyChoices.TOO_EASY)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)

    def test_difficulty_change_respects_boundary(self):
        """No change (and no history) when already at BEGINNER and lowering."""
        for i in range(2):
            session = make_session(self.user, topic=f"T{i}")
            make_feedback(self.user, session, LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)


class FeedbackAnalyzerQuizTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="quizzer", email="quizzer@example.com", password="Password123!"
        )
        self.profile, _ = LearnerProfile.objects.get_or_create(user=self.user)
        self.profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile.save()
        self.quiz = make_quiz(self.user)

    def test_repeated_quiz_failures_lower_difficulty(self):
        """Test 5: repeated quiz failures can influence difficulty."""
        for _ in range(3):
            make_attempt(self.user, self.quiz, score=1, total=10)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )

    def test_repeated_strong_quiz_performance_raises_difficulty(self):
        """Test 6: repeated strong quiz performance can influence difficulty."""
        for _ in range(3):
            make_attempt(self.user, self.quiz, score=10, total=10)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.ADVANCED,
        )

    def test_few_quiz_attempts_do_not_change_difficulty(self):
        """Below the attempt threshold, quiz evidence alone is insufficient."""
        make_attempt(self.user, self.quiz, score=0, total=10)
        make_attempt(self.user, self.quiz, score=0, total=10)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)

    def test_middling_quiz_performance_does_not_change(self):
        make_attempt(self.user, self.quiz, score=6, total=10)
        make_attempt(self.user, self.quiz, score=6, total=10)
        make_attempt(self.user, self.quiz, score=6, total=10)
        analyze_and_adapt(self.user)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        )


class FeedbackAnalyzerStyleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="styler", email="styler@example.com", password="Password123!"
        )
        self.profile, _ = LearnerProfile.objects.get_or_create(user=self.user)

    def test_wants_more_examples_maps_to_code_first(self):
        """Test 7: wants_more_examples maps only to an existing preference."""
        session = make_session(self.user)
        make_feedback(self.user, session, wants_more_examples=True)
        analyze_and_adapt(self.user, session=session)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.explanation_style,
            LearnerProfile.ExplanationStyle.CODE_FIRST,
        )
        record = LearnerPreferenceHistory.objects.get()
        self.assertEqual(record.preference_key, "explanation_style")
        self.assertEqual(
            record.new_value, LearnerProfile.ExplanationStyle.CODE_FIRST
        )

    def test_wants_more_practical_maps_to_code_first(self):
        session = make_session(self.user)
        make_feedback(self.user, session, wants_more_practical=True)
        analyze_and_adapt(self.user, session=session)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.explanation_style,
            LearnerProfile.ExplanationStyle.CODE_FIRST,
        )

    def test_no_style_change_when_already_code_first(self):
        self.profile.explanation_style = LearnerProfile.ExplanationStyle.CODE_FIRST
        self.profile.save()
        session = make_session(self.user)
        make_feedback(self.user, session, wants_more_examples=True)
        analyze_and_adapt(self.user, session=session)
        self.profile.refresh_from_db()
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)

    def test_style_flags_alone_do_not_change_difficulty(self):
        session = make_session(self.user)
        make_feedback(self.user, session, wants_more_examples=True)
        analyze_and_adapt(self.user, session=session)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )


class HistoryAuditTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="auditor", email="auditor@example.com", password="Password123!"
        )
        self.profile, _ = LearnerProfile.objects.get_or_create(user=self.user)
        self.profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile.save()

    def test_no_history_when_nothing_changes(self):
        """Test 8: no history record is created when nothing changes."""
        session = make_session(self.user)
        make_feedback(self.user, session, LearningFeedback.DifficultyChoices.JUST_RIGHT)
        analyze_and_adapt(self.user, session=session)
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)

    def test_each_change_creates_exactly_one_history_record(self):
        """Test 9: every actual profile change creates exactly one record."""
        s1 = make_session(self.user, topic="A")
        make_feedback(self.user, s1, LearningFeedback.DifficultyChoices.TOO_HARD)
        make_feedback(self.user, make_session(self.user, "A2"),
                      LearningFeedback.DifficultyChoices.TOO_HARD)
        created = analyze_and_adapt(self.user, session=s1)
        self.assertEqual(len(created), 1)
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 1)

        # Second adaptation round: difficulty now BEGINNER, still TOO_HARD
        # evidence → boundary reached → no further change, no new record.
        s2 = make_session(self.user, topic="B")
        make_feedback(self.user, s2, LearningFeedback.DifficultyChoices.TOO_HARD)
        created = analyze_and_adapt(self.user, session=s2)
        self.assertEqual(len(created), 0)
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 1)

    def test_history_contains_old_new_source_reason(self):
        """Test 10: history contains old value, new value, source, reason."""
        session = make_session(self.user)
        make_feedback(self.user, session, LearningFeedback.DifficultyChoices.TOO_HARD)
        make_feedback(self.user, make_session(self.user, "B"),
                      LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user, session=session)
        record = LearnerPreferenceHistory.objects.get()
        self.assertEqual(record.preference_key, "preferred_difficulty")
        self.assertEqual(
            record.old_value, LearnerProfile.PreferredDifficulty.INTERMEDIATE
        )
        self.assertEqual(
            record.new_value, LearnerProfile.PreferredDifficulty.BEGINNER
        )
        self.assertEqual(record.source, LearnerPreferenceHistory.Source.FEEDBACK)
        self.assertEqual(record.session, session)
        self.assertTrue(record.reason)
        self.assertIsNotNone(record.created_at)

    def test_history_is_append_only_and_newest_first(self):
        # First round: INTERMEDIATE -> BEGINNER (TOO_HARD feedback evidence)
        s1 = make_session(self.user, topic="A")
        make_feedback(self.user, s1, LearningFeedback.DifficultyChoices.TOO_HARD)
        make_feedback(self.user, make_session(self.user, "B"),
                      LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user, session=s1)
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 1)
        # Second round: BEGINNER -> INTERMEDIATE via strong quiz performance.
        # (Further TOO_EASY feedback would conflict with the earlier TOO_HARD
        # evidence, so quiz evidence — a separate source — drives this change.)
        self.profile.refresh_from_db()
        quiz = make_quiz(self.user)
        for _ in range(3):
            make_attempt(self.user, quiz, score=10, total=10)
        analyze_and_adapt(self.user)
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 2)
        values = list(
            LearnerPreferenceHistory.objects.order_by("-created_at")
            .values_list("new_value", "source")
        )
        self.assertEqual(
            values[0],
            (LearnerProfile.PreferredDifficulty.INTERMEDIATE, "QUIZ_PERFORMANCE"),
        )
        self.assertEqual(
            values[1], (LearnerProfile.PreferredDifficulty.BEGINNER, "FEEDBACK")
        )


class AdaptationIsolationTests(TestCase):
    """Test 11: adaptation is isolated between users."""

    def setUp(self):
        self.user_a = User.objects.create_user(
            username="user_a", email="a@example.com", password="Password123!"
        )
        self.user_b = User.objects.create_user(
            username="user_b", email="b@example.com", password="Password123!"
        )
        self.profile_a, _ = LearnerProfile.objects.get_or_create(user=self.user_a)
        self.profile_a.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile_a.save()
        self.profile_b, _ = LearnerProfile.objects.get_or_create(user=self.user_b)
        self.profile_b.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile_b.save()

    def test_user_a_feedback_does_not_affect_user_b(self):
        for i in range(2):
            session = make_session(self.user_a, topic=f"A{i}")
            make_feedback(self.user_a, session, LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user_a)
        self.profile_a.refresh_from_db()
        self.profile_b.refresh_from_db()
        self.assertEqual(
            self.profile_a.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )
        self.assertEqual(
            self.profile_b.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 1)
        self.assertEqual(
            LearnerPreferenceHistory.objects.get().user, self.user_a
        )

    def test_quiz_attempts_isolated_between_users(self):
        quiz = make_quiz(self.user_a)
        for _ in range(3):
            make_attempt(self.user_a, quiz, score=10, total=10)
        analyze_and_adapt(self.user_b)  # user_b has no attempts
        self.profile_b.refresh_from_db()
        self.assertEqual(
            self.profile_b.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)


class RepeatedFeedbackIdempotencyTests(TestCase):
    """Test 12: repeated identical feedback does not duplicate history."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="repeater", email="rep@example.com", password="Password123!"
        )
        self.profile, _ = LearnerProfile.objects.get_or_create(user=self.user)
        self.profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile.save()

    def test_repeated_analysis_does_not_duplicate_history(self):
        session = make_session(self.user)
        make_feedback(self.user, session, LearningFeedback.DifficultyChoices.TOO_HARD)
        make_feedback(self.user, make_session(self.user, "B"),
                      LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user, session=session)
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 1)
        # Run again with the same evidence — no new change, no new record
        analyze_and_adapt(self.user, session=session)
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 1)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )


class FeedbackAPIIntegrationTests(TestCase):
    """Tests 13/14: existing feedback behavior remains intact + adaptation hooks in."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="integrator", email="int@example.com", password="Password123!"
        )
        self.client.force_authenticate(user=self.user)
        self.profile, _ = LearnerProfile.objects.get_or_create(user=self.user)
        self.profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
        self.profile.save()
        self.session = make_session(self.user)
        self.session.status = LearningSession.Status.IN_PROGRESS
        self.session.save()
        plan = LearningPlan.objects.create(session=self.session, title="Test plan", total_modules=1)
        LearningModule.objects.create(plan=plan, title="Test module", is_completed=True)
        self.feedback_url = f"/api/learning-sessions/{self.session.id}/feedback/"
        self.history_url = "/api/profile/preference-history/"

    def test_post_feedback_triggers_adaptation(self):
        # Pre-seed one prior TOO_HARD feedback so this submission completes the threshold
        make_feedback(self.user, make_session(self.user, "prior"),
                      LearningFeedback.DifficultyChoices.TOO_HARD)
        response = self.client.post(
            self.feedback_url,
            {
                "rating": 3,
                "difficulty_rating": "TOO_HARD",
                "clarity_rating": 3,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.BEGINNER,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 1)

    def test_post_feedback_without_adaptation_evidence_unchanged(self):
        response = self.client.post(
            self.feedback_url,
            {"rating": 5, "difficulty_rating": "JUST_RIGHT", "clarity_rating": 5},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.preferred_difficulty,
            LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        )
        self.assertEqual(LearnerPreferenceHistory.objects.count(), 0)

    def test_duplicate_feedback_still_rejected(self):
        self.client.post(
            self.feedback_url,
            {"rating": 4, "difficulty_rating": "JUST_RIGHT"},
            format="json",
        )
        response = self.client.post(
            self.feedback_url,
            {"rating": 4, "difficulty_rating": "JUST_RIGHT"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_feedback_still_works(self):
        self.client.post(
            self.feedback_url,
            {"rating": 4, "difficulty_rating": "JUST_RIGHT"},
            format="json",
        )
        response = self.client.patch(
            self.feedback_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["rating"], 5)

    def test_session_marked_completed_on_feedback(self):
        response = self.client.post(
            self.feedback_url,
            {"rating": 4, "difficulty_rating": "JUST_RIGHT"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, LearningSession.Status.COMPLETED)

    def test_preference_history_endpoint_requires_auth(self):
        client = APIClient()
        response = client.get(self.history_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_preference_history_endpoint_returns_own_records_newest_first(self):
        make_feedback(self.user, make_session(self.user, "A"),
                      LearningFeedback.DifficultyChoices.TOO_HARD)
        make_feedback(self.user, make_session(self.user, "B"),
                      LearningFeedback.DifficultyChoices.TOO_HARD)
        analyze_and_adapt(self.user)
        response = self.client.get(self.history_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        record = response.data[0]
        self.assertEqual(record["preference_key"], "preferred_difficulty")
        self.assertEqual(record["source"], "FEEDBACK")
        self.assertEqual(record["old_value"], "INTERMEDIATE")
        self.assertEqual(record["new_value"], "BEGINNER")
        self.assertTrue(record["reason"])

    def test_preference_history_isolated_between_users(self):
        other = User.objects.create_user(
            username="other_hist", email="oh@example.com", password="Password123!"
        )
        LearnerPreferenceHistory.objects.create(
            user=other,
            preference_key="preferred_difficulty",
            old_value="BEGINNER",
            new_value="INTERMEDIATE",
            source=LearnerPreferenceHistory.Source.SURVEY,
            reason="Survey answer",
        )
        response = self.client.get(self.history_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)
