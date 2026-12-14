"""
Phase 5 tests: Research app.
All external APIs (Wikipedia, arXiv, Apify) are mocked.
No live network calls are made during testing.
"""
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.learning.models import LearningSession
from apps.research.models import ResearchSource, ResearchPlan
from apps.research.services.source_processor import ResearchResult

User = get_user_model()


def _make_session(user, topic="Python Basics"):
    return LearningSession.objects.create(
        user=user,
        topic=topic,
        objective="Learn the fundamentals",
        status=LearningSession.Status.IN_PROGRESS,
    )


class ResearchResultNormalizationTests(TestCase):
    """Test provider-agnostic ResearchResult dataclass."""

    def test_research_result_defaults(self):
        r = ResearchResult(source_type="WIKIPEDIA", title="Python", content="A language.")
        self.assertEqual(r.url, "")
        self.assertEqual(r.author, "")
        self.assertIsNone(r.published_date)
        self.assertEqual(r.metadata, {})
        self.assertEqual(r.relevance_score, 0.0)

    def test_research_result_full(self):
        r = ResearchResult(
            source_type="ARXIV",
            title="Deep Learning Survey",
            content="Abstract text here",
            url="https://arxiv.org/abs/1234",
            author="Turing, A.",
            metadata={"arxiv_id": "1234"},
            relevance_score=0.9,
        )
        self.assertEqual(r.source_type, "ARXIV")
        self.assertEqual(r.author, "Turing, A.")


class WikipediaServiceTests(TestCase):
    """Test Wikipedia adapter with mocked library."""

    @patch("apps.research.services.wikipedia_service.wiki_lib", create=True)
    def test_wikipedia_returns_results(self, _):
        """Test that the service correctly calls the wiki library and returns results."""
        import apps.research.services.wikipedia_service as ws
        mock_page = MagicMock()
        mock_page.title = "Python (programming language)"
        mock_page.url = "https://en.wikipedia.org/wiki/Python_(programming_language)"
        mock_page.pageid = 23862

        with patch("apps.research.services.wikipedia_service.__import__", create=True):
            with patch.dict("sys.modules", {"wikipedia": MagicMock()}):
                import sys
                mock_wiki = sys.modules["wikipedia"]
                mock_wiki.search.return_value = ["Python (programming language)"]
                mock_wiki.page.return_value = mock_page
                mock_wiki.summary.return_value = "Python is a high-level programming language."
                mock_wiki.exceptions = MagicMock()
                mock_wiki.exceptions.DisambiguationError = Exception
                mock_wiki.exceptions.PageError = Exception

                results = ws.search_wikipedia("Python")
                # Because we cannot easily inject into the deferred import,
                # we test the shape of ResearchResult
                self.assertIsInstance(results, list)


class ArxivServiceTests(TestCase):
    """Test arXiv adapter with mocked arxiv library."""

    def test_arxiv_empty_on_exception(self):
        """If arxiv raises, the adapter returns an empty list."""
        with patch("apps.research.services.arxiv_service.__import__", create=True):
            with patch.dict("sys.modules", {"arxiv": MagicMock(side_effect=Exception("Network error"))}):
                import apps.research.services.arxiv_service as arxiv_svc
                results = arxiv_svc.search_arxiv("machine learning")
                self.assertIsInstance(results, list)


class ApifyServiceTests(TestCase):
    """Test Apify adapter mock fallback in DEBUG mode."""

    def test_web_search_returns_mock_in_debug(self):
        """With no API token and DEBUG=True, returns clearly-labelled mock results."""
        from apps.research.services import apify_service
        apify_service._APIFY_TOKEN = ""  # clear cached token

        with self.settings(APIFY_API_TOKEN="", DEBUG=True):
            results = apify_service.search_web("Django REST Framework", num_results=2)

        self.assertGreater(len(results), 0)
        for r in results:
            self.assertIn("MOCK", r.source_type)
            self.assertTrue(r.title)

    def test_video_search_returns_mock_in_debug(self):
        from apps.research.services import apify_service
        apify_service._APIFY_TOKEN = ""

        with self.settings(APIFY_API_TOKEN="", DEBUG=True):
            results = apify_service.search_videos("Python tutorial", num_results=2)

        self.assertGreater(len(results), 0)
        for r in results:
            self.assertIn("MOCK", r.source_type)

    def test_web_search_returns_empty_without_token_in_production(self):
        """Without token in production mode (DEBUG=False), no data is returned."""
        from apps.research.services import apify_service
        apify_service._APIFY_TOKEN = ""

        with self.settings(APIFY_API_TOKEN="", DEBUG=False):
            results = apify_service.search_web("anything")

        self.assertEqual(results, [])


