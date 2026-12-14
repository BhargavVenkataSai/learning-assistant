from django.contrib import admin
from apps.profiles.models import LearnerProfile


@admin.register(LearnerProfile)
class LearnerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "career_stage", "knowledge_level", "preferred_difficulty", "explanation_style", "updated_at")
    list_filter = ("career_stage", "knowledge_level", "preferred_difficulty", "explanation_style")
    search_fields = ("user__username", "user__email")
