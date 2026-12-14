from django.urls import path
from apps.research.views import (
    GenerateResearchPlanView,
    ResearchPlanDetailView,
    StartResearchView,
    ResearchSourceListView,
    ResearchSourceDetailView,
)

# Mounted under /api/learning-sessions/ in config/urls.py
urlpatterns = [
    path("<uuid:id>/research/plan/", GenerateResearchPlanView.as_view(), name="session-research-plan-generate"),
    path("<uuid:id>/research/plan/detail/", ResearchPlanDetailView.as_view(), name="session-research-plan-detail"),
    path("<uuid:id>/research/", StartResearchView.as_view(), name="session-research-start"),
    path("<uuid:id>/research/sources/", ResearchSourceListView.as_view(), name="session-research-list"),
    path("<uuid:id>/research/sources/<uuid:source_id>/", ResearchSourceDetailView.as_view(), name="session-research-detail"),
]
