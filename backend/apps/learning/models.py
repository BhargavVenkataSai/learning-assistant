import uuid
from django.conf import settings
from django.db import models


class LearningSession(models.Model):
    """
    Persistent learning session representing a specific topic learning engagement.
    """
    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        SURVEY_PENDING = "SURVEY_PENDING", "Survey Pending"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="learning_sessions"
    )
    topic = models.CharField(max_length=255, help_text="Subject or topic to learn.")
    objective = models.TextField(blank=True, default="", help_text="Specific learning or career objective.")
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.SURVEY_PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Learning Session"
        verbose_name_plural = "Learning Sessions"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.status}] {self.topic} ({self.user.username})"


class Survey(models.Model):
    """
    Personalized survey attached to a LearningSession.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.OneToOneField(
        LearningSession,
        on_delete=models.CASCADE,
        related_name="survey"
    )
    topic = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Survey"
        verbose_name_plural = "Surveys"

    def __str__(self):
        return f"Survey for '{self.topic}' (Session: {self.session_id})"


class SurveyQuestion(models.Model):
    """
    Individual question within a Survey.
    """
    class QuestionType(models.TextChoices):
        SINGLE_CHOICE = "SINGLE_CHOICE", "Single Choice"
        MULTI_CHOICE = "MULTI_CHOICE", "Multiple Choice"
        TEXT = "TEXT", "Text Input"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    survey = models.ForeignKey(
        Survey,
        on_delete=models.CASCADE,
        related_name="questions"
    )
    question_key = models.CharField(
        max_length=50,
        help_text="Machine-readable identifier for the question (e.g. prior_knowledge)"
    )
    question_text = models.TextField()
    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.SINGLE_CHOICE
    )
    options = models.JSONField(
        default=list,
        blank=True,
        help_text="List of choices for SINGLE_CHOICE or MULTI_CHOICE questions."
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Survey Question"
        verbose_name_plural = "Survey Questions"
        ordering = ["order"]
        unique_together = ("survey", "question_key")

    def __str__(self):
        return f"{self.order + 1}. {self.question_key}: {self.question_text[:50]}"


class SurveyAnswer(models.Model):
    """
    User's response to an individual SurveyQuestion.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.ForeignKey(
        SurveyQuestion,
        on_delete=models.CASCADE,
        related_name="answers"
    )
    selected_options = models.JSONField(
        default=list,
        blank=True,
        help_text="Selected option strings for choice-based questions."
    )
    text_response = models.TextField(
        blank=True,
        default="",
        help_text="Free-form text response for text questions or open comments."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Survey Answer"
        verbose_name_plural = "Survey Answers"
        unique_together = ("question",)

    def __str__(self):
        return f"Answer to {self.question.question_key}: {self.selected_options or self.text_response[:30]}"


class LearningPlan(models.Model):
    """
    Personalized curriculum structure containing modules.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.OneToOneField(
        LearningSession,
        on_delete=models.CASCADE,
        related_name="plan"
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    total_modules = models.PositiveIntegerField(default=0)
    estimated_hours = models.FloatField(default=1.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Learning Plan"
        verbose_name_plural = "Learning Plans"

    def __str__(self):
        return f"Plan: {self.title} (Session {self.session_id})"


class LearningModule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(
        LearningPlan,
        on_delete=models.CASCADE,
        related_name="modules"
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    order = models.PositiveIntegerField(default=0)
    estimated_minutes = models.PositiveIntegerField(default=30)
    is_completed = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Learning Module"
        verbose_name_plural = "Learning Modules"
        ordering = ["order"]

    def __str__(self):
        return f"Module {self.order}: {self.title}"


class Lesson(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module = models.ForeignKey(
        LearningModule,
        on_delete=models.CASCADE,
        related_name="lesson_set"
    )
    title = models.CharField(max_length=255)
    content_markdown = models.TextField()
    mermaid_diagram = models.TextField(blank=True, default="")
    practical_exercise = models.TextField(blank=True, default="")
    order = models.PositiveIntegerField(default=0)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Lesson"
        verbose_name_plural = "Lessons"
        ordering = ["order"]

    def __str__(self):
        return f"Lesson: {self.title}"


class Citation(models.Model):
    """
    Links a specific inline reference in a lesson back to its ResearchSource.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="citations"
    )
    source = models.ForeignKey(
        "research.ResearchSource",
        on_delete=models.CASCADE,
        related_name="citations"
    )
    claim_text = models.TextField(blank=True, default="")
    inline_ref_id = models.CharField(max_length=50)  # e.g. "1" or "source_a"

    class Meta:
        verbose_name = "Citation"
        verbose_name_plural = "Citations"


