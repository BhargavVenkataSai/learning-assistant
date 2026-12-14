import uuid
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.learning.models import LearningSession, Survey, SurveyQuestion, SurveyAnswer

User = get_user_model()


class LearningSessionAndSurveyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user1 = User.objects.create_user(
            username="learner1",
            email="learner1@example.com",
            password="Password123!"
        )
        self.user2 = User.objects.create_user(
            username="learner2",
            email="learner2@example.com",
            password="Password123!"
        )
        self.client.force_authenticate(user=self.user1)

    def test_create_learning_session_auto_generates_survey(self):
        payload = {
            "topic": "Django REST Framework",
            "objective": "Become capable of building production-ready REST APIs",
        }
        response = self.client.post("/api/learning-sessions/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("id", response.data)
        self.assertEqual(response.data["topic"], "Django REST Framework")
        self.assertEqual(response.data["status"], "SURVEY_PENDING")
        self.assertIn("survey", response.data)

        # Verify DB records
        session_id = response.data["id"]
        session = LearningSession.objects.get(id=session_id)
        self.assertEqual(session.user, self.user1)
        self.assertTrue(hasattr(session, "survey"))
        self.assertGreater(session.survey.questions.count(), 0)

        # Verify diagnostic questions generated
        question_keys = list(session.survey.questions.values_list("question_key", flat=True))
        self.assertIn("prior_knowledge", question_keys)
        self.assertIn("preferred_difficulty", question_keys)
        self.assertIn("explanation_style", question_keys)

    def test_list_sessions_only_returns_current_user_sessions(self):
        # Create session for user1
        self.client.post("/api/learning-sessions/", {"topic": "Topic 1"}, format="json")
        self.client.post("/api/learning-sessions/", {"topic": "Topic 2"}, format="json")

        # Create session for user2 directly in DB
        LearningSession.objects.create(user=self.user2, topic="User 2 Secret Topic")

        # Request user1's sessions
        response = self.client.get("/api/learning-sessions/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        topics = [item["topic"] for item in response.data["results"]]
        self.assertIn("Topic 1", topics)
        self.assertIn("Topic 2", topics)
        self.assertNotIn("User 2 Secret Topic", topics)

    def test_prevent_user_access_to_other_users_session(self):
        # User 1 creates session
        res = self.client.post("/api/learning-sessions/", {"topic": "Private Topic"}, format="json")
        session_id = res.data["id"]

        # Switch to User 2
        self.client.force_authenticate(user=self.user2)

        # Attempt to retrieve User 1's session -> 404
        get_res = self.client.get(f"/api/learning-sessions/{session_id}/")
        self.assertEqual(get_res.status_code, status.HTTP_404_NOT_FOUND)

        # Attempt to retrieve User 1's survey -> 404
        survey_res = self.client.get(f"/api/learning-sessions/{session_id}/survey/")
        self.assertEqual(survey_res.status_code, status.HTTP_404_NOT_FOUND)

        # Attempt to submit survey to User 1's session -> 404
        submit_res = self.client.post(f"/api/learning-sessions/{session_id}/survey/submit/", {"answers": []}, format="json")
        self.assertEqual(submit_res.status_code, status.HTTP_404_NOT_FOUND)

    def test_survey_answer_submission_and_persistence(self):
        # 1. Create Session
        create_res = self.client.post(
            "/api/learning-sessions/",
            {"topic": "PostgreSQL Fundamentals", "objective": "Master indexing and schema design"},
            format="json"
        )
        session_id = create_res.data["id"]

        # 2. Fetch Survey Questions
        survey_res = self.client.get(f"/api/learning-sessions/{session_id}/survey/")
        self.assertEqual(survey_res.status_code, status.HTTP_200_OK)
        questions = survey_res.data["questions"]
        self.assertGreater(len(questions), 0)

        # 3. Formulate Answers
        answers_payload = []
        for q in questions:
            if q["question_type"] == "SINGLE_CHOICE":
                selected = [q["options"][0]] if q["options"] else ["Beginner"]
                answers_payload.append({
                    "question_id": q["id"],
                    "selected_options": selected,
                    "text_response": "",
                })
            elif q["question_type"] == "MULTI_CHOICE":
                selected = q["options"][:2] if len(q["options"]) >= 2 else q["options"]
                answers_payload.append({
                    "question_id": q["id"],
                    "selected_options": selected,
                    "text_response": "",
                })
            elif q["question_type"] == "TEXT":
                answers_payload.append({
                    "question_id": q["id"],
                    "selected_options": [],
                    "text_response": "Focus on B-Tree vs Hash indexes and query planning.",
                })

        # 4. Submit Answers
        submit_res = self.client.post(
            f"/api/learning-sessions/{session_id}/survey/submit/",
            {"answers": answers_payload},
            format="json"
        )
        self.assertEqual(submit_res.status_code, status.HTTP_200_OK)
        self.assertEqual(submit_res.data["status"], "IN_PROGRESS")
        self.assertEqual(submit_res.data["answers_count"], len(questions))

        # 5. Verify Database Persistence
        session = LearningSession.objects.get(id=session_id)
        self.assertEqual(session.status, LearningSession.Status.IN_PROGRESS)
        
        saved_answers = SurveyAnswer.objects.filter(question__survey=session.survey)
        self.assertEqual(saved_answers.count(), len(questions))

        # 6. Retrieve Survey again and verify answered state
        verify_res = self.client.get(f"/api/learning-sessions/{session_id}/survey/")
        self.assertTrue(verify_res.data["is_completed"])
        for q in verify_res.data["questions"]:
            self.assertIsNotNone(q["user_answer"])
            self.assertTrue(
                len(q["user_answer"]["selected_options"]) > 0 or len(q["user_answer"]["text_response"]) > 0
            )

    def test_reject_invalid_question_id_in_submission(self):
        create_res = self.client.post("/api/learning-sessions/", {"topic": "Topic A"}, format="json")
        session_id = create_res.data["id"]

        fake_question_id = str(uuid.uuid4())
        invalid_payload = {
            "answers": [
                {
                    "question_id": fake_question_id,
                    "selected_options": ["Option"],
                    "text_response": "",
                }
            ]
        }
        res = self.client.post(f"/api/learning-sessions/{session_id}/survey/submit/", invalid_payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_blank_choice_does_not_complete_survey(self):
        session = LearningSession.objects.create(user=self.user1, topic="Diagnostics")
        survey = Survey.objects.create(session=session, topic=session.topic)
        question = SurveyQuestion.objects.create(
            survey=survey, question_key="level", question_text="What is your level?",
            options=["Beginner", "Advanced"],
        )
        url = f"/api/learning-sessions/{session.id}/survey/submit/"
        for options in ([], ["Unknown"], ["Beginner", "Advanced"], ["Beginner", "Beginner"]):
            with self.subTest(options=options):
                payload = {"answers": [{"question_id": str(question.id), "selected_options": options}]}
                self.assertEqual(self.client.post(url, payload, format="json").status_code, 400)
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.SURVEY_PENDING)
        self.assertFalse(SurveyAnswer.objects.filter(question=question).exists())

    def test_completed_session_rejects_survey_resubmission(self):
        from django.utils import timezone

        completed_at = timezone.now()
        session = LearningSession.objects.create(
            user=self.user1, topic="Diagnostics", status=LearningSession.Status.COMPLETED,
            completed_at=completed_at,
        )
        url = f"/api/learning-sessions/{session.id}/survey/submit/"
        self.assertEqual(self.client.post(url, {"answers": []}, format="json").status_code, 409)
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.COMPLETED)
        self.assertEqual(session.completed_at, completed_at)
