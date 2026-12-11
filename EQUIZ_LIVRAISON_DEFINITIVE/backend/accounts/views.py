"""
Vues pour l'API d'authentification E-QUIZ.

Ce module implémente l'endpoint GET /api/auth/me/ qui retourne
les informations de l'utilisateur actuellement authentifié.
"""

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .authentication import SupabaseJWTAuthentication
from .permissions import IsActiveUser
from .serializers import UserMeSerializer
from .models import User


@method_decorator(never_cache, name="dispatch")
class MeView(APIView):
    """Endpoint GET /api/auth/me/ - Profil de l'utilisateur connecté.

    Retourne les informations de l'utilisateur authentifié via JWT Supabase.
    Nécessite un token Bearer valide dans l'en-tête Authorization.

    Réponses :
    - 200 : Succès - retourne les données utilisateur
    - 401 : Token invalide, expiré, ou utilisateur introuvable/inactif
    - 503 : Service JWKS indisponible
    """

    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request):
        """Retourne le profil de l'utilisateur connecté."""
        user = request.user
        # Optional login portal constraint; ordinary session/profile reads are unchanged.
        roles = request.query_params.getlist("expected_role")
        if roles:
            if len(roles) != 1 or roles[0] not in User.Role.values:
                return Response({"code": "INVALID_LOGIN_ROLE"}, status=status.HTTP_400_BAD_REQUEST)
            if user.role != roles[0]:
                return Response({"code": "LOGIN_ROLE_MISMATCH"}, status=status.HTTP_403_FORBIDDEN)

        # Sérialiser avec le contexte de requête pour inclure les claims JWT
        serializer = UserMeSerializer(user, context={"request": request})

        return Response(serializer.data, status=status.HTTP_200_OK)


class HealthAuthView(APIView):
    """Endpoint de santé pour l'authentification (optionnel).

    Peut être utilisé pour vérifier que le service d'authentification
    est opérationnel sans nécessiter de token.
    """

    authentication_classes = []  # Pas d'auth requise
    permission_classes = []      # Pas de permission requise

    def get(self, request):
        """Vérification de santé du service d'authentification."""
        return Response(
            {
                "status": "ok",
                "service": "authentication",
                "message": "Service d'authentification opérationnel",
            },
            status=status.HTTP_200_OK,
        )
