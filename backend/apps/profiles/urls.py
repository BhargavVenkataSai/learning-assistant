from django.urls import path
from apps.profiles.views import (
    LearnerProfileView, LearnerPreferenceHistoryView, StudyProgressView, StudySummaryView,
)

urlpatterns = [
    path("learner/", LearnerProfileView.as_view(), name="profile-learner"),
    path("progress/", StudyProgressView.as_view(), name="profile-progress"),
    path("study-summary/", StudySummaryView.as_view(), name="profile-study-summary"),
    path("preference-history/", LearnerPreferenceHistoryView.as_view(), name="profile-preference-history"),
]
