"""
Learning app views — Phases 4, 8, 9, 10.

All endpoints enforce session ownership via queryset filtering or
get_object_or_404 with user= constraint.
"""
import logging
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from apps.learning.models import (
    LearningSession, Survey, LearningPlan, LearningModule,
    Lesson, Quiz, QuizQuestion, QuizOption, QuizAttempt, LearningFeedback,
)
from apps.learning.serializers import (
    LearningSessionSerializer,
    LearningSessionDetailSerializer,
    CreateLearningSessionSerializer,
    SurveySerializer,
    SubmitSurveySerializer,
    LearningPlanSerializer,
    LearningModuleSerializer,
    LessonSerializer,
    QuizSerializer,
    SubmitQuizSerializer,
    QuizAttemptSerializer,
    SessionProgressSerializer,
    LearningFeedbackSerializer,
)
from apps.ai_service.generators.curriculum_engine import generate_curriculum
from apps.ai_service.generators.lesson_engine import generate_lesson, generate_module_quiz
from apps.ai_service.errors import RetrievalUnavailable, safe_generation_error_detail
from apps.research.services.rag_service import index_sources, delete_session_index
from apps.research.models import ResearchSource

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Phase 4: Sessions & Survey
# ---------------------------------------------------------------------------

class LearningSessionListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/learning-sessions/   — list the authenticated user's sessions
    POST /api/learning-sessions/   — create a new session with auto-generated survey
    """
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Annotate survey completion counts in the same query instead of
        # letting the serializer issue 2 extra queries per session
        # (previously N+1 across the whole dashboard list).
        return (
            LearningSession.objects.filter(user=self.request.user)
            .select_related("survey")
            .annotate(
                _total_survey_questions=Count("survey__questions", distinct=True),
                _answered_survey_questions=Count("survey__questions__answers", distinct=True),
            )
            .order_by("-created_at", "-id")
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CreateLearningSessionSerializer
        return LearningSessionSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        session = serializer.save()
        detail_serializer = LearningSessionDetailSerializer(session)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class LearningSessionDetailView(generics.RetrieveDestroyAPIView):
    """
    GET    /api/learning-sessions/{id}/ — session detail
    DELETE /api/learning-sessions/{id}/ — delete session (owner only)
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = LearningSessionDetailSerializer
    lookup_field = "id"

    def get_queryset(self):
        return LearningSession.objects.filter(user=self.request.user).select_related("survey")

    def perform_destroy(self, instance):
        # Clean up the session's ChromaDB index before deleting the session
        try:
            delete_session_index(instance)
        except Exception:
            logger.exception(
                "Failed to delete ChromaDB index for session %s", instance.id
            )
        instance.delete()

class LearningSessionSurveyView(generics.RetrieveAPIView):
    """GET /api/learning-sessions/{id}/survey/"""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SurveySerializer

    def get_object(self):
        session = get_object_or_404(LearningSession, id=self.kwargs["id"], user=self.request.user)
        return get_object_or_404(Survey, session=session)


