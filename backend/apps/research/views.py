"""
Research views — Phases 5, 6, 8.1.
All endpoints enforce session ownership.
"""
import logging

from rest_framework import status, permissions, generics
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from apps.learning.models import LearningSession, SurveyAnswer
from apps.research.models import ResearchSource, ResearchPlan
from apps.research.serializers import ResearchSourceSerializer, ResearchPlanSerializer
from apps.research.services.research_orchestrator import conduct_research, get_session_sources
from apps.ai_service.generators.research_planner import generate_research_plan
from apps.ai_service.errors import safe_generation_error_detail

logger = logging.getLogger(__name__)


class GenerateResearchPlanView(APIView):
    """
    POST /api/learning-sessions/{id}/research/plan/

    Generates and persists an AI research plan from survey answers + learner profile.
    The survey must be completed before calling this endpoint.
    Idempotent: calling again replaces the existing plan.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id):
        session = get_object_or_404(LearningSession, id=id, user=request.user)

        # Guard: survey must be completed
        survey = getattr(session, "survey", None)
        if not survey:
            return Response(
                {"detail": "No survey found for this session."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        total_questions = survey.questions.count()
        answered_count = SurveyAnswer.objects.filter(question__survey=survey).count()
        if total_questions == 0 or answered_count < total_questions:
            return Response(
                {"detail": "Survey must be completed before generating a research plan."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Generate research plan via Groq
        try:
            plan = generate_research_plan(session)
        except Exception as e:
            logger.exception("Research plan generation failed for session %s", session.id)
            return Response(
                {"detail": safe_generation_error_detail("generate research plan", e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            ResearchPlanSerializer(plan).data,
            status=status.HTTP_201_CREATED,
        )


class ResearchPlanDetailView(generics.RetrieveAPIView):
    """
    GET /api/learning-sessions/{id}/research/plan/

    Retrieve the existing research plan for a session.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ResearchPlanSerializer

    def get_object(self):
        session = get_object_or_404(LearningSession, id=self.kwargs["id"], user=self.request.user)
        return get_object_or_404(ResearchPlan, session=session)


class StartResearchView(APIView):
    """
    POST /api/learning-sessions/{id}/research/

    Triggers multi-source research (Wikipedia, arXiv, Apify) for the session.
    Uses the persisted ResearchPlan queries if one exists; otherwise uses the topic.
    Research runs synchronously — may take 30–60 s with live APIs.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id):
        session = get_object_or_404(LearningSession, id=id, user=request.user)

        # Use research plan queries if one exists
        research_plan = getattr(session, "research_plan", None)
        if research_plan:
            web_queries = research_plan.web_queries or [session.topic]
            academic_queries = research_plan.academic_queries or [session.topic]
            video_queries = research_plan.video_queries or [session.topic]
        else:
            logger.warning(
                "No ResearchPlan found for session %s — falling back to raw topic. "
                "Consider calling POST /research/plan/ first.",
                session.id,
            )
            web_queries = [session.topic]
            academic_queries = [session.topic]
            video_queries = [session.topic]

        try:
            sources = conduct_research(
                session=session,
                web_queries=web_queries,
                academic_queries=academic_queries,
                video_queries=video_queries,
            )
        except Exception as e:
            logger.exception("Research failed for session %s", session.id)
            return Response(
                {"detail": safe_generation_error_detail("complete research", e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        serializer = ResearchSourceSerializer(sources, many=True)
        return Response(
            {
                "message": f"Research complete. {len(sources)} sources gathered.",
                "session_id": str(session.id),
                "sources_count": len(sources),
                "sources": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )


class ResearchSourceListView(generics.ListAPIView):
    """GET /api/learning-sessions/{id}/research/sources/"""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ResearchSourceSerializer

    def get_queryset(self):
        session = get_object_or_404(
            LearningSession,
            id=self.kwargs["id"],
            user=self.request.user,
        )
        return ResearchSource.objects.filter(session=session).order_by("-relevance_score")


class ResearchSourceDetailView(generics.RetrieveAPIView):
    """GET /api/learning-sessions/{id}/research/sources/{source_id}/"""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ResearchSourceSerializer

    def get_object(self):
        session = get_object_or_404(
            LearningSession,
            id=self.kwargs["id"],
            user=self.request.user,
        )
        return get_object_or_404(ResearchSource, id=self.kwargs["source_id"], session=session)
