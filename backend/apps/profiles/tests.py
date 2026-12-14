import json
from unittest.mock import patch

from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.profiles.models import LearnerProfile
from apps.learning.models import LearningModule, LearningPlan, LearningSession, Lesson

User = get_user_model()


class StudyDeskTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username="desk", email="desk@example.test")
        self.other = User.objects.create_user(username="other", email="other@example.test")
        self.client.force_authenticate(self.user)

    def make_course(self, user):
        session = LearningSession.objects.create(user=user, topic="Indexing", status=LearningSession.Status.IN_PROGRESS)
        plan = LearningPlan.objects.create(session=session, title="Indexing")
        completed = LearningModule.objects.create(plan=plan, title="Indexes", order=1, is_completed=True)
        Lesson.objects.create(module=completed, title="First lesson", is_completed=True)
        current = LearningModule.objects.create(plan=plan, title="Composite indexes", order=2)
        Lesson.objects.create(module=current, title="Column order")
        return session

    def test_progress_shows_only_the_authenticated_learners_next_lesson(self):
        session = self.make_course(self.user)
        self.make_course(self.other)
        current = self.client.get("/api/profile/progress/").json()["current"]
        self.assertEqual(current["session_id"], str(session.id))
        self.assertEqual(current["lesson_title"], "Column order")
        self.assertEqual((current["completed_modules"], current["total_modules"]), (1, 2))

    @patch("apps.profiles.views.call_groq_json", return_value={"summary": "You have completed one lesson."})
    def test_summary_sends_only_own_learning_evidence(self, generate):
        self.make_course(self.user)
        self.make_course(self.other)
        response = self.client.post("/api/profile/study-summary/")
        self.assertEqual(response.data["summary"], "You have completed one lesson.")
        messages = generate.call_args.args[0]
        evidence = json.loads(messages[1]["content"])
        self.assertEqual(evidence["completed_lessons"], 1)
        self.assertIsNone(evidence["earliest_recorded_self_assessment"])
        self.assertNotIn(self.user.email, messages[1]["content"])

    @patch("apps.profiles.views.call_groq_json")
    def test_summary_without_activity_skips_provider(self, generate):
        self.assertIsNone(self.client.post("/api/profile/study-summary/").data["summary"])
        generate.assert_not_called()

    def test_account_edits_affect_only_the_authenticated_user(self):
        response = self.client.patch("/api/auth/me/", {"first_name": "Sam", "username": "sam"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.username), ("Sam", "sam"))
        self.assertEqual(self.other.username, "other")
        duplicate = self.client.patch("/api/auth/me/", {"email": self.other.email}, format="json")
        self.assertEqual(duplicate.status_code, 400)


class LearnerProfileTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="Password123!"
        )
        self.client.force_authenticate(user=self.user)
        self.profile_url = "/api/profile/learner/"

    def test_get_learner_profile(self):
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "testuser")
        self.assertEqual(response.data["knowledge_level"], "BEGINNER")
        self.assertEqual(response.data["career_stage"], "EARLY_STUDENT")

    def test_update_learner_profile(self):
        update_payload = {
            "career_stage": "FINAL_YEAR",
            "knowledge_level": "INTERMEDIATE",
            "preferred_difficulty": "ADVANCED",
            "explanation_style": "CODE_FIRST",
            "learning_goal": "Prepare for software engineering interviews",
        }
        response = self.client.patch(self.profile_url, update_payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["career_stage"], "FINAL_YEAR")
        self.assertEqual(response.data["knowledge_level"], "INTERMEDIATE")
        self.assertEqual(response.data["preferred_difficulty"], "ADVANCED")
        self.assertEqual(response.data["explanation_style"], "CODE_FIRST")
        self.assertEqual(response.data["learning_goal"], "Prepare for software engineering interviews")

        # Verify DB update
        profile = LearnerProfile.objects.get(user=self.user)
        self.assertEqual(profile.explanation_style, "CODE_FIRST")