class SubmitSurveyView(APIView):
    """POST /api/learning-sessions/{id}/survey/submit/"""
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, id):
        session = get_object_or_404(LearningSession.objects.select_for_update(), id=id, user=request.user)
        if session.status == LearningSession.Status.COMPLETED:
            return Response(
                {"detail": "The survey is closed for this completed session."},
                status=status.HTTP_409_CONFLICT,
            )
        serializer = SubmitSurveySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        saved_answers = serializer.save_answers(session)
        survey = getattr(session, "survey")
        return Response(
            {
                "message": "Survey saved successfully. Your learning preferences have been recorded.",
                "session_id": str(session.id),
                "status": session.status,
                "answers_count": len(saved_answers),
                "survey": SurveySerializer(survey).data,
            },
            status=status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# Phase 8.2: Learning Plan — requires research sources
# ---------------------------------------------------------------------------

class GenerateLearningPlanView(APIView):
    """
    POST /api/learning-sessions/{id}/plan/generate/

    Guards:
    1. Survey must be completed.
    2. ResearchSource rows must exist for this session.

    Actions:
    1. Re-index all sources into ChromaDB.
    2. Generate LearningPlan via Groq.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id):
        session = get_object_or_404(LearningSession, id=id, user=request.user)

        # Guard 1: survey must be completed
        survey = getattr(session, "survey", None)
        if not survey:
            return Response(
                {"detail": "No survey found for this session."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        answered = survey.questions.filter(answers__isnull=False).distinct().count()
        total = survey.questions.count()
        if total == 0 or answered < total:
            return Response(
                {"detail": "Survey must be completed before generating a learning plan."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Guard 2: research sources must exist
        sources = list(ResearchSource.objects.filter(session=session))
        if not sources:
            return Response(
                {
                    "detail": (
                        "No research sources found. Please generate a research plan and "
                        "run research before generating a learning plan."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Guard 3: regenerating an existing plan cascades and deletes every
        # module/lesson/quiz/quiz-attempt under it. Refuse a silent
        # accidental wipe (double submit, retried request) when the learner
        # has real progress — require an explicit ?force=true to confirm.
        existing_plan = getattr(session, "plan", None)
        if existing_plan is not None:
            force = request.query_params.get("force", "").lower() in ("1", "true", "yes")
            has_progress = (
                Lesson.objects.filter(module__plan=existing_plan, is_completed=True).exists()
                or QuizAttempt.objects.filter(quiz__module__plan=existing_plan).exists()
            )
            if has_progress and not force:
                return Response(
                    {
                        "detail": (
                            "A learning plan with completed lessons or quiz attempts "
                            "already exists for this session. Regenerating it would "
                            "permanently delete that progress. Retry with ?force=true "
                            "to confirm and proceed."
                        ),
                        "code": "existing_progress_conflict",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        # Index / re-index all sources into ChromaDB
        try:
            if index_sources(session, sources) == 0:
                return Response(
                    {"detail": "No source text could be indexed. Run research again before generating the plan."},
                    status=status.HTTP_409_CONFLICT,
                )
        except Exception:
            logger.exception("ChromaDB indexing failed for session %s", session.id)
            return Response(
                {"detail": "Source indexing is temporarily unavailable. Try generating the plan again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Generate curriculum
        try:
            plan = generate_curriculum(session)
        except Exception as e:
            logger.exception("Curriculum generation failed for session %s", session.id)
            return Response(
                {"detail": safe_generation_error_detail("generate curriculum", e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(LearningPlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class LearningPlanDetailView(generics.RetrieveAPIView):
    """GET /api/learning-sessions/{id}/plan/"""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = LearningPlanSerializer

    def get_object(self):
        session = get_object_or_404(LearningSession, id=self.kwargs["id"], user=self.request.user)
        return get_object_or_404(LearningPlan, session=session)


# ---------------------------------------------------------------------------
# Phase 8.3: Lesson & Module Completion
# ---------------------------------------------------------------------------

class GenerateLessonView(APIView):
    """POST /api/modules/{module_id}/lesson/generate/"""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, module_id):
        module = get_object_or_404(
            LearningModule, id=module_id, plan__session__user=request.user
        )

        # Regenerating deletes and recreates the Lesson row (see
        # lesson_engine.generate_lesson), which wipes is_completed/citations.
        # Refuse a silent accidental wipe of an already-completed lesson.
        existing_lesson = Lesson.objects.filter(module=module).first()
        if existing_lesson is not None and existing_lesson.is_completed:
            force = request.query_params.get("force", "").lower() in ("1", "true", "yes")
            if not force:
                return Response(
                    {
                        "detail": (
                            "This lesson has already been completed. Regenerating it "
                            "would permanently discard its content and completion status. "
                            "Retry with ?force=true to confirm and proceed."
                        ),
                        "code": "existing_progress_conflict",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        try:
            lesson = generate_lesson(module)
        except RetrievalUnavailable as e:
            logger.warning("Lesson retrieval unavailable for module %s", module_id, exc_info=True)
            return Response(
                {"detail": str(e)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except Exception as e:
            logger.exception("Lesson generation failed for module %s", module_id)
            return Response(
                {"detail": safe_generation_error_detail("generate lesson", e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return Response(LessonSerializer(lesson).data, status=status.HTTP_201_CREATED)


class LessonDetailView(generics.RetrieveAPIView):
    """GET /api/modules/{module_id}/lesson/"""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = LessonSerializer

    def get_object(self):
        module = get_object_or_404(
            LearningModule, id=self.kwargs["module_id"], plan__session__user=self.request.user
        )
        return get_object_or_404(Lesson, module=module)


class CompleteLessonView(APIView):
    """
    POST /api/lessons/{lesson_id}/complete/

    Marks a lesson as completed. Checks whether all lessons in the parent
    module are now done and auto-completes the module if so.
    Does NOT automatically trigger session completion — that requires all
    modules to be completed AND feedback to be submitted.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, lesson_id):
        lesson = get_object_or_404(
            Lesson,
            id=lesson_id,
            module__plan__session__user=request.user,
        )

        with transaction.atomic():
            if not lesson.is_completed:
                lesson.is_completed = True
                lesson.completed_at = timezone.now()
                lesson.save(update_fields=["is_completed", "completed_at"])

            # Check whether ALL lessons in this module are now complete
            module = lesson.module
            all_lessons = list(module.lesson_set.all())
            module_complete = all_lessons and all(l.is_completed for l in all_lessons)

            if module_complete and not module.is_completed:
                module.is_completed = True
                module.save(update_fields=["is_completed"])

        return Response(
            {
                "lesson_id": str(lesson.id),
                "lesson_completed": True,
                "module_id": str(module.id),
                "module_completed": module.is_completed,
            },
            status=status.HTTP_200_OK,
        )


