"""
ResearchSource and ResearchPlan models for the Learning Assistant AI platform.
"""
import uuid
from django.db import models
from apps.learning.models import LearningSession


class ResearchSource(models.Model):
    """
    A single research source gathered for a LearningSession.
    PostgreSQL is the authoritative source; ChromaDB is only the retrieval layer.
    """
    class SourceType(models.TextChoices):
        WIKIPEDIA = "WIKIPEDIA", "Wikipedia"
        ARXIV = "ARXIV", "arXiv"
        WEB_APIFY = "WEB_APIFY", "Web (Apify)"
        VIDEO_APIFY = "VIDEO_APIFY", "Video (Apify)"
        # Used only in DEBUG mode when real credentials are absent
        WEB_APIFY_MOCK = "WEB_APIFY_MOCK", "Web (Mock)"
        VIDEO_APIFY_MOCK = "VIDEO_APIFY_MOCK", "Video (Mock)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        LearningSession,
        on_delete=models.CASCADE,
        related_name="research_sources",
    )
    source_type = models.CharField(
        max_length=30,
        choices=SourceType.choices,
    )
    title = models.CharField(max_length=500)
    url = models.URLField(max_length=2000, blank=True, default="")
    author = models.TextField(blank=True, default="")
    published_date = models.DateField(null=True, blank=True)
    retrieved_at = models.DateTimeField(auto_now_add=True)
    summary = models.TextField(blank=True, default="")
    raw_content = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    relevance_score = models.FloatField(default=0.0)

    class Meta:
        verbose_name = "Research Source"
        verbose_name_plural = "Research Sources"
        ordering = ["-relevance_score", "retrieved_at"]

    def __str__(self):
        return f"[{self.source_type}] {self.title[:60]} (Session: {self.session_id})"


class ResearchPlan(models.Model):
    """
    An AI-generated research plan that guides the research phase for a LearningSession.
    Produced by the Groq research planner from survey + profile context.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.OneToOneField(
        LearningSession,
        on_delete=models.CASCADE,
        related_name="research_plan",
    )
    focus_areas = models.JSONField(default=list)
    web_queries = models.JSONField(default=list)
    academic_queries = models.JSONField(default=list)
    video_queries = models.JSONField(default=list)
    learner_level = models.CharField(max_length=50, default="beginner")
    raw_plan = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Research Plan"
        verbose_name_plural = "Research Plans"

    def __str__(self):
        return f"Research Plan for Session {self.session_id}"
