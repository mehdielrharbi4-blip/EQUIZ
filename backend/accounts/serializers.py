"""
Sérialiseurs pour l'API d'authentification E-QUIZ.

Ce module définit les sérialiseurs pour l'endpoint /api/auth/me/
et les réponses liées à l'authentification.
"""

from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from .models import User
from .jwt_service import JWTClaims


class UserMeSerializer(serializers.ModelSerializer):
    """Contrat métier stable du profil authentifié (sans identifiants techniques)."""

    role = serializers.ChoiceField(choices=User.Role.choices, read_only=True)
    statut = serializers.ChoiceField(choices=User.Statut.choices, read_only=True)
    langue_interface = serializers.ChoiceField(choices=User.Langue.choices, read_only=True)
    theme_interface = serializers.ChoiceField(choices=User.Theme.choices, read_only=True)
    aal = serializers.SerializerMethodField()
    mfa_required = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "nom", "prenom", "email", "role", "statut",
            "langue_interface", "theme_interface", "aal", "mfa_required",
        )
        read_only_fields = fields

    def get_aal(self, instance):
        request = self.context.get("request")
        claims = getattr(request, "jwt_claims", None)
        aal = getattr(claims, "aal", None)
        if aal not in ("aal1", "aal2"):
            raise AuthenticationFailed(
                "Niveau d'authentification non confirmé.",
                code="INVALID_AAL",
            )
        return aal

    def get_mfa_required(self, instance):
        return instance.role == User.Role.ADMIN and self.get_aal(instance) != "aal2"


class AuthErrorResponseSerializer(serializers.Serializer):
    """Sérialiseur pour les réponses d'erreur d'authentification standardisées."""

    detail = serializers.CharField()
    code = serializers.CharField()
    http_status = serializers.IntegerField()

    class Meta:
        fields = ["detail", "code", "http_status"]


class TokenInfoSerializer(serializers.Serializer):
    """Sérialiseur pour les informations de token (debug/admin)."""

    sub = serializers.UUIDField()
    session_id = serializers.UUIDField()
    role = serializers.CharField()
    is_anonymous = serializers.BooleanField()
    aal = serializers.CharField()
    iss = serializers.URLField()
    aud = serializers.CharField()
    exp = serializers.IntegerField()
    iat = serializers.IntegerField()
    nbf = serializers.IntegerField(allow_null=True, required=False)

    @classmethod
    def from_claims(cls, claims: JWTClaims) -> "TokenInfoSerializer":
        """Crée une instance à partir de JWTClaims."""
        return cls(data={
            "sub": claims.sub,
            "session_id": claims.session_id,
            "role": claims.role,
            "is_anonymous": claims.is_anonymous,
            "aal": claims.aal,
            "iss": claims.iss,
            "aud": claims.aud,
            "exp": claims.exp,
            "iat": claims.iat,
            "nbf": claims.nbf,
        })
