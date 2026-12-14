from django.contrib import admin
from apps.learning.models import LearningSession, Survey, SurveyQuestion, SurveyAnswer


class SurveyQuestionInline(admin.TabularInline):
    model = SurveyQuestion
    extra = 0
    fields = ("order", "question_key", "question_type", "question_text")


class SurveyAnswerInline(admin.TabularInline):
    model = SurveyAnswer
    extra = 0
    fields = ("selected_options", "text_response", "created_at")
    readonly_fields = ("created_at",)


@admin.register(LearningSession)
class LearningSessionAdmin(admin.ModelAdmin):
    list_display = ("topic", "user", "status", "created_at", "updated_at")
    list_filter = ("status", "created_at")
    search_fields = ("topic", "objective", "user__username", "user__email")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    list_display = ("topic", "session", "created_at")
    search_fields = ("topic", "session__id")
    inlines = [SurveyQuestionInline]


@admin.register(SurveyQuestion)
class SurveyQuestionAdmin(admin.ModelAdmin):
    list_display = ("order", "question_key", "question_type", "survey")
    list_filter = ("question_type",)
    search_fields = ("question_key", "question_text")
    inlines = [SurveyAnswerInline]


@admin.register(SurveyAnswer)
class SurveyAnswerAdmin(admin.ModelAdmin):
    list_display = ("question", "selected_options", "created_at")
    readonly_fields = ("created_at",)
