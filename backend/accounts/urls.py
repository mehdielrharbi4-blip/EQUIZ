"""
Configuration des URLs pour l'application accounts.

Définit les routes de l'API d'authentification.
"""

from django.urls import path

from .views import MeView, HealthAuthView
from .admin_users import AdminUsersView, AdminUserActionView

app_name = "accounts"

urlpatterns = [
    path("admin/users/", AdminUsersView.as_view(), name="admin-users"),
    path("admin/users/<uuid:user_id>/", AdminUserActionView.as_view(), name="admin-user-action"),
    # Endpoint principal : profil utilisateur connecté
    path("auth/me/", MeView.as_view(), name="me"),

    # Health check optionnel pour l'auth
    path("auth/health/", HealthAuthView.as_view(), name="auth-health"),
]