class CompleteModuleView(APIView):
    """
    POST /api/modules/{module_id}/complete/

    Manually marks a module as completed (e.g. after passing its quiz).
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, module_id):
        module = get_object_or_404(
            LearningModule, id=module_id, plan__session__user=request.user
        )

        with transaction.atomic():
            if not module.is_completed:
                if not QuizAttempt.objects.filter(quiz__module=module, user=request.user, passed=True).exists():
                    return Response(
                        {"detail": "Finish the module's lessons or pass its quiz before marking it complete."},
                        status=status.HTTP_409_CONFLICT,
                    )
                module.is_completed = True
                module.save(update_fields=["is_completed"])

        return Response(
            {
                "module_id": str(module.id),
                "module_completed": True,
            },
            status=status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# Phase 8.4: Learning Progress
# ---------------------------------------------------------------------------

class SessionProgressView(APIView):
    """
    GET /api/learning-sessions/{id}/progress/

    Returns progress calculated from PostgreSQL — survives refresh/logout.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id):
        session = get_object_or_404(LearningSession, id=id, user=request.user)

        try:
            plan = session.plan
        except LearningPlan.DoesNotExist:
            return Response(
                {
                    "total_modules": 0,
                    "completed_modules": 0,
                    "total_lessons": 0,
                    "completed_lessons": 0,
                    "progress_percentage": 0.0,
                }
            )

        # Two aggregate queries instead of 1 + N (one lesson query per module).
        module_counts = plan.modules.aggregate(
            total=Count("id"),
            completed=Count("id", filter=Q(is_completed=True)),
        )
        total_modules = module_counts["total"]
        completed_modules = module_counts["completed"]

        lesson_counts = Lesson.objects.filter(module__plan=plan).aggregate(
            total=Count("id"),
            completed=Count("id", filter=Q(is_completed=True)),
        )
        total_lessons = lesson_counts["total"]
        completed_lessons = lesson_counts["completed"]

        if total_modules > 0:
            progress_percentage = round((completed_modules / total_modules) * 100, 1)
        else:
            progress_percentage = 0.0

        data = {
            "total_modules": total_modules,
            "completed_modules": completed_modules,
            "total_lessons": total_lessons,
            "completed_lessons": completed_lessons,
            "progress_percentage": progress_percentage,
        }
        serializer = SessionProgressSerializer(data)
        return Response(serializer.data)