class Quiz(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module = models.OneToOneField(
        LearningModule,
        on_delete=models.CASCADE,
        related_name="quiz"
    )

    class Meta:
        verbose_name = "Quiz"
        verbose_name_plural = "Quizzes"


class QuizQuestion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="questions"
    )
    question_text = models.TextField()
    correct_option_index = models.PositiveIntegerField(default=0)
    explanation = models.TextField(blank=True, default="")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Quiz Question"
        verbose_name_plural = "Quiz Questions"
        ordering = ["order"]


class QuizOption(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.CASCADE,
        related_name="options"
    )
    option_text = models.CharField(max_length=500)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Quiz Option"
        verbose_name_plural = "Quiz Options"
        ordering = ["order"]


# ---------------------------------------------------------------------------
# Phase 9: Quiz Attempt Persistence
# ---------------------------------------------------------------------------

class QuizAttempt(models.Model):
    """
    Persistent record of a user's quiz submission for a module.
    Multiple attempts are allowed; each is recorded.
    """
    PASS_THRESHOLD = 0.7  # 70%

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="attempts"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_attempts"
    )
    score = models.PositiveIntegerField(default=0, help_text="Number of correct answers.")
    total_questions = models.PositiveIntegerField(default=0)
    correct_answers = models.PositiveIntegerField(default=0)
    passed = models.BooleanField(default=False)
    # Stores {question_id: option_id} mapping of submitted answers
    user_answers = models.JSONField(default=dict)
    attempted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Quiz Attempt"
        verbose_name_plural = "Quiz Attempts"
        ordering = ["-attempted_at"]
        indexes = [
            models.Index(fields=["quiz", "user"]),
        ]

    def __str__(self):
        return f"Attempt by {self.user.username} on Quiz {self.quiz_id}: {self.score}/{self.total_questions}"


# ---------------------------------------------------------------------------
# Phase 10: Post-Learning Feedback
# ---------------------------------------------------------------------------

class LearningFeedback(models.Model):
    """
    Post-learning review submitted by the user after completing a learning session.
    Raw evidence for future learner-memory phases.
    """
    class RatingChoices(models.IntegerChoices):
        ONE = 1, "1 - Very Poor"
        TWO = 2, "2 - Poor"
        THREE = 3, "3 - Average"
        FOUR = 4, "4 - Good"
        FIVE = 5, "5 - Excellent"

    class DifficultyChoices(models.TextChoices):
        TOO_EASY = "TOO_EASY", "Too Easy"
        JUST_RIGHT = "JUST_RIGHT", "Just Right"
        TOO_HARD = "TOO_HARD", "Too Hard"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.OneToOneField(
        LearningSession,
        on_delete=models.CASCADE,
        related_name="feedback"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="learning_feedback"
    )
    # Overall satisfaction 1-5
    rating = models.IntegerField(
        choices=RatingChoices.choices,
        help_text="Overall satisfaction rating 1-5."
    )
    # Difficulty assessment
    difficulty_rating = models.CharField(
        max_length=20,
        choices=DifficultyChoices.choices,
        default=DifficultyChoices.JUST_RIGHT,
    )
    # Clarity 1-5
    clarity_rating = models.IntegerField(
        choices=RatingChoices.choices,
        default=RatingChoices.THREE,
        help_text="Clarity of explanations 1-5."
    )
    # What would improve learning
    wants_more_examples = models.BooleanField(default=False)
    wants_more_diagrams = models.BooleanField(default=False)
    wants_more_practical = models.BooleanField(default=False)
    too_much_theory = models.BooleanField(default=False)
    wants_simpler_explanations = models.BooleanField(default=False)
    # Free-text
    free_text_feedback = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Learning Feedback"
        verbose_name_plural = "Learning Feedback"

    def __str__(self):
        return f"Feedback for Session {self.session_id} by {self.user.username}"
