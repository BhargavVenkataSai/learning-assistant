from rest_framework import serializers
from apps.profiles.models import LearnerProfile, LearnerPreferenceHistory


class LearnerProfileSerializer(serializers.ModelSerializer):
    """
    Serializer for the LearnerProfile model.
    """
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = LearnerProfile
        fields = [
            "id",
            "username",
            "email",
            "career_stage",
            "knowledge_level",
            "preferred_difficulty",
            "explanation_style",
            "learning_goal",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class LearnerPreferenceHistorySerializer(serializers.ModelSerializer):
    """
    Serializer for the append-only LearnerPreferenceHistory audit log.
    """
    session_topic = serializers.CharField(source="session.topic", read_only=True, default=None)

    class Meta:
        model = LearnerPreferenceHistory
        fields = [
            "id",
            "preference_key",
            "old_value",
            "new_value",
            "source",
            "session",
            "session_topic",
            "reason",
            "created_at",
        ]
        read_only_fields = fields