# ---------------------------------------------------------------------------
# Phase 9: Quiz — generate, retrieve, submit, attempts
# ---------------------------------------------------------------------------

class GenerateQuizView(APIView):
    """POST /api/modules/{module_id}/quiz/generate/"""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, module_id):
        module = get_object_or_404(
            LearningModule, id=module_id, plan__session__user=request.user
        )

        # Regenerating deletes the Quiz, which cascades and deletes every
        # QuizAttempt recorded against it. Refuse a silent accidental wipe
        # of attempt history.
        existing_quiz = Quiz.objects.filter(module=module).first()
        if existing_quiz is not None and QuizAttempt.objects.filter(quiz=existing_quiz).exists():
            force = request.query_params.get("force", "").lower() in ("1", "true", "yes")
            if not force:
                return Response(
                    {
                        "detail": (
                            "This module's quiz already has recorded attempts. "
                            "Regenerating it would permanently delete that attempt "
                            "history. Retry with ?force=true to confirm and proceed."
                        ),
                        "code": "existing_progress_conflict",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        try:
            quiz = generate_module_quiz(module)
        except Exception as e:
            logger.exception("Quiz generation failed for module %s", module_id)
            return Response(
                {"detail": safe_generation_error_detail("generate quiz", e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return Response(QuizSerializer(quiz).data, status=status.HTTP_201_CREATED)


class QuizDetailView(generics.RetrieveAPIView):
    """GET /api/modules/{module_id}/quiz/"""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = QuizSerializer

    def get_object(self):
        module = get_object_or_404(
            LearningModule, id=self.kwargs["module_id"], plan__session__user=self.request.user
        )
        return get_object_or_404(Quiz, module=module)


class SubmitQuizView(APIView):
    """
    POST /api/modules/{module_id}/quiz/submit/

    Accepts { "answers": [{"question_id": uuid, "option_id": uuid}, ...] }.
    Scores server-side. Persists a QuizAttempt. Never trusts client scores.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, module_id):
        module = get_object_or_404(
            LearningModule, id=module_id, plan__session__user=request.user
        )
        quiz = get_object_or_404(Quiz, module=module)

        # Validate payload
        serializer = SubmitQuizSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answer_items = serializer.validated_data["answers"]

        # Build {question_id: option_id} from submitted answers
        submitted: dict = {str(item["question_id"]): str(item["option_id"]) for item in answer_items}

        # Load all questions with their options
        questions = list(quiz.questions.prefetch_related("options").all())

        # Validate all question IDs belong to this quiz
        valid_question_ids = {str(q.id) for q in questions}
        for q_id in submitted.keys():
            if q_id not in valid_question_ids:
                return Response(
                    {"detail": f"Question ID {q_id} does not belong to this quiz."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Score server-side
        correct_answers = 0
        results = []

        for question in questions:
            q_id_str = str(question.id)
            options = list(question.options.all())

            # Find the correct option by its order index
            correct_option = None
            for opt in options:
                if opt.order == question.correct_option_index:
                    correct_option = opt
                    break

            # Validate submitted option belongs to this question
            submitted_option_id = submitted.get(q_id_str)
            if submitted_option_id:
                valid_option_ids = {str(o.id) for o in options}
                if submitted_option_id not in valid_option_ids:
                    return Response(
                        {"detail": f"Option ID {submitted_option_id} does not belong to question {q_id_str}."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            is_correct = (
                submitted_option_id is not None
                and correct_option is not None
                and submitted_option_id == str(correct_option.id)
            )
            if is_correct:
                correct_answers += 1

            results.append({
                "question_id": q_id_str,
                "question_text": question.question_text,
                "submitted_option_id": submitted_option_id,
                "correct_option_id": str(correct_option.id) if correct_option else None,
                "is_correct": is_correct,
                "explanation": question.explanation,
            })

        total = len(questions)
        percentage = (correct_answers / total * 100) if total > 0 else 0.0
        passed = percentage >= (QuizAttempt.PASS_THRESHOLD * 100)

        # Persist the attempt
        attempt = QuizAttempt.objects.create(
            quiz=quiz,
            user=request.user,
            score=correct_answers,
            total_questions=total,
            correct_answers=correct_answers,
            passed=passed,
            user_answers=submitted,
        )

        return Response(
            {
                "attempt_id": str(attempt.id),
                "score": correct_answers,
                "total": total,
                "percentage": round(percentage, 1),
                "passed": passed,
                "results": results,
            },
            status=status.HTTP_200_OK,
        )


class QuizAttemptListView(generics.ListAPIView):
    """
    GET /api/modules/{module_id}/quiz/attempts/

    Returns the user's quiz attempts for a module, most recent first.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = QuizAttemptSerializer

    def get_queryset(self):
        module = get_object_or_404(
            LearningModule,
            id=self.kwargs["module_id"],
            plan__session__user=self.request.user,
        )
        quiz = get_object_or_404(Quiz, module=module)
        return QuizAttempt.objects.filter(quiz=quiz, user=self.request.user).order_by("-attempted_at")


# ---------------------------------------------------------------------------
# Phase 10: Post-Learning Feedback
# ---------------------------------------------------------------------------

class LearningFeedbackView(APIView):
    """
    GET   /api/learning-sessions/{id}/feedback/  — retrieve existing feedback
    POST  /api/learning-sessions/{id}/feedback/  — submit new feedback
    PATCH /api/learning-sessions/{id}/feedback/  — update existing feedback
    """
    permission_classes = [permissions.IsAuthenticated]

    def _get_session(self, request, id):
        return get_object_or_404(LearningSession, id=id, user=request.user)

    def get(self, request, id):
        session = self._get_session(request, id)
        try:
            feedback = session.feedback
        except LearningFeedback.DoesNotExist:
            return Response(
                {"detail": "No feedback submitted yet for this session."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(LearningFeedbackSerializer(feedback).data)

    @transaction.atomic
    def post(self, request, id):
        session = get_object_or_404(LearningSession.objects.select_for_update(), id=id, user=request.user)

        # Must be IN_PROGRESS or COMPLETED to submit feedback
        if session.status == LearningSession.Status.SURVEY_PENDING:
            return Response(
                {"detail": "Cannot submit feedback before completing the learning experience."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Prevent duplicate — already has feedback
        if hasattr(session, "feedback"):
            return Response(
                {"detail": "Feedback already exists. Use PATCH to update it."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.status != LearningSession.Status.COMPLETED:
            modules = LearningModule.objects.filter(plan__session=session)
            if not modules.exists() or modules.filter(is_completed=False).exists():
                return Response(
                    {"detail": "Complete all modules before submitting feedback."},
                    status=status.HTTP_409_CONFLICT,
                )

        serializer = LearningFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            feedback = LearningFeedback.objects.create(
                session=session,
                user=request.user,
                **serializer.validated_data,
            )
            # Phase 10.6: mark session as COMPLETED on first feedback submission
            if session.status != LearningSession.Status.COMPLETED:
                session.status = LearningSession.Status.COMPLETED
                session.completed_at = timezone.now()
                session.save(update_fields=["status", "completed_at", "updated_at"])

            # Phase 11: adapt learner profile from accumulated evidence
            try:
                from apps.profiles.services.feedback_analyzer import analyze_and_adapt
                with transaction.atomic():
                    analyze_and_adapt(request.user, session=session)
            except Exception:
                logger.exception(
                    "Learner adaptation failed for user %s; feedback saved.",
                    request.user.username,
                )

        return Response(
            LearningFeedbackSerializer(feedback).data,
            status=status.HTTP_201_CREATED,
        )

    def patch(self, request, id):
        session = self._get_session(request, id)

        try:
            feedback = session.feedback
        except LearningFeedback.DoesNotExist:
            return Response(
                {"detail": "No feedback found. Use POST to create feedback first."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Only the same user can update their own feedback
        if feedback.user_id != request.user.id:
            return Response(status=status.HTTP_403_FORBIDDEN)

        serializer = LearningFeedbackSerializer(feedback, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
