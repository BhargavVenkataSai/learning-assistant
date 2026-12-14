import json
import logging

from django.db.models import Count, Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_service.groq_client import call_groq_json
from apps.learning.models import LearningModule, LearningSession, Lesson, QuizAttempt, SurveyAnswer
from apps.profiles.models import LearnerProfile, LearnerPreferenceHistory
from apps.profiles.serializers import LearnerProfileSerializer, LearnerPreferenceHistorySerializer

logger = logging.getLogger(__name__)


class LearnerProfileView(generics.RetrieveUpdateAPIView):
    """
    Endpoint for getting and updating the authenticated user's learner profile.
    """
    serializer_class = LearnerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        # Automatically get or create profile if it somehow doesn't exist
        profile, _ = LearnerProfile.objects.get_or_create(user=self.request.user)
        return profile


class LearnerPreferenceHistoryView(generics.ListAPIView):
    """
    Phase 11: GET /api/profile/preference-history/

    Read-only, append-only audit log of the authenticated user's learner
    preference adaptations, newest first. No other user's history is exposed.
    """
    serializer_class = LearnerPreferenceHistorySerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return LearnerPreferenceHistory.objects.filter(user=self.request.user)


class StudyProgressView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        sessions = LearningSession.objects.filter(user=request.user)
        current = (
            sessions.filter(status=LearningSession.Status.IN_PROGRESS, plan__modules__isnull=False)
            .select_related("plan").order_by("-updated_at", "-id").first()
        )
        if current is None:
            return Response({"current": None})

        modules = LearningModule.objects.filter(plan=current.plan)
        counts = modules.aggregate(total=Count("id"), completed=Count("id", filter=Q(is_completed=True)))
        next_module = modules.filter(is_completed=False).order_by("order", "id").first()
        lesson = (
            Lesson.objects.filter(module=next_module, is_completed=False).order_by("order", "id").first()
            if next_module is not None else None
        )
        return Response({"current": {
            "session_id": current.id,
            "topic": current.topic,
            "module_title": next_module.title if next_module else None,
            "lesson_title": lesson.title if lesson else None,
            "lesson_ready": lesson is not None,
            "estimated_minutes": next_module.estimated_minutes if next_module else None,
            "completed_modules": counts["completed"],
            "total_modules": counts["total"],
        }})


class StudySummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "study_summary"

    def post(self, request):
        user = request.user
        lessons_completed = Lesson.objects.filter(module__plan__session__user=user, is_completed=True).count()
        sessions_completed = LearningSession.objects.filter(
            user=user, status=LearningSession.Status.COMPLETED,
        ).count()
        attempts = QuizAttempt.objects.filter(user=user, total_questions__gt=0).order_by("attempted_at", "id")
        first = attempts.first()
        if not first and lessons_completed == 0 and sessions_completed == 0:
            return Response({"summary": None, "detail": "Complete a lesson or take a quiz to see your summary."})

        initial_answer = SurveyAnswer.objects.filter(
            question__survey__session__user=user, question__question_key="prior_knowledge",
        ).order_by("created_at", "id").values_list("selected_options", flat=True).first()
        initial_text = str(initial_answer or "").lower()
        starting_level = next(
            (level.label for level in LearnerProfile.KnowledgeLevel if level.value.lower() in initial_text),
            None,
        )
        same_quiz_retry = attempts.filter(quiz=first.quiz).exclude(pk=first.pk).last() if first else None
        evidence = {
            "earliest_recorded_self_assessment": starting_level,
            "completed_lessons": lessons_completed,
            "completed_sessions": sessions_completed,
            "first_quiz_percent": round(first.score * 100 / first.total_questions) if first else None,
            "latest_retry_of_first_quiz_percent": (
                round(same_quiz_retry.score * 100 / same_quiz_retry.total_questions) if same_quiz_retry else None
            ),
        }
        try:
            result = call_groq_json([
                {"role": "system", "content": (
                    "Return a JSON object with a summary string of at most 65 words, in second person. "
                    "Describe the earliest recorded starting evidence and current activity using only supplied facts. "
                    "Call self-assessment self-reported. If starting evidence is missing, say so. "
                    "Do not infer mastery, demographics or ability, or claim improvement without comparable scores."
                )},
                {"role": "user", "content": json.dumps(evidence)},
            ], temperature=0.2, max_tokens=256)
            summary = result.get("summary") if isinstance(result, dict) else None
            if not isinstance(summary, str) or not summary.strip() or len(summary) > 700:
                raise ValueError("Invalid study summary")
        except Exception:
            logger.warning("Could not generate study summary", exc_info=True)
            return Response(
                {"detail": "Your summary is temporarily unavailable. Try again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"summary": summary.strip()})
