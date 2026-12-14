"""
URL configuration for Learning Assistant project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.users.urls")),
    path("api/profile/", include("apps.profiles.urls")),
    path("api/learning-sessions/", include("apps.learning.urls")),
    path("api/learning-sessions/", include("apps.research.urls")),
    path("api/modules/", include("apps.learning.module_urls")),
    path("api/lessons/", include("apps.learning.lesson_urls")),
]
