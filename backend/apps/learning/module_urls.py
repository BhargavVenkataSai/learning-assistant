from django.urls import path
from apps.learning.views import (
    GenerateLessonView,
    LessonDetailView,
    CompleteModuleView,
    GenerateQuizView,
    QuizDetailView,
    SubmitQuizView,
    QuizAttemptListView,
)

urlpatterns = [
    path("<uuid:module_id>/lesson/generate/", GenerateLessonView.as_view(), name="module-lesson-generate"),
    path("<uuid:module_id>/lesson/", LessonDetailView.as_view(), name="module-lesson-detail"),
    path("<uuid:module_id>/complete/", CompleteModuleView.as_view(), name="module-complete"),
    path("<uuid:module_id>/quiz/generate/", GenerateQuizView.as_view(), name="module-quiz-generate"),
    path("<uuid:module_id>/quiz/", QuizDetailView.as_view(), name="module-quiz-detail"),
    path("<uuid:module_id>/quiz/submit/", SubmitQuizView.as_view(), name="module-quiz-submit"),
    path("<uuid:module_id>/quiz/attempts/", QuizAttemptListView.as_view(), name="module-quiz-attempts"),
]
