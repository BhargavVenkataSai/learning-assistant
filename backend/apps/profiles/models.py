from django.conf import settings
from django.db import models
import uuid


class LearnerProfile(models.Model):
    """
    Persistent learner profile model storing baseline learning preferences.
    """
    class CareerStage(models.TextChoices):
        EARLY_STUDENT = "EARLY_STUDENT", "Early-Year Student"
        FINAL_YEAR = "FINAL_YEAR", "Final-Year Student"
        RECENT_GRAD = "RECENT_GRAD", "Recent Graduate / Job Seeker"
        PROFESSIONAL = "PROFESSIONAL", "Working Professional"
        CAREER_SWITCHER = "CAREER_SWITCHER", "Career Switcher into Tech"

    class KnowledgeLevel(models.TextChoices):
        BEGINNER = "BEGINNER", "Beginner"
        INTERMEDIATE = "INTERMEDIATE", "Intermediate"
        ADVANCED = "ADVANCED", "Advanced"

    class PreferredDifficulty(models.TextChoices):
        BEGINNER = "BEGINNER", "Beginner / Gentle"
        INTERMEDIATE = "INTERMEDIATE", "Intermediate / Balanced"
        ADVANCED = "ADVANCED", "Advanced / Rigorous"

    class ExplanationStyle(models.TextChoices):
        CONCEPTUAL = "CONCEPTUAL", "Conceptual & Principle-Driven"
        CODE_FIRST = "CODE_FIRST", "Code-First & Hands-On"
        VISUAL = "VISUAL", "Visual & Diagram-Focused"
        ANALOGY = "ANALOGY", "Analogy & Real-World Metaphors"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="learner_profile"
    )
    career_stage = models.CharField(
        max_length=50,
        choices=CareerStage.choices,
        default=CareerStage.EARLY_STUDENT
    )
    knowledge_level = models.CharField(
        max_length=50,
        choices=KnowledgeLevel.choices,
        default=KnowledgeLevel.BEGINNER
    )
    preferred_difficulty = models.CharField(
        max_length=50,
        choices=PreferredDifficulty.choices,
        default=PreferredDifficulty.BEGINNER
    )
    explanation_style = models.CharField(
        max_length=50,
        choices=ExplanationStyle.choices,
        default=ExplanationStyle.CONCEPTUAL
    )
    learning_goal = models.TextField(
        blank=True,
        default="",
        help_text="Primary long-term learning or career goal."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Learner Profile"
        verbose_name_plural = "Learner Profiles"

    def __str__(self):
        return f"{self.user.username}'s Learner Profile"


class LearnerPreferenceHistory(models.Model):
    """
    Phase 11: Append-only audit log of learner preference changes.

    Every actual change to a LearnerProfile preference field creates exactly
    one history record. Records are never updated or deleted (append-only).
    """
    class Source(models.TextChoices):
        SURVEY = "SURVEY", "Survey"
        FEEDBACK = "FEEDBACK", "Feedback"
        QUIZ_PERFORMANCE = "QUIZ_PERFORMANCE", "Quiz Performance"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="preference_history"
    )
    # Name of the changed LearnerProfile field, e.g. "preferred_difficulty"
    preference_key = models.CharField(max_length=50)
    old_value = models.CharField(max_length=50, blank=True, default="")
    new_value = models.CharField(max_length=50)
    source = models.CharField(
        max_length=30,
        choices=Source.choices,
    )
    # Optional related learning session when the change came from a session
    session = models.ForeignKey(
        "learning.LearningSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="preference_history",
    )
    # Human-readable explanation of the evidence that triggered the change
    reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Learner Preference History"
        verbose_name_plural = "Learner Preference Histories"
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.user.username}: {self.preference_key} "
            f"{self.old_value or '(unset)'} -> {self.new_value} ({self.source})"
        )
