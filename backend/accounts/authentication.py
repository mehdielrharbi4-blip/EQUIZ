"""
Authentification DRF pour JWT Supabase.

Ce module implémente une classe d'authentification DRF personnalisée
qui vérifie les JWT Supabase via le service jwt_service.
"""

import logging
from typing import Optional, Tuple

from rest_framework import authentication, exceptions

from .exceptions import ServiceUnavailable
from .jwt_service import (
    JWTClaims,
    JWTVerificationError,
    JWKSUnavailableError,
    verify_supabase_jwt,
)
from .models import User

logger = logging.getLogger(__name__)


class SupabaseJWTAuthentication(authentication.BaseAuthentication):
    """Authentification DRF via JWT Supabase Auth.

    Cette classe implémente l'interface BaseAuthentication de DRF.
    Elle extrait le token Bearer de l'en-tête Authorization,
    le vérifie via jwt_service.verify_supabase_jwt(),
    et retourne l'utilisateur local correspondant (via auth_user_id).

    Caractéristiques :
    - Header attendu: Authorization: Bearer <token>
    - Vérification cryptographique ES256 via JWKS
    - Mapping sub (UUID Supabase) -> User local via auth_user_id
    - Refus tokens anon, service_role, malformés, expirés
    - Gestion erreurs JWKS (503) distincte des tokens invalides (401)
    """

    www_authenticate_realm = "api"
    keyword = "Bearer"

    def authenticate(self, request) -> Optional[Tuple[User, JWTClaims]]:
        """Authentifie la requête via JWT Supabase.

        Args:
            request: Requête DRF/HttpRequest

        Returns:
            Tuple (User, JWTClaims) si authentification réussie
            None si pas de token (laisser autre authentification essayer)

        Raises:
            AuthenticationFailed: Token invalide, expiré, ou utilisateur introuvable
            ServiceUnavailable: Service JWKS indisponible
        """
        auth_header = authentication.get_authorization_header(request).split()

        if not auth_header:
            return None

        if len(auth_header) != 2:
            raise exceptions.AuthenticationFailed(
                "En-tête Authorization invalide. Format attendu: 'Bearer <token>'",
                code="INVALID_AUTH_HEADER",
            )

        if auth_header[0].lower() != self.keyword.lower().encode():
            raise exceptions.AuthenticationFailed(
                f"Type d'authentification non supporté. Attendu: {self.keyword}",
                code="UNSUPPORTED_AUTH_TYPE",
            )

        try:
            token = auth_header[1].decode("ascii")
        except UnicodeDecodeError as exc:
            raise exceptions.AuthenticationFailed(
                "Token Bearer malformé", code="INVALID_TOKEN",
            ) from exc

        if not token or len(token) > 8192:
            raise exceptions.AuthenticationFailed(
                "Token manquant ou trop volumineux",
                code="INVALID_TOKEN",
            )

        try:
            claims = verify_supabase_jwt(token)
        except JWKSUnavailableError as e:
            logger.warning(f"JWKS unavailable during authentication: {e}")
            # Lever une exception spéciale qui sera interceptée par DRF pour retourner 503
            # Propager le code d'erreur original (JWKS_UNAVAILABLE)
            raise ServiceUnavailable("Service d'authentification temporairement indisponible", code=e.error_code)
        except JWTVerificationError as e:
            logger.debug(f"JWT verification failed: {e.error_code} - {e}")
            raise exceptions.AuthenticationFailed(
                str(e),
                code=e.error_code,
            ) from e

        # Récupérer l'utilisateur local via auth_user_id (sub = UUID Supabase)
        try:
            user = User.objects.select_related().get(auth_user_id=claims.sub)
        except User.DoesNotExist:
            logger.warning(f"User not found for auth_user_id: {claims.sub}")
            raise exceptions.AuthenticationFailed(
                "Utilisateur non trouvé dans l'application",
                code="USER_NOT_FOUND",
            )

        # Vérifier que l'utilisateur est actif (statut ACTIF)
        if user.statut != User.Statut.ACTIF:
            logger.warning(f"Authentication attempt for non-active user: {user.id} (statut={user.statut})")
            raise exceptions.AuthenticationFailed(
                "Compte utilisateur inactif ou désactivé",
                code="USER_INACTIVE",
            )

        # Attacher les claims à la requête pour utilisation ultérieure (permissions, etc.)
        request.auth = claims
        request.jwt_claims = claims

        return (user, claims)

    def authenticate_header(self, request) -> str:
        """Retourne la valeur du header WWW-Authenticate pour les réponses 401."""
        return f'{self.keyword} realm="{self.www_authenticate_realm}"'
