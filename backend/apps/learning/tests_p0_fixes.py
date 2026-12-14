"""
Regression tests for P0/P1 correctness fixes.

Covers:
1. JWT refresh-token blacklist is functional (token_blacklist app installed).
2. Session deletion cleans up the ChromaDB index (delete_session_index wired).
"""
import uuid
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import LearningSession

User = get_user_model()


class LogoutBlacklistTests(TestCase):
    """Fix 1: logout must actually blacklist the refresh token."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="blacklist_user",
            email="blacklist@example.com",
            password="Password123!",
        )
        self.logout_url = "/api/auth/logout/"
        self.refresh_url = "/api/auth/refresh/"

    def _get_refresh_token(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "blacklist_user", "password": "Password123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["refresh"]

    def test_blacklist_app_installed(self):
        from django.conf import settings
        self.assertIn(
            "rest_framework_simplejwt.token_blacklist", settings.INSTALLED_APPS
        )

    def test_logout_blacklists_refresh_token(self):
        self.client.force_authenticate(user=self.user)
        refresh = self._get_refresh_token()

        response = self.client.post(
            self.logout_url, {"refresh": refresh}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # The blacklisted refresh token must no longer be usable
        refresh_response = self.client.post(
            self.refresh_url, {"refresh": refresh}, format="json"
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_without_refresh_still_succeeds(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.logout_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class RefreshTokenRotationBlacklistTests(TestCase):
    """
    Fix: BLACKLIST_AFTER_ROTATION must be True so a rotated-out refresh
    token can no longer be replayed, AND the rotation response must
    contain a new refresh token for the client to persist.
    """

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="rotation_user",
            email="rotation@example.com",
            password="Password123!",
        )
        self.refresh_url = "/api/auth/refresh/"

    def _login(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "rotation_user", "password": "Password123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["refresh"]

    def test_blacklist_after_rotation_enabled(self):
        from django.conf import settings
        self.assertTrue(settings.SIMPLE_JWT["BLACKLIST_AFTER_ROTATION"])

    def test_refresh_response_includes_rotated_refresh_token(self):
        refresh = self._login()
        response = self.client.post(self.refresh_url, {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("refresh", response.data)
        self.assertNotEqual(response.data["refresh"], refresh)

    def test_old_refresh_token_rejected_after_rotation(self):
        """Once a refresh token has been used to rotate, reusing it must fail."""
        old_refresh = self._login()

        first = self.client.post(self.refresh_url, {"refresh": old_refresh}, format="json")
        self.assertEqual(first.status_code, status.HTTP_200_OK)

        replay = self.client.post(self.refresh_url, {"refresh": old_refresh}, format="json")
        self.assertEqual(replay.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_new_rotated_refresh_token_still_works(self):
        """The client that persists the newly-rotated token can keep refreshing."""
        old_refresh = self._login()
        first = self.client.post(self.refresh_url, {"refresh": old_refresh}, format="json")
        new_refresh = first.data["refresh"]

        second = self.client.post(self.refresh_url, {"refresh": new_refresh}, format="json")
        self.assertEqual(second.status_code, status.HTTP_200_OK)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class AuthEndpointThrottleTests(TestCase):
    """
    Fix: register/login endpoints must be throttled against brute force.

    Uses a real (non-dummy) cache via override_settings since the project's
    test settings disable caching by default to keep unrelated tests
    order-independent (see config/settings.py).
    """

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def tearDown(self):
        cache.clear()

    def test_login_scope_is_throttled_after_limit(self):
        from django.conf import settings
        rate = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["auth"]
        limit = int(rate.split("/")[0])

        User.objects.create_user(
            username="throttle_user", email="throttle@example.com", password="Password123!",
        )

        last_response = None
        for _ in range(limit + 1):
            last_response = self.client.post(
                "/api/auth/login/",
                {"username": "throttle_user", "password": "wrong-password"},
                format="json",
            )
        self.assertEqual(last_response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class SessionDeleteChromaCleanupTests(TestCase):
    """Fix 4: deleting a session must delete its ChromaDB index."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="chroma_user",
            email="chroma@example.com",
            password="Password123!",
        )
        self.client.force_authenticate(user=self.user)
        self.session = LearningSession.objects.create(
            user=self.user, topic="Test Topic"
        )

    def test_delete_session_calls_delete_session_index(self):
        url = f"/api/learning-sessions/{self.session.id}/"
        with mock.patch(
            "apps.learning.views.delete_session_index"
        ) as mock_delete_index:
            response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        mock_delete_index.assert_called_once()
        # Called with the session being deleted (pk is nulled after DB delete,
        # so capture the argument at call time via side_effect ordering)
        self.assertFalse(
            LearningSession.objects.filter(id=self.session.id).exists()
        )

    def test_delete_session_passes_correct_instance_to_cleanup(self):
        """The instance passed to delete_session_index must carry the session id."""
        captured = {}

        def fake_delete(session):
            captured["id"] = str(session.id)

        url = f"/api/learning-sessions/{self.session.id}/"
        with mock.patch(
            "apps.learning.views.delete_session_index", side_effect=fake_delete
        ):
            response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(captured.get("id"), str(self.session.id))

    def test_delete_session_succeeds_even_if_index_cleanup_fails(self):
        url = f"/api/learning-sessions/{self.session.id}/"
        with mock.patch(
            "apps.learning.views.delete_session_index",
            side_effect=RuntimeError("chroma down"),
        ):
            response = self.client.delete(url)
        # Session deletion must not be blocked by index cleanup failure
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            LearningSession.objects.filter(id=self.session.id).exists()
        )

    def test_delete_session_owner_only(self):
        other_user = User.objects.create_user(
            username="other_user",
            email="other@example.com",
            password="Password123!",
        )
        self.client.force_authenticate(user=other_user)
        url = f"/api/learning-sessions/{self.session.id}/"
        response = self.client.delete(url)
        self.assertIn(
            response.status_code,
            (status.HTTP_404_NOT_FOUND, status.HTTP_403_FORBIDDEN),
        )
        self.assertTrue(
            LearningSession.objects.filter(id=self.session.id).exists()
        )
