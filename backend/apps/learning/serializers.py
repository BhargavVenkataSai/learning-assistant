from rest_framework import serializers
from django.db import transaction
from apps.learning.models import LearningSession, Survey, SurveyQuestion, SurveyAnswer
from apps.learning.services.survey_generator import default_survey_generator
from apps.profiles.models import LearnerProfile


class SurveyAnswerSerializer(serializers.ModelSerializer):
    """
    Serializer for reading individual survey answers.
    """
    question_key = serializers.CharField(source="question.question_key", read_only=True)

    class Meta:
        model = SurveyAnswer
        fields = [
            "id",
            "question_id",
            "question_key",
            "selected_options",
            "text_response",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class SurveyQuestionSerializer(serializers.ModelSerializer):
    """
    Serializer for survey questions, including existing answer if submitted.
    """
    answers = SurveyAnswerSerializer(many=True, read_only=True)
    user_answer = serializers.SerializerMethodField()

    class Meta:
        model = SurveyQuestion
        fields = [
            "id",
            "question_key",
            "question_text",
            "question_type",
            "options",
            "order",
            "answers",
            "user_answer",
        ]

    def get_user_answer(self, obj):
        answer = obj.answers.first()
        if answer:
            return {
                "id": str(answer.id),
                "selected_options": answer.selected_options,
                "text_response": answer.text_response,
            }
        return None


class SurveySerializer(serializers.ModelSerializer):
    """
    Serializer for the full survey and its questions.
    """
    questions = SurveyQuestionSerializer(many=True, read_only=True)
    is_completed = serializers.SerializerMethodField()

    class Meta:
        model = Survey
        fields = [
            "id",
            "session_id",
            "topic",
            "created_at",
            "questions",
            "is_completed",
        ]

    def get_is_completed(self, obj):
        total_questions = obj.questions.count()
        if total_questions == 0:
            return False
        answered_questions = SurveyAnswer.objects.filter(question__survey=obj).count()
        return answered_questions >= total_questions


class LearningSessionSerializer(serializers.ModelSerializer):
    """
    Standard serializer for listing and retrieving learning sessions.
    """
    is_survey_completed = serializers.SerializerMethodField()

    class Meta:
        model = LearningSession
        fields = [
            "id",
            "topic",
            "objective",
            "status",
            "created_at",
            "updated_at",
            "completed_at",
            "is_survey_completed",
        ]
        read_only_fields = ["id", "status", "created_at", "updated_at", "completed_at"]

    def get_is_survey_completed(self, obj):
        # When the queryset has been annotated (see LearningSessionListCreateView)
        # use the pre-computed counts to avoid an extra pair of queries per
        # session. Falls back to a direct query for single-object retrieval.
        total = getattr(obj, "_total_survey_questions", None)
        answered = getattr(obj, "_answered_survey_questions", None)
        if total is not None and answered is not None:
            return total > 0 and answered >= total

        if hasattr(obj, "survey"):
            total_questions = obj.survey.questions.count()
            if total_questions > 0:
                answered = SurveyAnswer.objects.filter(question__survey=obj.survey).count()
                return answered >= total_questions
        return False


class LearningSessionDetailSerializer(LearningSessionSerializer):
    """
    Detailed session serializer including nested survey.
    """
    survey = SurveySerializer(read_only=True)

    class Meta(LearningSessionSerializer.Meta):
        fields = LearningSessionSerializer.Meta.fields + ["survey"]


class CreateLearningSessionSerializer(serializers.ModelSerializer):
    """
    Serializer for creating a new learning session.
    Automatically generates and saves the Survey and SurveyQuestions in a transaction.
    """
    class Meta:
        model = LearningSession
        fields = ["id", "topic", "objective"]
        read_only_fields = ["id"]

    def validate_topic(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Topic cannot be empty.")
        return cleaned

    def create(self, validated_data):
        user = self.context["request"].user
        topic = validated_data["topic"]
        objective = validated_data.get("objective", "").strip()

        with transaction.atomic():
            # 1. Create the session
            session = LearningSession.objects.create(
                user=user,
                topic=topic,
                objective=objective,
                status=LearningSession.Status.SURVEY_PENDING,
            )

            # 2. Create the attached Survey
            survey = Survey.objects.create(
                session=session,
                topic=topic,
            )

            # 3. Generate diagnostic survey questions
            profile = getattr(user, "learner_profile", None)
            generated_questions = default_survey_generator.generate_questions(
                topic=topic,
                objective=objective,
                learner_profile=profile,
            )

            # 4. Save each SurveyQuestion
            for q_data in generated_questions:
                SurveyQuestion.objects.create(
                    survey=survey,
                    question_key=q_data["question_key"],
                    question_text=q_data["question_text"],
                    question_type=q_data["question_type"],
                    options=q_data["options"],
                    order=q_data["order"],
                )

        return session


class SubmitSurveyAnswerItemSerializer(serializers.Serializer):
    """
    Validator for a single question-answer item.
    """
    question_id = serializers.UUIDField(required=True)
    selected_options = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list
    )
    text_response = serializers.CharField(
        required=False,
        allow_blank=True,
        default=""
    )


class SubmitSurveySerializer(serializers.Serializer):
    """
    Validator for submitting answers to all questions in a survey.
    Persists answers atomically to PostgreSQL.
    """
    answers = serializers.ListField(
        child=SubmitSurveyAnswerItemSerializer(),
        allow_empty=False,
        help_text="Array of question answers to save."
    )

    def validate_answers(self, answers_data):
        if not answers_data:
            raise serializers.ValidationError("Answers list cannot be empty.")
        return answers_data

    def save_answers(self, session: LearningSession):
        survey = getattr(session, "survey", None)
        if not survey:
            raise serializers.ValidationError("No survey found for this learning session.")

        answers_data = self.validated_data["answers"]
        questions_by_id = {str(q.id): q for q in survey.questions.all()}

        submitted_ids = set()
        for item in answers_data:
            q_id_str = str(item["question_id"])
            if q_id_str not in questions_by_id:
                raise serializers.ValidationError(
                    f"Question ID {q_id_str} does not belong to the survey for this session."
                )
            if q_id_str in submitted_ids:
                raise serializers.ValidationError("Each survey question may be answered only once.")
            submitted_ids.add(q_id_str)

            question = questions_by_id[q_id_str]
            options = item["selected_options"]
            if question.question_type == SurveyQuestion.QuestionType.TEXT:
                if options:
                    raise serializers.ValidationError("Text questions accept a text response only.")
                continue
            if not options or any(option not in question.options for option in options):
                raise serializers.ValidationError("Select a listed option for each choice question.")
            if len(options) != len(set(options)):
                raise serializers.ValidationError("Select each option at most once.")
            if question.question_type == SurveyQuestion.QuestionType.SINGLE_CHOICE and len(options) != 1:
                raise serializers.ValidationError("Select exactly one option for a single-choice question.")

        if submitted_ids != questions_by_id.keys():
            raise serializers.ValidationError("Submit a response for every survey question.")

        saved_answers = []
        with transaction.atomic():
            for item in answers_data:
                q_id_str = str(item["question_id"])
                question = questions_by_id[q_id_str]
                selected_options = item.get("selected_options", [])
                text_response = item.get("text_response", "").strip()

                # Update or create answer (guarantees idempotency)
                answer, _ = SurveyAnswer.objects.update_or_create(
                    question=question,
                    defaults={
                        "selected_options": selected_options,
                        "text_response": text_response,
                    }
                )
                saved_answers.append(answer)

            if session.status == LearningSession.Status.SURVEY_PENDING:
                session.status = LearningSession.Status.IN_PROGRESS
                session.save(update_fields=["status", "updated_at"])

            # Sync baseline preferences to LearnerProfile if present
            self._sync_profile_preferences(session.user, saved_answers)

        return saved_answers

    def _sync_profile_preferences(self, user, answers):
        """Helper to sync initial preferences to LearnerProfile."""
        try:
            profile, _ = LearnerProfile.objects.get_or_create(user=user)
            for ans in answers:
                key = ans.question.question_key
                options = ans.selected_options
                if not options:
                    continue
                first_opt = options[0].lower()

                if key == "prior_knowledge":
                    if "beginner" in first_opt:
                        profile.knowledge_level = LearnerProfile.KnowledgeLevel.BEGINNER
                    elif "intermediate" in first_opt:
                        profile.knowledge_level = LearnerProfile.KnowledgeLevel.INTERMEDIATE
                    elif "advanced" in first_opt:
                        profile.knowledge_level = LearnerProfile.KnowledgeLevel.ADVANCED

                elif key == "preferred_difficulty":
                    if "gentle" in first_opt or "beginner" in first_opt:
                        profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.BEGINNER
                    elif "balanced" in first_opt or "moderate" in first_opt:
                        profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.INTERMEDIATE
                    elif "intense" in first_opt or "advanced" in first_opt:
                        profile.preferred_difficulty = LearnerProfile.PreferredDifficulty.ADVANCED

                elif key == "explanation_style":
                    if "code-first" in first_opt:
                        profile.explanation_style = LearnerProfile.ExplanationStyle.CODE_FIRST
                    elif "conceptual" in first_opt:
                        profile.explanation_style = LearnerProfile.ExplanationStyle.CONCEPTUAL
                    elif "visual" in first_opt:
                        profile.explanation_style = LearnerProfile.ExplanationStyle.VISUAL
                    elif "problem" in first_opt:
                        profile.explanation_style = LearnerProfile.ExplanationStyle.ANALOGY

                elif key == "career_stage":
                    if "early-year" in first_opt:
                        profile.career_stage = LearnerProfile.CareerStage.EARLY_STUDENT
                    elif "final-year" in first_opt:
                        profile.career_stage = LearnerProfile.CareerStage.FINAL_YEAR
                    elif "recent graduate" in first_opt:
                        profile.career_stage = LearnerProfile.CareerStage.RECENT_GRAD
                    elif "working professional" in first_opt:
                        profile.career_stage = LearnerProfile.CareerStage.PROFESSIONAL
                    elif "career switcher" in first_opt:
                        profile.career_stage = LearnerProfile.CareerStage.CAREER_SWITCHER

            profile.save()
        except Exception:
            pass  # Do not block survey submission if profile sync fails


# ---------------------------------------------------------------------------
# Phase 8: Learning Plan, Modules, Lessons, and Quizzes
# ---------------------------------------------------------------------------

from apps.learning.models import (
    LearningPlan, LearningModule, Lesson, Citation,
    Quiz, QuizQuestion, QuizOption, QuizAttempt, LearningFeedback,
)


class CitationSerializer(serializers.ModelSerializer):
    source_title = serializers.CharField(source="source.title", read_only=True)
    source_url = serializers.CharField(source="source.url", read_only=True)

    class Meta:
        model = Citation
        fields = ["id", "source_id", "source_title", "source_url", "claim_text", "inline_ref_id"]


class LessonSerializer(serializers.ModelSerializer):
    citations = CitationSerializer(many=True, read_only=True)

    class Meta:
        model = Lesson
        fields = [
            "id", "module_id", "title", "content_markdown", "mermaid_diagram",
            "practical_exercise", "order", "is_completed", "completed_at", "citations",
        ]


class QuizOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizOption
        fields = ["id", "option_text", "order"]


class QuizQuestionSerializer(serializers.ModelSerializer):
    options = QuizOptionSerializer(many=True, read_only=True)

    class Meta:
        model = QuizQuestion
        # Intentionally omitting correct_option_index and explanation to prevent cheating
        fields = ["id", "question_text", "options", "order"]


class QuizSerializer(serializers.ModelSerializer):
    questions = QuizQuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Quiz
        fields = ["id", "module_id", "questions"]


class LearningModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningModule
        fields = ["id", "plan_id", "title", "description", "order", "estimated_minutes", "is_completed"]


class LearningPlanSerializer(serializers.ModelSerializer):
    modules = LearningModuleSerializer(many=True, read_only=True)

    class Meta:
        model = LearningPlan
        fields = ["id", "session_id", "title", "description", "total_modules", "estimated_hours", "modules", "created_at"]


# ---------------------------------------------------------------------------
# Phase 8.4: Learning Progress
# ---------------------------------------------------------------------------

class SessionProgressSerializer(serializers.Serializer):
    """Read-only computed progress for a LearningSession."""
    total_modules = serializers.IntegerField()
    completed_modules = serializers.IntegerField()
    total_lessons = serializers.IntegerField()
    completed_lessons = serializers.IntegerField()
    progress_percentage = serializers.FloatField()


# ---------------------------------------------------------------------------
# Phase 9: Quiz Attempt Persistence
# ---------------------------------------------------------------------------

class QuizAnswerItemSerializer(serializers.Serializer):
    """A single question/option pair in a quiz submission."""
    question_id = serializers.UUIDField(required=True)
    option_id = serializers.UUIDField(required=True)


class SubmitQuizSerializer(serializers.Serializer):
    """Validates a quiz submission payload using option IDs (not array indexes)."""
    answers = serializers.ListField(
        child=QuizAnswerItemSerializer(),
        allow_empty=False,
    )

    def validate_answers(self, value):
        if not value:
            raise serializers.ValidationError("Answers list cannot be empty.")
        return value


class QuizAttemptSerializer(serializers.ModelSerializer):
    """Serializer for a persisted QuizAttempt record."""
    class Meta:
        model = QuizAttempt
        fields = [
            "id", "quiz_id", "score", "total_questions", "correct_answers",
            "passed", "attempted_at",
        ]
        read_only_fields = fields


# ---------------------------------------------------------------------------
# Phase 10: Post-Learning Feedback
# ---------------------------------------------------------------------------

class LearningFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningFeedback
        fields = [
            "id", "session_id",
            "rating", "difficulty_rating", "clarity_rating",
            "wants_more_examples", "wants_more_diagrams", "wants_more_practical",
            "too_much_theory", "wants_simpler_explanations",
            "free_text_feedback",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "session_id", "created_at", "updated_at"]

    def validate_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value

    def validate_clarity_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Clarity rating must be between 1 and 5.")
        return value