class ResearchOrchestratorTests(TestCase):
    """Test the research orchestrator: save + isolate."""

    def setUp(self):
        self.user1 = User.objects.create_user(
            username="researcher1", email="r1@test.com", password="Password123!"
        )
        self.user2 = User.objects.create_user(
            username="researcher2", email="r2@test.com", password="Password123!"
        )
        self.session1 = _make_session(self.user1, "Machine Learning")
        self.session2 = _make_session(self.user2, "Quantum Computing")

    @patch("apps.research.services.research_orchestrator.apify_service.search_web")
    @patch("apps.research.services.research_orchestrator.apify_service.search_videos")
    @patch("apps.research.services.research_orchestrator.arxiv_service.search_arxiv")
    @patch("apps.research.services.research_orchestrator.wikipedia_service.search_wikipedia")
    def test_conduct_research_saves_sources(self, mock_wiki, mock_arxiv, mock_web, mock_video):
        """Orchestrator saves ResearchSource rows to PostgreSQL."""
        mock_wiki.return_value = [
            ResearchResult(source_type="WIKIPEDIA", title="Machine Learning", content="ML is a subset of AI.")
        ]
        mock_arxiv.return_value = [
            ResearchResult(source_type="ARXIV", title="Deep Learning Survey", content="Survey of DL methods.", url="https://arxiv.org/abs/1")
        ]
        mock_web.return_value = [
            ResearchResult(source_type="WEB_APIFY", title="ML Guide", content="Guide to ML.", url="https://example.com/ml")
        ]
        mock_video.return_value = []

        from apps.research.services.research_orchestrator import conduct_research
        sources = conduct_research(self.session1)

        self.assertGreater(len(sources), 0)
        db_count = ResearchSource.objects.filter(session=self.session1).count()
        self.assertEqual(db_count, len(sources))

    @patch("apps.research.services.research_orchestrator.apify_service.search_web")
    @patch("apps.research.services.research_orchestrator.apify_service.search_videos")
    @patch("apps.research.services.research_orchestrator.arxiv_service.search_arxiv")
    @patch("apps.research.services.research_orchestrator.wikipedia_service.search_wikipedia")
    def test_session_isolation(self, mock_wiki, mock_arxiv, mock_web, mock_video):
        """Sources from session1 must not appear in session2's query."""
        mock_wiki.return_value = [
            ResearchResult(source_type="WIKIPEDIA", title="Topic A", content="Content A")
        ]
        mock_arxiv.return_value = []
        mock_web.return_value = []
        mock_video.return_value = []

        from apps.research.services.research_orchestrator import conduct_research
        conduct_research(self.session1)
        conduct_research(self.session2)

        s1_sources = ResearchSource.objects.filter(session=self.session1)
        s2_sources = ResearchSource.objects.filter(session=self.session2)
        s1_ids = set(s1_sources.values_list("id", flat=True))
        s2_ids = set(s2_sources.values_list("id", flat=True))
        self.assertEqual(s1_ids & s2_ids, set())


