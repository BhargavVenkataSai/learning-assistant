from rest_framework import serializers
from apps.research.models import ResearchSource, ResearchPlan


class ResearchSourceSerializer(serializers.ModelSerializer):
    source_type_display = serializers.CharField(source="get_source_type_display", read_only=True)

    class Meta:
        model = ResearchSource
        fields = [
            "id",
            "session_id",
            "source_type",
            "source_type_display",
            "title",
            "url",
            "author",
            "published_date",
            "retrieved_at",
            "summary",
            "metadata",
            "relevance_score",
        ]
        read_only_fields = fields


class ResearchPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchPlan
        fields = [
            "id",
            "session_id",
            "focus_areas",
            "web_queries",
            "academic_queries",
            "video_queries",
            "learner_level",
            "created_at",
        ]
        read_only_fields = fields
