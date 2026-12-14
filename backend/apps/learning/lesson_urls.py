from django.urls import path
from apps.learning.views import CompleteLessonView

urlpatterns = [
    path("<uuid:lesson_id>/complete/", CompleteLessonView.as_view(), name="lesson-complete"),
]