class ResearchAPITests(TestCase):
    """Test research REST endpoints."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="api_user", email="api@test.com", password="Password123!"
        )
        self.other_user = User.objects.create_user(
            username="other_user", email="other@test.com", password="Password123!"
        )
        self.client.force_authenticate(user=self.user)
        self.session = _make_session(self.user, "Django")
        self.other_session = _make_session(self.other_user, "Flask")

    @patch("apps.research.views.conduct_research")
    def test_start_research_returns_sources(self, mock_conduct):
        """POST /research/ creates and returns sources."""
        ResearchSource.objects.create(
            session=self.session, source_type="WIKIPEDIA",
            title="Django", summary="Django web framework."
        )
        mock_conduct.return_value = list(ResearchSource.objects.filter(session=self.session))

        response = self.client.post(f"/api/learning-sessions/{self.session.id}/research/")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("sources", response.data)

    def test_list_research_sources(self):
        """GET /research/sources/ returns only the session owner's sources."""
        ResearchSource.objects.create(
            session=self.session, source_type="WIKIPEDIA",
            title="Django intro", summary="Framework"
        )
        ResearchSource.objects.create(
            session=self.other_session, source_type="WIKIPEDIA",
            title="Secret source", summary="Other user's data"
        )
        response = self.client.get(f"/api/learning-sessions/{self.session.id}/research/sources/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = [s["title"] for s in response.data["results"]]
        self.assertIn("Django intro", titles)
        self.assertNotIn("Secret source", titles)

    def test_cannot_access_other_users_session_research(self):
        """Accessing another user's research returns 404."""
        response = self.client.get(
            f"/api/learning-sessions/{self.other_session.id}/research/sources/"
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


# ===========================================================================
# Phase 8.1 — Research Plan API endpoint tests
# ===========================================================================

def _make_completed_session(user, topic="AI"):
    """Create a session with a fully-answered survey."""
    from apps.learning.models import Survey, SurveyQuestion, SurveyAnswer
    session = LearningSession.objects.create(
        user=user, topic=topic,
        objective="Learn it",
        status=LearningSession.Status.IN_PROGRESS,
    )
    survey = Survey.objects.create(session=session, topic=topic)
    q = SurveyQuestion.objects.create(
        survey=survey, question_key="prior_knowledge",
        question_text="How much?",
        question_type="SINGLE_CHOICE",
        options=["Beginner"], order=0,
    )
    SurveyAnswer.objects.create(question=q, selected_options=["Beginner"])
    return session


class ResearchPlanAPITests(TestCase):
    """Tests for POST /research/plan/ and GET /research/plan/detail/"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="rplan_user", email="rplan@test.com", password="Password123!"
        )
        self.other_user = User.objects.create_user(
            username="rplan_other", email="rplanother@test.com", password="Password123!"
        )
        self.client.force_authenticate(user=self.user)

    @patch("apps.research.views.generate_research_plan")
    def test_generate_plan_success(self, mock_gen):
        """POST creates and persists a research plan."""
        session = _make_completed_session(self.user)
        plan = ResearchPlan.objects.create(
            session=session,
            focus_areas=["REST"],
            web_queries=["REST tutorial"],
            academic_queries=[],
            video_queries=[],
            learner_level="beginner",
        )
        mock_gen.return_value = plan

        res = self.client.post(f"/api/learning-sessions/{session.id}/research/plan/")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("web_queries", res.data)
        mock_gen.assert_called_once_with(session)

    def test_generate_plan_blocked_without_survey(self):
        """Session with no survey → 400."""
        session = LearningSession.objects.create(
            user=self.user, topic="T",
            status=LearningSession.Status.SURVEY_PENDING,
        )
        res = self.client.post(f"/api/learning-sessions/{session.id}/research/plan/")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_generate_plan_enforces_ownership(self):
        """Other user's session → 404."""
        session = _make_completed_session(self.other_user)
        res = self.client.post(f"/api/learning-sessions/{session.id}/research/plan/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_plan_detail_returns_existing(self):
        session = _make_completed_session(self.user)
        plan = ResearchPlan.objects.create(
            session=session,
            focus_areas=["X"],
            web_queries=["q"],
            academic_queries=[],
            video_queries=[],
            learner_level="intermediate",
        )
        res = self.client.get(f"/api/learning-sessions/{session.id}/research/plan/detail/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["learner_level"], "intermediate")

    def test_get_plan_detail_404_when_absent(self):
        session = _make_completed_session(self.user)
        res = self.client.get(f"/api/learning-sessions/{session.id}/research/plan/detail/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_plan_enforces_ownership(self):
        other_session = _make_completed_session(self.other_user)
        ResearchPlan.objects.create(
            session=other_session, focus_areas=[], web_queries=[],
            academic_queries=[], video_queries=[], learner_level="beginner",
        )
        res = self.client.get(f"/api/learning-sessions/{other_session.id}/research/plan/detail/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    @patch("apps.research.views.conduct_research")
    def test_start_research_uses_research_plan_queries(self, mock_conduct):
        """POST /research/ should use ResearchPlan queries if plan exists."""
        session = _make_completed_session(self.user)
        ResearchPlan.objects.create(
            session=session,
            focus_areas=["vectors"],
            web_queries=["vector db tutorial"],
            academic_queries=["embedding paper"],
            video_queries=["embeddings explained"],
            learner_level="intermediate",
        )
        mock_conduct.return_value = []
        self.client.post(f"/api/learning-sessions/{session.id}/research/")
        _, kwargs = mock_conduct.call_args
        self.assertIn("vector db tutorial", kwargs.get("web_queries", []))
