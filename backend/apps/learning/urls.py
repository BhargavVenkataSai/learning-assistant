from django.urls import path
from apps.learning.views import (
    LearningSessionListCreateView,
    LearningSessionDetailView,
    LearningSessionSurveyView,
    SubmitSurveyView,
    GenerateLearningPlanView,
    LearningPlanDetailView,
    SessionProgressView,
    LearningFeedbackView,
)

urlpatterns = [
    path("", LearningSessionListCreateView.as_view(), name="session-list-create"),
    path("<uuid:id>/", LearningSessionDetailView.as_view(), name="session-detail"),
    path("<uuid:id>/survey/", LearningSessionSurveyView.as_view(), name="session-survey"),
    path("<uuid:id>/survey/submit/", SubmitSurveyView.as_view(), name="session-survey-submit"),
    path("<uuid:id>/plan/generate/", GenerateLearningPlanView.as_view(), name="session-plan-generate"),
    path("<uuid:id>/plan/", LearningPlanDetailView.as_view(), name="session-plan-detail"),
    path("<uuid:id>/progress/", SessionProgressView.as_view(), name="session-progress"),
    path("<uuid:id>/feedback/", LearningFeedbackView.as_view(), name="session-feedback"),
]
