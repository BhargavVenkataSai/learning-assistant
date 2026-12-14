from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

User = get_user_model()


class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = "/api/auth/register/"
        self.login_url = "/api/auth/login/"
        self.me_url = "/api/auth/me/"

    def test_user_registration_success(self):
        payload = {
            "username": "alice",
            "email": "alice@example.com",
            "password": "SecurePassword123!",
            "password_confirm": "SecurePassword123!",
            "first_name": "Alice",
            "last_name": "Smith",
        }
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("tokens", response.data)
        self.assertIn("access", response.data["tokens"])
        self.assertEqual(response.data["user"]["username"], "alice")
        self.assertEqual(response.data["user"]["email"], "alice@example.com")

        # Verify automatic LearnerProfile creation via signal
        user = User.objects.get(username="alice")
        self.assertTrue(hasattr(user, "learner_profile"))
        self.assertEqual(user.learner_profile.knowledge_level, "BEGINNER")

    def test_registration_password_mismatch(self):
        payload = {
            "username": "bob",
            "email": "bob@example.com",
            "password": "Password123!",
            "password_confirm": "DifferentPassword123!",
        }
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.data)

    def test_registration_duplicate_email(self):
        User.objects.create_user(username="charlie1", email="charlie@example.com", password="Password123!")
        payload = {
            "username": "charlie2",
            "email": "charlie@example.com",
            "password": "Password123!",
            "password_confirm": "Password123!",
        }
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_and_protected_endpoint(self):
        user = User.objects.create_user(username="diana", email="diana@example.com", password="Password123!")
        
        # Test Login
        login_payload = {"username": "diana", "password": "Password123!"}
        login_res = self.client.post(self.login_url, login_payload, format="json")
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        access_token = login_res.data["access"]

        # Test Accessing /api/auth/me without token -> 401
        unauth_res = self.client.get(self.me_url)
        self.assertEqual(unauth_res.status_code, status.HTTP_401_UNAUTHORIZED)

        # Test Accessing /api/auth/me with Bearer token -> 200
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        auth_res = self.client.get(self.me_url)
        self.assertEqual(auth_res.status_code, status.HTTP_200_OK)
        self.assertEqual(auth_res.data["username"], "diana")
