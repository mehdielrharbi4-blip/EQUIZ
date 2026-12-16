
from django.contrib import admin
from django.urls import path, include

from .views import health


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/", include("accounts.urls")),
    path("api/", include("academics.urls")),
]
