"""
Tests pour l'authentification JWT Supabase (Phase 02.5.8).

Ce module contient les tests couvrant :
- JWKSClient : cache TTL, rafraîchissement, clés multiples, timeout
- verify_supabase_jwt : signature ES256, claims obligatoires, rejets (exp, iss, aud, alg, anon, service_role)
- SupabaseJWTAuthentication : header Bearer, mapping sub->User, utilisateur inactif/absent, erreurs JWKS
- Permissions : rôle ADMIN/TEACHER/STUDENT, composition des rôles
- Endpoint /api/auth/me/ : 200 OK, 401, 503
- Configuration DRF : classes par défaut, UNAUTHENTICATED_USER=None
"""

import time
import uuid
from unittest.mock import MagicMock, patch, PropertyMock
from datetime import datetime, timedelta, timezone

from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed

import jwt
from jwt import PyJWKClient, PyJWKClientError
from jwt.algorithms import ECAlgorithm
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

from .jwt_service import (
    JWTClaims,
    JWKSCache,
    JWTVerificationError,
    JWKSUnavailableError,
    verify_supabase_jwt,
    initialize_jwt_service,
    get_jwks_cache,
)
from .authentication import SupabaseJWTAuthentication
from .permissions import (
    IsAdminUser,
    IsTeacherUser,
    IsStudentUser,
    IsAdminOrTeacher,
    RolePermission,
    IsActiveUser,
    IsAuthenticatedAndActive,
    IsOwner,
    IsOwnerOrAdmin,
    role_required,
)
from .models import User


# ============================================================
# FIXTURES ET UTILITAIRES DE TEST
# ============================================================

def generate_ec_keypair():
    """Génère une paire de clés EC P-256 pour les tests."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    return private_pem, public_pem


def create_jwks(keys: list[dict]) -> dict:
    """Crée un JWKS valide à partir d'une liste de clés."""
    return {"keys": keys}


def public_key_to_jwk(public_pem: bytes, kid: str) -> dict:
    """Convertit une clé publique PEM en format JWK."""
    public_key = serialization.load_pem_public_key(public_pem)
    numbers = public_key.public_numbers()

    # Coordonnées X et Y en base64url sans padding
    def int_to_b64url(n: int) -> str:
        byte_length = (n.bit_length() + 7) // 8
        return jwt.utils.base64url_encode(n.to_bytes(byte_length, "big")).decode()

    return {
        "kty": "EC",
        "crv": "P-256",
        "x": int_to_b64url(numbers.x),
        "y": int_to_b64url(numbers.y),
        "kid": kid,
        "use": "sig",
        "alg": "ES256",
    }


def sign_token(claims: dict, private_pem: bytes, kid: str) -> str:
    """Signe un token JWT avec une clé privée EC."""
    private_key = serialization.load_pem_private_key(private_pem, password=None)
    return jwt.encode(
        claims,
        private_key,
        algorithm="ES256",
        headers={"kid": kid},
    )


class MockJWKSClient:
    """Mock du client JWKS pour tests unitaires."""

    def __init__(self, jwks: dict):
        self._jwks = jwks
        self._cache = {}

    def get_signing_key(self, kid: str):
        if kid in self._cache:
            return self._cache[kid]

        for key in self._jwks.get("keys", []):
            if key.get("kid") == kid:
                # Créer un objet de clé compatible PyJWT
                from jwt.algorithms import ECAlgorithm
                ec_key = ECAlgorithm.from_jwk(key)
                self._cache[kid] = ec_key
                return ec_key

        raise PyJWKClientError(f"Unable to find signing key for kid: {kid}")


# Clés de test globales
TEST_PRIVATE_KEY_1, TEST_PUBLIC_KEY_1 = generate_ec_keypair()
TEST_KID_1 = "test-key-1"
TEST_JWK_1 = public_key_to_jwk(TEST_PUBLIC_KEY_1, TEST_KID_1)

TEST_PRIVATE_KEY_2, TEST_PUBLIC_KEY_2 = generate_ec_keypair()
TEST_KID_2 = "test-key-2"
TEST_JWK_2 = public_key_to_jwk(TEST_PUBLIC_KEY_2, TEST_KID_2)

TEST_JWKS = create_jwks([TEST_JWK_1, TEST_JWK_2])

# Claims de base valides
BASE_CLAIMS = {
    "sub": str(uuid.uuid4()),
    "session_id": str(uuid.uuid4()),
    "role": "authenticated",
    "is_anonymous": False,
    "aal": "aal1",
    "iss": "https://test.supabase.co/auth/v1",
    "aud": "authenticated",
    "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
    "iat": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
}


# ============================================================
# TESTS JWKSCache
# ============================================================

class JWKSCacheTests(TestCase):
    """Tests pour la classe JWKSCache (singleton, TTL, thread-safety)."""

    def setUp(self):
        # Reset singleton pour chaque test
        JWKSCache._instance = None
        JWKSCache._initialized = False

    def test_singleton_pattern(self):
        """Le cache JWKS doit être un singleton."""
        cache1 = get_jwks_cache()
        cache2 = get_jwks_cache()
        self.assertIs(cache1, cache2)

    def test_configure_sets_jwks_client(self):
        """configure() initialise le client PyJWKClient interne."""
        cache = get_jwks_cache()
        cache.configure(
            jwks_url="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            cache_ttl=300,
            network_timeout=5,
        )
        self.assertIsNotNone(cache._jwks_client)

    def test_get_signing_key_before_configure_raises(self):
        """get_signing_key sans configure lève RuntimeError."""
        cache = get_jwks_cache()
        with self.assertRaises(RuntimeError) as cm:
            cache.get_signing_key("test-kid")
        self.assertIn("not configured", str(cm.exception))

    @patch("accounts.jwt_service.PyJWKClient")
    def test_get_signing_key_delegates_to_pyjwkclient(self, mock_pyjwk_client_class):
        """get_signing_key délègue au PyJWKClient interne."""
        mock_client = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_client.get_signing_key.return_value = mock_key
        mock_pyjwk_client_class.return_value = mock_client

        cache = get_jwks_cache()
        cache.configure("https://test.supabase.co/jwks.json", cache_ttl=300, network_timeout=5)

        result = cache.get_signing_key(TEST_KID_1)

        mock_client.get_signing_key.assert_called_once_with(TEST_KID_1)
        self.assertIs(result, mock_key)

    @patch("accounts.jwt_service.PyJWKClient")
    def test_multiple_calls_use_same_pyjwkclient_instance(self, mock_pyjwk_client_class):
        """Plusieurs appels à configure n'utilisent qu'une seule instance PyJWKClient."""
        mock_client = MagicMock()
        mock_pyjwk_client_class.return_value = mock_client

        cache = get_jwks_cache()
        cache.configure("https://test.supabase.co/jwks.json", cache_ttl=300, network_timeout=5)
        # Deuxième appel avec les mêmes paramètres ne devrait pas recréer le client
        cache.configure("https://test.supabase.co/jwks.json", cache_ttl=300, network_timeout=5)

        # PyJWKClient ne doit être instancié qu'une fois (configuration idempotente)
        self.assertEqual(mock_pyjwk_client_class.call_count, 1)


# ============================================================
# TESTS verify_supabase_jwt
# ============================================================

class VerifySupabaseJWTTests(TestCase):
    """Tests pour la fonction verify_supabase_jwt()."""

    def setUp(self):
        JWKSCache._instance = None
        JWKSCache._initialized = False

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_valid_token_returns_claims(self, mock_get_cache):
        """Token valide retourne JWTClaims avec tous les champs."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        token = sign_token(BASE_CLAIMS, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            claims = verify_supabase_jwt(token)

        self.assertIsInstance(claims, JWTClaims)
        self.assertEqual(claims.sub, BASE_CLAIMS["sub"])
        self.assertEqual(claims.session_id, BASE_CLAIMS["session_id"])
        self.assertEqual(claims.role, "authenticated")
        self.assertEqual(claims.is_anonymous, False)
        self.assertEqual(claims.aal, "aal1")
        self.assertEqual(claims.iss, BASE_CLAIMS["iss"])
        self.assertEqual(claims.aud, BASE_CLAIMS["aud"])

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_expired_token_raises_expired(self, mock_get_cache):
        """Token expiré lève JWTVerificationError avec code TOKEN_EXPIRED."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        expired_claims = BASE_CLAIMS.copy()
        expired_claims["exp"] = int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp())
        token = sign_token(expired_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "TOKEN_EXPIRED")
        self.assertEqual(cm.exception.http_status, 401)

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_invalid_issuer_raises_invalid_issuer(self, mock_get_cache):
        """Issuer invalide lève JWTVerificationError avec code INVALID_ISSUER."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        invalid_claims = BASE_CLAIMS.copy()
        invalid_claims["iss"] = "https://evil.com/auth/v1"
        token = sign_token(invalid_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "INVALID_ISSUER")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_invalid_audience_raises_invalid_audience(self, mock_get_cache):
        """Audience invalide lève JWTVerificationError avec code INVALID_AUDIENCE."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        invalid_claims = BASE_CLAIMS.copy()
        invalid_claims["aud"] = "wrong-audience"
        token = sign_token(invalid_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "INVALID_AUDIENCE")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_wrong_algorithm_raises_invalid_algorithm(self, mock_get_cache):
        """Algorithme non-ES256 lève JWTVerificationError avec code INVALID_ALGORITHM."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        # Créer un token avec RS256 (simulé via header)
        # PyJWT va rejeter car on force algorithms=["ES256"]
        token = sign_token(BASE_CLAIMS, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            # Forcer un header RS256 en décodant/réencodant
            import base64
            import json
            parts = token.split(".")
            header = json.loads(base64.urlsafe_b64decode(parts[0] + "==").decode())
            header["alg"] = "RS256"
            new_header = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip("=")
            forged_token = f"{new_header}.{parts[1]}.{parts[2]}"

            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(forged_token)

        self.assertEqual(cm.exception.error_code, "INVALID_ALGORITHM")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_anonymous_token_rejected(self, mock_get_cache):
        """Token anonyme (is_anonymous=true) est rejeté."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        anon_claims = BASE_CLAIMS.copy()
        anon_claims["is_anonymous"] = True
        token = sign_token(anon_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "ANONYMOUS_TOKEN")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_service_role_token_rejected(self, mock_get_cache):
        """Token service_role (role != authenticated) est rejeté."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        svc_claims = BASE_CLAIMS.copy()
        svc_claims["role"] = "service_role"
        token = sign_token(svc_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "INVALID_ROLE")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_missing_kid_raises_missing_kid(self, mock_get_cache):
        """Token sans kid lève JWTVerificationError avec code MISSING_KID."""
        mock_cache = MagicMock()
        mock_get_cache.return_value = mock_cache

        # Token sans kid dans le header
        private_key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None)
        token = jwt.encode(BASE_CLAIMS, private_key, algorithm="ES256")  # Sans headers

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "MISSING_KID")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_unknown_kid_raises_unknown_kid(self, mock_get_cache):
        """Kid inconnu lève JWTVerificationError avec code UNKNOWN_KID."""
        mock_cache = MagicMock()
        mock_cache.get_signing_key.side_effect = PyJWKClientError('Unable to find a signing key that matches: "unknown"')
        mock_get_cache.return_value = mock_cache

        token = sign_token(BASE_CLAIMS, TEST_PRIVATE_KEY_1, "unknown-kid")

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "UNKNOWN_KID")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_jwks_unavailable_raises_503(self, mock_get_cache):
        """Indisponibilité JWKS lève JWKSUnavailableError (503)."""
        mock_cache = MagicMock()
        mock_cache.get_signing_key.side_effect = PyJWKClientError("Connection timeout")
        mock_get_cache.return_value = mock_cache

        token = sign_token(BASE_CLAIMS, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWKSUnavailableError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.http_status, 503)
        self.assertEqual(cm.exception.error_code, "JWKS_UNAVAILABLE")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_invalid_signature_raises_invalid_signature(self, mock_get_cache):
        """Signature invalide lève JWTVerificationError avec code INVALID_SIGNATURE."""
        mock_cache = MagicMock()
        # Clé différente de celle qui a signé
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_2, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        token = sign_token(BASE_CLAIMS, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "INVALID_SIGNATURE")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_immature_token_nbf_raises_immature(self, mock_get_cache):
        """Token pas encore valide (nbf futur) lève JWTVerificationError."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        immature_claims = BASE_CLAIMS.copy()
        immature_claims["nbf"] = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
        token = sign_token(immature_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "TOKEN_IMMATURE")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_clock_tolerance_respected(self, mock_get_cache):
        """La tolérance d'horloge (leeway) est respectée pour exp/iat/nbf."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        # Token expiré depuis 20 secondes, mais tolérance de 30 secondes
        expired_claims = BASE_CLAIMS.copy()
        expired_claims["exp"] = int((datetime.now(timezone.utc) - timedelta(seconds=20)).timestamp())
        token = sign_token(expired_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            # Ne doit pas lever d'erreur grâce au leeway de 30s
            claims = verify_supabase_jwt(token)
            self.assertIsInstance(claims, JWTClaims)

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_token_too_large_rejected(self, mock_get_cache):
        """Token dépassant la taille maximale est rejeté."""
        mock_cache = MagicMock()
        mock_get_cache.return_value = mock_cache

        large_token = "x" * 10000  # > 8192

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(large_token)

        self.assertEqual(cm.exception.error_code, "TOKEN_TOO_LARGE")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_invalid_sub_format_rejected(self, mock_get_cache):
        """sub non-UUID est rejeté."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(TEST_PRIVATE_KEY_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        invalid_claims = BASE_CLAIMS.copy()
        invalid_claims["sub"] = "not-a-uuid"
        token = sign_token(invalid_claims, TEST_PRIVATE_KEY_1, TEST_KID_1)

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            with self.assertRaises(JWTVerificationError) as cm:
                verify_supabase_jwt(token)

        self.assertEqual(cm.exception.error_code, "INVALID_SUB")


# ============================================================
# TESTS SupabaseJWTAuthentication
# ============================================================

class SupabaseJWTAuthenticationTests(TestCase):
    """Tests pour la classe SupabaseJWTAuthentication."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.auth = SupabaseJWTAuthentication()
        JWKSCache._instance = None
        JWKSCache._initialized = False

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_no_auth_header_returns_none(self, mock_verify):
        """Requête sans header Authorization retourne None."""
        request = self.factory.get("/api/test/")
        result = self.auth.authenticate(request)
        self.assertIsNone(result)
        mock_verify.assert_not_called()

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_invalid_auth_header_format_raises(self, mock_verify):
        """Header Authorization malformé lève AuthenticationFailed."""
        request = self.factory.get("/api/test/", HTTP_AUTHORIZATION="Bearer")
        with self.assertRaises(AuthenticationFailed) as cm:
            self.auth.authenticate(request)
        self.assertEqual(cm.exception.get_codes(), "INVALID_AUTH_HEADER")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_wrong_auth_type_raises(self, mock_verify):
        """Type d'auth non-Bearer lève AuthenticationFailed."""
        request = self.factory.get("/api/test/", HTTP_AUTHORIZATION="Basic dXNlcjpwYXNz")
        with self.assertRaises(AuthenticationFailed) as cm:
            self.auth.authenticate(request)
        self.assertEqual(cm.exception.get_codes(), "UNSUPPORTED_AUTH_TYPE")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_valid_token_returns_user_and_claims(self, mock_verify):
        """Token valide retourne (User, JWTClaims) et attache claims à request."""
        user = User.objects.create_user(
            auth_user_id=BASE_CLAIMS["sub"],
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=User.Role.STUDENT,
            statut=User.Statut.ACTIF,
        )

        claims = JWTClaims(
            sub=BASE_CLAIMS["sub"],
            session_id=BASE_CLAIMS["session_id"],
            role="authenticated",
            is_anonymous=False,
            aal="aal1",
            iss=BASE_CLAIMS["iss"],
            aud=BASE_CLAIMS["aud"],
            exp=BASE_CLAIMS["exp"],
            iat=BASE_CLAIMS["iat"],
        )
        mock_verify.return_value = claims

        request = self.factory.get("/api/test/", HTTP_AUTHORIZATION=f"Bearer valid-token")
        result = self.auth.authenticate(request)

        self.assertIsNotNone(result)
        self.assertEqual(result[0], user)
        self.assertEqual(result[1], claims)
        self.assertEqual(request.auth, claims)
        self.assertEqual(request.jwt_claims, claims)

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_user_not_found_raises_user_not_found(self, mock_verify):
        """Utilisateur introuvable en base lève AuthenticationFailed USER_NOT_FOUND."""
        claims = JWTClaims(
            sub=str(uuid.uuid4()),  # UUID inexistant
            session_id=BASE_CLAIMS["session_id"],
            role="authenticated",
            is_anonymous=False,
            aal="aal1",
            iss=BASE_CLAIMS["iss"],
            aud=BASE_CLAIMS["aud"],
            exp=BASE_CLAIMS["exp"],
            iat=BASE_CLAIMS["iat"],
        )
        mock_verify.return_value = claims

        request = self.factory.get("/api/test/", HTTP_AUTHORIZATION="Bearer valid-token")
        with self.assertRaises(AuthenticationFailed) as cm:
            self.auth.authenticate(request)

        self.assertEqual(cm.exception.get_codes(), "USER_NOT_FOUND")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_inactive_user_raises_user_inactive(self, mock_verify):
        """Utilisateur non-ACTIF lève AuthenticationFailed USER_INACTIVE."""
        user = User.objects.create_user(
            auth_user_id=BASE_CLAIMS["sub"],
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=User.Role.STUDENT,
            statut=User.Statut.INVITE,  # Pas ACTIF
        )

        claims = JWTClaims(
            sub=BASE_CLAIMS["sub"],
            session_id=BASE_CLAIMS["session_id"],
            role="authenticated",
            is_anonymous=False,
            aal="aal1",
            iss=BASE_CLAIMS["iss"],
            aud=BASE_CLAIMS["aud"],
            exp=BASE_CLAIMS["exp"],
            iat=BASE_CLAIMS["iat"],
        )
        mock_verify.return_value = claims

        request = self.factory.get("/api/test/", HTTP_AUTHORIZATION="Bearer valid-token")
        with self.assertRaises(AuthenticationFailed) as cm:
            self.auth.authenticate(request)

        self.assertEqual(cm.exception.get_codes(), "USER_INACTIVE")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_jwt_verification_error_mapped_to_401(self, mock_verify):
        """JWTVerificationError est mappé vers AuthenticationFailed 401."""
        mock_verify.side_effect = JWTVerificationError("Token expiré", error_code="TOKEN_EXPIRED")

        request = self.factory.get("/api/test/", HTTP_AUTHORIZATION="Bearer expired-token")
        with self.assertRaises(AuthenticationFailed) as cm:
            self.auth.authenticate(request)

        self.assertEqual(cm.exception.get_codes(), "TOKEN_EXPIRED")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_jwks_unavailable_mapped_to_503(self, mock_verify):
        """JWKSUnavailableError lève ServiceUnavailable (503) au lieu de AuthenticationFailed."""
        from accounts.exceptions import ServiceUnavailable
        mock_verify.side_effect = JWKSUnavailableError()

        request = self.factory.get("/api/test/", HTTP_AUTHORIZATION="Bearer valid-token")
        with self.assertRaises(ServiceUnavailable):
            self.auth.authenticate(request)

    def test_authenticate_header_returns_bearer_realm(self):
        """authenticate_header retourne le header WWW-Authenticate correct."""
        request = self.factory.get("/api/test/")
        header = self.auth.authenticate_header(request)
        self.assertEqual(header, 'Bearer realm="api"')


# ============================================================
# TESTS PERMISSIONS
# ============================================================

class PermissionTests(TestCase):
    """Tests pour les classes de permission."""

    def setUp(self):
        self.factory = APIRequestFactory()

        # Créer utilisateurs de test
        self.admin_user = User.objects.create_user(
            auth_user_id=str(uuid.uuid4()),
            email="admin@example.com",
            nom="Admin",
            prenom="User",
            role=User.Role.ADMIN,
            statut=User.Statut.ACTIF,
        )
        self.teacher_user = User.objects.create_user(
            auth_user_id=str(uuid.uuid4()),
            email="teacher@example.com",
            nom="Teacher",
            prenom="User",
            role=User.Role.TEACHER,
            statut=User.Statut.ACTIF,
        )
        self.student_user = User.objects.create_user(
            auth_user_id=str(uuid.uuid4()),
            email="student@example.com",
            nom="Student",
            prenom="User",
            role=User.Role.STUDENT,
            statut=User.Statut.ACTIF,
        )

    def _make_request(self, user, aal="aal1"):
        """Crée une requête avec utilisateur et claims JWT mockés."""
        request = self.factory.get("/api/test/")
        request.user = user

        claims = JWTClaims(
            sub=str(user.auth_user_id) if user else BASE_CLAIMS["sub"],
            session_id=BASE_CLAIMS["session_id"],
            role="authenticated",
            is_anonymous=False,
            aal=aal,
            iss=BASE_CLAIMS["iss"],
            aud=BASE_CLAIMS["aud"],
            exp=BASE_CLAIMS["exp"],
            iat=BASE_CLAIMS["iat"],
        )
        request.auth = claims
        request.jwt_claims = claims

        return request

    def test_is_admin_user_allows_admin_with_aal2(self):
        """IsAdminUser autorise ADMIN avec AAL2."""
        perm = IsAdminUser()
        request = self._make_request(self.admin_user, aal="aal2")
        self.assertTrue(perm.has_permission(request, None))

    def test_is_admin_user_allows_admin_with_aal1(self):
        """IsAdminUser autorise ADMIN avec AAL1."""
        perm = IsAdminUser()
        request = self._make_request(self.admin_user, aal="aal1")
        self.assertTrue(perm.has_permission(request, None))

    def test_is_admin_user_denies_teacher(self):
        """IsAdminUser refuse TEACHER même avec AAL2."""
        perm = IsAdminUser()
        request = self._make_request(self.teacher_user, aal="aal2")
        self.assertFalse(perm.has_permission(request, None))

    def test_is_admin_user_denies_student(self):
        """IsAdminUser refuse STUDENT."""
        perm = IsAdminUser()
        request = self._make_request(self.student_user, aal="aal1")
        self.assertFalse(perm.has_permission(request, None))

    def test_is_teacher_user_allows_teacher(self):
        """IsTeacherUser autorise TEACHER."""
        perm = IsTeacherUser()
        request = self._make_request(self.teacher_user, aal="aal1")
        self.assertTrue(perm.has_permission(request, None))

    def test_is_teacher_user_denies_admin(self):
        """Pas d'héritage de permissions entre rôles."""
        perm = IsTeacherUser()
        request = self._make_request(self.admin_user, aal="aal2")
        self.assertFalse(perm.has_permission(request, None))

    def test_is_teacher_user_denies_student(self):
        """IsTeacherUser refuse STUDENT."""
        perm = IsTeacherUser()
        request = self._make_request(self.student_user, aal="aal1")
        self.assertFalse(perm.has_permission(request, None))

    def test_is_student_user_allows_student(self):
        """IsStudentUser autorise STUDENT."""
        perm = IsStudentUser()
        request = self._make_request(self.student_user, aal="aal1")
        self.assertTrue(perm.has_permission(request, None))

    def test_is_student_user_denies_teacher(self):
        """Pas d'héritage de permissions entre rôles."""
        perm = IsStudentUser()
        request = self._make_request(self.teacher_user, aal="aal1")
        self.assertFalse(perm.has_permission(request, None))

    def test_is_student_user_denies_admin(self):
        """Pas d'héritage de permissions entre rôles."""
        perm = IsStudentUser()
        request = self._make_request(self.admin_user, aal="aal2")
        self.assertFalse(perm.has_permission(request, None))

    def test_is_admin_or_teacher_allows_admin_and_teacher(self):
        """IsAdminOrTeacher autorise ADMIN et TEACHER."""
        perm = IsAdminOrTeacher()
        self.assertTrue(perm.has_permission(self._make_request(self.admin_user, aal="aal2"), None))
        self.assertTrue(perm.has_permission(self._make_request(self.teacher_user, aal="aal1"), None))
        self.assertFalse(perm.has_permission(self._make_request(self.student_user, aal="aal1"), None))

    def test_role_permission_with_required_roles_on_view(self):
        """RolePermission utilise required_roles de la vue."""
        perm = RolePermission()
        perm.allowed_roles = None  # Rôles explicitement déclarés par la vue

        class MockView:
            required_roles = [User.Role.ADMIN, User.Role.TEACHER]

        view = MockView()
        request = self._make_request(self.teacher_user, aal="aal1")
        self.assertTrue(perm.has_permission(request, view))

        request = self._make_request(self.student_user, aal="aal1")
        self.assertFalse(perm.has_permission(request, view))

    def test_role_permission_denies_if_empty(self):
        """Aucune déclaration ou liste vide : refus."""
        perm = RolePermission()

        class MockView:
            required_roles = []

        request = self._make_request(self.student_user, aal="aal1")
        self.assertFalse(perm.has_permission(request, MockView()))
        self.assertFalse(perm.has_permission(request, None))

    def test_role_permission_denies_unauthenticated(self):
        """RolePermission refuse les utilisateurs non authentifiés."""
        perm = RolePermission()
        perm.allowed_roles = [User.Role.STUDENT]

        request = self.factory.get("/api/test/")
        request.user = None
        self.assertFalse(perm.has_permission(request, None))


    def test_role_matrix_all_roles_and_aal_levels(self):
        """Les trois rôles ne se transmettent aucun droit."""
        cases = (
            (self.admin_user, IsAdminUser),
            (self.teacher_user, IsTeacherUser),
            (self.student_user, IsStudentUser),
        )
        for user, expected in cases:
            for aal in ("aal1", "aal2"):
                for permission in (IsAdminUser, IsTeacherUser, IsStudentUser):
                    with self.subTest(role=user.role, aal=aal, permission=permission.__name__):
                        request = self._make_request(user, aal)
                        allowed = permission is expected
                        self.assertIs(permission().has_permission(request, None), allowed)

    def test_inactive_account_denied_even_with_aal2(self):
        for user, permission in (
            (self.admin_user, IsAdminUser),
            (self.teacher_user, IsTeacherUser),
            (self.student_user, IsStudentUser),
        ):
            with self.subTest(role=user.role):
                user.statut = User.Statut.DESACTIVE
                user.is_active = False
                request = self._make_request(user, "aal2")
                self.assertFalse(permission().has_permission(request, None))
                self.assertFalse(IsActiveUser().has_permission(request, None))

    def test_missing_or_invalid_claims_denied(self):
        request = self._make_request(self.student_user)
        for invalid in (None, {}, MagicMock(aal="aal2")):
            with self.subTest(claim_type=type(invalid).__name__):
                request.auth = invalid
                self.assertFalse(IsStudentUser().has_permission(request, None))
        request = self._make_request(self.student_user, "aal3")
        self.assertFalse(IsStudentUser().has_permission(request, None))

    def test_admin_aal1_allowed_by_explicit_admin_permissions(self):
        request = self._make_request(self.admin_user, "aal1")

        class ExplicitView:
            required_roles = [User.Role.ADMIN]

        self.assertTrue(RolePermission().has_permission(request, ExplicitView()))
        self.assertTrue(IsAdminOrTeacher().has_permission(request, None))
        self.assertTrue(IsAuthenticatedAndActive().has_permission(request, None))
        self.assertTrue(role_required(User.Role.ADMIN)().has_permission(request, None))
        self.assertTrue(IsActiveUser().has_permission(request, None))

    def test_specialized_permission_cannot_be_broadened_by_view(self):
        class BroadView:
            required_roles = [User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT]

        self.assertFalse(IsTeacherUser().has_permission(
            self._make_request(self.admin_user, "aal2"), BroadView()
        ))
        self.assertFalse(IsTeacherUser().has_permission(
            self._make_request(self.student_user), BroadView()
        ))
        self.assertTrue(IsTeacherUser().has_permission(
            self._make_request(self.teacher_user), BroadView()
        ))

    def test_specialized_permission_can_be_narrowed_by_view(self):
        class RestrictedView:
            required_roles = [User.Role.TEACHER]

        self.assertFalse(IsAdminOrTeacher().has_permission(
            self._make_request(self.admin_user, "aal2"), RestrictedView()
        ))
        self.assertTrue(IsAdminOrTeacher().has_permission(
            self._make_request(self.teacher_user), RestrictedView()
        ))

    def test_invalid_role_configuration_denied(self):
        from types import SimpleNamespace

        request = self._make_request(self.student_user)
        for roles in ([], "STUDENT", [None], ["STUDENT", "UNKNOWN"], 123):
            with self.subTest(roles=roles):
                view = SimpleNamespace(required_roles=roles)
                self.assertFalse(RolePermission().has_permission(request, view))
                self.assertFalse(IsStudentUser().has_permission(request, view))
        self.assertFalse(role_required()().has_permission(
            request, SimpleNamespace(required_roles=[User.Role.STUDENT])
        ))

    def test_owner_permission_has_no_admin_bypass(self):
        from types import SimpleNamespace

        obj = SimpleNamespace(owner=self.student_user)
        self.assertTrue(IsOwner().has_object_permission(
            self._make_request(self.student_user), None, obj
        ))
        for permission in (IsOwner, IsOwnerOrAdmin):
            self.assertFalse(permission().has_object_permission(
                self._make_request(self.admin_user, "aal2"), None, obj
            ))
        self.assertFalse(IsOwner().has_object_permission(
            self._make_request(self.teacher_user), None, obj
        ))

    def test_owner_permission_refuses_missing_or_conflicting_owner(self):
        from types import SimpleNamespace

        request = self._make_request(self.student_user)
        for obj in (
            SimpleNamespace(),
            SimpleNamespace(owner=self.student_user, user=self.teacher_user),
        ):
            self.assertFalse(IsOwner().has_object_permission(request, None, obj))

    def test_owner_permission_accepts_admin_own_object_at_aal1(self):
        from types import SimpleNamespace

        obj = SimpleNamespace(owner=self.admin_user)
        self.assertTrue(IsOwner().has_object_permission(
            self._make_request(self.admin_user, "aal1"), None, obj
        ))
        self.assertTrue(IsOwner().has_object_permission(
            self._make_request(self.admin_user, "aal2"), None, obj
        ))

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_drf_default_view_denies_unconfigured_access(self, mock_verify):
        from rest_framework.views import APIView
        from rest_framework.response import Response

        class UnconfiguredView(APIView):
            def get(self, request):
                return Response({"unexpected": True})

        view = UnconfiguredView.as_view()
        self.assertEqual(view(self.factory.get("/test/")).status_code, 401)
        for user in (self.admin_user, self.teacher_user, self.student_user):
            for aal in ("aal1", "aal2"):
                with self.subTest(role=user.role, aal=aal):
                    mock_verify.return_value = self._make_request(user, aal).auth
                    response = view(self.factory.get(
                        "/test/", HTTP_AUTHORIZATION="Bearer test-token"
                    ))
                    self.assertEqual(response.status_code, 403)

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_drf_explicit_role_enforcement(self, mock_verify):
        from rest_framework.views import APIView
        from rest_framework.response import Response

        class AdminView(APIView):
            permission_classes = [IsAdminUser]

            def get(self, request):
                return Response({"ok": True})

        class TeacherView(APIView):
            required_roles = [User.Role.TEACHER]

            def get(self, request):
                return Response({"ok": True})

        for cls, allowed_role in (
            (AdminView, User.Role.ADMIN),
            (TeacherView, User.Role.TEACHER),
        ):
            for user in (self.admin_user, self.teacher_user, self.student_user):
                for aal in ("aal1", "aal2"):
                    with self.subTest(view=cls.__name__, role=user.role, aal=aal):
                        mock_verify.return_value = self._make_request(user, aal).auth
                        response = cls.as_view()(self.factory.get(
                            "/test/", HTTP_AUTHORIZATION="Bearer test-token"
                        ))
                        expected = user.role == allowed_role
                        self.assertEqual(response.status_code, 200 if expected else 403)


# ============================================================
# TESTS ENDPOINT /api/auth/me/
# ============================================================

class MeEndpointTests(TestCase):
    """Tests pour l'endpoint GET /api/auth/me/."""

    def setUp(self):
        self.client = APIClient()
        JWKSCache._instance = None
        JWKSCache._initialized = False

        self.user = User.objects.create_user(
            auth_user_id=BASE_CLAIMS["sub"],
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=User.Role.STUDENT,
            statut=User.Statut.ACTIF,
            langue_interface=User.Langue.FR,
            theme_interface=User.Theme.CLAIR,
        )

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_me_endpoint_returns_200_with_user_data(self, mock_verify):
        """GET /api/auth/me/ retourne 200 avec données utilisateur."""
        claims = JWTClaims(
            sub=BASE_CLAIMS["sub"],
            session_id=BASE_CLAIMS["session_id"],
            role="authenticated",
            is_anonymous=False,
            aal="aal1",
            iss=BASE_CLAIMS["iss"],
            aud=BASE_CLAIMS["aud"],
            exp=BASE_CLAIMS["exp"],
            iat=BASE_CLAIMS["iat"],
        )
        mock_verify.return_value = claims

        response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION="Bearer valid-token",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], str(self.user.id))
        self.assertEqual(response.data["email"], "test@example.com")
        self.assertEqual(response.data["nom"], "Test")
        self.assertEqual(response.data["prenom"], "User")
        self.assertEqual(response.data["role"], "STUDENT")
        self.assertEqual(response.data["statut"], "ACTIF")
        self.assertEqual(response.data["langue_interface"], "FR")
        self.assertEqual(response.data["theme_interface"], "CLAIR")
        self.assertEqual(response.data["aal"], "aal1")

        self.assertEqual(set(response.data), {
            "id", "nom", "prenom", "email", "role", "statut",
            "langue_interface", "theme_interface", "aal",
        })
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("private", response["Cache-Control"])

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_me_contract_all_roles_and_aal_levels(self, mock_verify):
        """Le profil reste accessible aux trois rôles actifs."""
        from django.utils.translation import override

        for role in User.Role.values:
            profile = User.objects.create_user(
                auth_user_id=uuid.uuid4(),
                email=f"contract-{role.lower()}@example.com",
                nom="Contract",
                prenom="Test",
                role=role,
                statut=User.Statut.ACTIF,
                langue_interface=User.Langue.AR,
                theme_interface=User.Theme.SOMBRE,
            )
            for aal in ("aal1", "aal2"):
                with self.subTest(role=role, aal=aal), override("en"):
                    mock_verify.return_value = JWTClaims(
                        sub=str(profile.auth_user_id),
                        session_id=BASE_CLAIMS["session_id"],
                        role="authenticated",
                        is_anonymous=False,
                        aal=aal,
                        iss=BASE_CLAIMS["iss"],
                        aud=BASE_CLAIMS["aud"],
                        exp=BASE_CLAIMS["exp"],
                        iat=BASE_CLAIMS["iat"],
                    )
                    response = self.client.get(
                        "/api/auth/me/",
                        HTTP_AUTHORIZATION="Bearer valid-token",
                    )
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.data, {
                        "id": str(profile.id),
                        "nom": "Contract",
                        "prenom": "Test",
                        "email": profile.email,
                        "role": role,
                        "statut": "ACTIF",
                        "langue_interface": "AR",
                        "theme_interface": "SOMBRE",
                        "aal": aal,

                    })
                    self.assertIn("no-store", response["Cache-Control"])

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_explicit_login_portal_matrix(self, mock_verify):
        for role in User.Role.values:
            profile = User.objects.create_user(
                auth_user_id=uuid.uuid4(), email=f"portal-{role.lower()}@example.com",
                nom="Portal", prenom="Test", role=role, statut=User.Statut.ACTIF,
            )
            mock_verify.return_value = JWTClaims(
                sub=str(profile.auth_user_id), session_id=BASE_CLAIMS["session_id"],
                role="authenticated", is_anonymous=False, aal="aal1",
                iss=BASE_CLAIMS["iss"], aud=BASE_CLAIMS["aud"],
                exp=BASE_CLAIMS["exp"], iat=BASE_CLAIMS["iat"],
            )
            for expected in User.Role.values:
                with self.subTest(actual=role, expected=expected):
                    response = self.client.get("/api/auth/me/", {"expected_role": expected},
                                               HTTP_AUTHORIZATION="Bearer valid-token")
                    self.assertEqual(response.status_code, 200 if role == expected else 403)
                    if role != expected:
                        self.assertEqual(response.data, {"code": "LOGIN_ROLE_MISMATCH"})
                    else:
                        self.assertEqual(response.data["role"], role)
            for query in ("?expected_role=INVALID", "?expected_role=", "?expected_role=STUDENT&expected_role=ADMIN"):
                response = self.client.get("/api/auth/me/" + query, HTTP_AUTHORIZATION="Bearer valid-token")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["code"], "INVALID_LOGIN_ROLE")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_me_endpoint_401_invalid_token(self, mock_verify):
        """Token invalide retourne 401."""
        mock_verify.side_effect = JWTVerificationError("Token invalide", error_code="INVALID_TOKEN")

        response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION="Bearer invalid-token",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["code"], "INVALID_TOKEN")
        self.assertIn("no-store", response["Cache-Control"])

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_me_endpoint_401_user_not_found(self, mock_verify):
        """Utilisateur introuvable retourne 401."""
        claims = JWTClaims(
            sub=str(uuid.uuid4()),  # UUID inexistant
            session_id=BASE_CLAIMS["session_id"],
            role="authenticated",
            is_anonymous=False,
            aal="aal1",
            iss=BASE_CLAIMS["iss"],
            aud=BASE_CLAIMS["aud"],
            exp=BASE_CLAIMS["exp"],
            iat=BASE_CLAIMS["iat"],
        )
        mock_verify.return_value = claims

        response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION="Bearer valid-token",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["code"], "USER_NOT_FOUND")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_me_endpoint_401_user_inactive(self, mock_verify):
        """Utilisateur inactif retourne 401."""
        inactive_sub = str(uuid.uuid4())
        inactive_user = User.objects.create_user(
            auth_user_id=inactive_sub,
            email="inactive@example.com",
            nom="Inactive",
            prenom="User",
            role=User.Role.STUDENT,
            statut=User.Statut.INVITE,
        )

        claims = JWTClaims(
            sub=inactive_sub,
            session_id=BASE_CLAIMS["session_id"],
            role="authenticated",
            is_anonymous=False,
            aal="aal1",
            iss=BASE_CLAIMS["iss"],
            aud=BASE_CLAIMS["aud"],
            exp=BASE_CLAIMS["exp"],
            iat=BASE_CLAIMS["iat"],
        )
        mock_verify.return_value = claims

        response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION="Bearer valid-token",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["code"], "USER_INACTIVE")

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_me_endpoint_503_jwks_unavailable(self, mock_verify):
        """JWKS indisponible retourne 503."""
        mock_verify.side_effect = JWKSUnavailableError()

        response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION="Bearer valid-token",
        )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(response.data["code"], "JWKS_UNAVAILABLE")

    def test_me_endpoint_401_no_token(self):
        """Sans token retourne 401."""
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# ============================================================
# TESTS CONFIGURATION DRF
# ============================================================

class DRFConfigTests(TestCase):
    """Tests pour la configuration DRF globale."""

    def test_default_authentication_class_is_supabase_jwt(self):
        """DEFAULT_AUTHENTICATION_CLASSES contient SupabaseJWTAuthentication."""
        from django.conf import settings

        auth_classes = settings.REST_FRAMEWORK.get("DEFAULT_AUTHENTICATION_CLASSES", [])
        self.assertIn("accounts.authentication.SupabaseJWTAuthentication", auth_classes)

    def test_unauthenticated_user_is_none(self):
        """UNAUTHENTICATED_USER est None (pas d'utilisateur anonyme)."""
        from django.conf import settings

        unauth_user = settings.REST_FRAMEWORK.get("UNAUTHENTICATED_USER")
        self.assertIsNone(unauth_user)

    def test_default_permission_denies_without_explicit_roles(self):
        """La permission globale exige une déclaration de rôles."""
        from django.conf import settings

        self.assertEqual(
            settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"],
            ["accounts.permissions.RolePermission"],
        )


# ============================================================
# TESTS INTÉGRATION COMPLÈTE (avec base de données)
# ============================================================

class AuthenticationIntegrationTests(TestCase):
    """Tests d'intégration complète avec base de données réelle."""

    def setUp(self):
        self.client = APIClient()
        JWKSCache._instance = None
        JWKSCache._initialized = False

        # Clés pour les tests d'intégration
        self.private_key, self.public_key = generate_ec_keypair()
        self.kid = "integration-test-key"
        self.jwk = public_key_to_jwk(self.public_key, self.kid)
        self.jwks = create_jwks([self.jwk])

        self.auth_user_id = str(uuid.uuid4())
        self.session_id = str(uuid.uuid4())

        self.user = User.objects.create_user(
            auth_user_id=self.auth_user_id,
            email="integration@example.com",
            nom="Integration",
            prenom="Test",
            role=User.Role.TEACHER,
            statut=User.Statut.ACTIF,
        )

    def _create_valid_token(self, aal="aal1", **overrides):
        """Crée un token JWT valide pour les tests d'intégration."""
        claims = {
            "sub": self.auth_user_id,
            "session_id": self.session_id,
            "role": "authenticated",
            "is_anonymous": False,
            "aal": aal,
            "iss": "https://test.supabase.co/auth/v1",
            "aud": "authenticated",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "iat": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        }
        claims.update(overrides)

        private_key = serialization.load_pem_private_key(self.private_key, password=None)
        return jwt.encode(claims, private_key, algorithm="ES256", headers={"kid": self.kid})

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_full_flow_admin_with_aal2(self, mock_get_cache):
        """Flux complet : ADMIN avec AAL2 accède à /api/auth/me/."""
        # Configurer le mock JWKS
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(self.private_key, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        # Créer un utilisateur ADMIN (rôle immuable après création)
        admin_user = User.objects.create_user(
            auth_user_id=str(uuid.uuid4()),
            email="admin-integration@example.com",
            nom="Admin",
            prenom="Integration",
            role=User.Role.ADMIN,
            statut=User.Statut.ACTIF,
        )
        self.auth_user_id = admin_user.auth_user_id
        self.session_id = str(uuid.uuid4())

        token = self._create_valid_token(aal="aal2")

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            response = self.client.get(
                "/api/auth/me/",
                HTTP_AUTHORIZATION=f"Bearer {token}",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], "ADMIN")
        self.assertEqual(response.data["aal"], "aal2")


    @patch("accounts.jwt_service.get_jwks_cache")
    def test_full_flow_teacher_access(self, mock_get_cache):
        """Flux complet : TEACHER accède à /api/auth/me/."""
        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(self.private_key, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        token = self._create_valid_token(aal="aal1")

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            response = self.client.get(
                "/api/auth/me/",
                HTTP_AUTHORIZATION=f"Bearer {token}",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], "TEACHER")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_full_flow_student_access(self, mock_get_cache):
        """Flux complet : STUDENT accède à /api/auth/me/."""
        # Créer un utilisateur STUDENT (rôle immuable après création)
        student_user = User.objects.create_user(
            auth_user_id=str(uuid.uuid4()),
            email="student-integration@example.com",
            nom="Student",
            prenom="Integration",
            role=User.Role.STUDENT,
            statut=User.Statut.ACTIF,
        )
        self.auth_user_id = student_user.auth_user_id
        self.session_id = str(uuid.uuid4())

        mock_cache = MagicMock()
        mock_key = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key.key = serialization.load_pem_private_key(self.private_key, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key
        mock_get_cache.return_value = mock_cache

        token = self._create_valid_token(aal="aal1")

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            response = self.client.get(
                "/api/auth/me/",
                HTTP_AUTHORIZATION=f"Bearer {token}",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], "STUDENT")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_key_rotation_handled(self, mock_get_cache):
        """Rotation de clés : nouveau kid fonctionne après expiration cache."""
        # Premier token avec clé 1
        private_key_1, public_key_1 = generate_ec_keypair()
        kid_1 = "key-v1"
        jwk_1 = public_key_to_jwk(public_key_1, kid_1)

        mock_cache = MagicMock()
        mock_key_1 = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key_1.key = serialization.load_pem_private_key(private_key_1, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key_1
        mock_get_cache.return_value = mock_cache

        claims = {
            "sub": self.auth_user_id,
            "session_id": self.session_id,
            "role": "authenticated",
            "is_anonymous": False,
            "aal": "aal1",
            "iss": "https://test.supabase.co/auth/v1",
            "aud": "authenticated",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "iat": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        }
        private_key_obj = serialization.load_pem_private_key(private_key_1, password=None)
        token_v1 = jwt.encode(claims, private_key_obj, algorithm="ES256", headers={"kid": kid_1})

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            response = self.client.get(
                "/api/auth/me/",
                HTTP_AUTHORIZATION=f"Bearer {token_v1}",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Simuler rotation : nouvelle clé, nouveau kid
        private_key_2, public_key_2 = generate_ec_keypair()
        kid_2 = "key-v2"
        jwk_2 = public_key_to_jwk(public_key_2, kid_2)

        mock_key_2 = MagicMock(spec=jwt.PyJWK, algorithm_name="ES256")
        mock_key_2.key = serialization.load_pem_private_key(private_key_2, password=None).public_key()
        mock_cache.get_signing_key.return_value = mock_key_2

        token_v2 = jwt.encode(claims, serialization.load_pem_private_key(private_key_2, password=None),
                              algorithm="ES256", headers={"kid": kid_2})

        with override_settings(
            SUPABASE_JWT_ISSUER="https://test.supabase.co/auth/v1",
            SUPABASE_JWT_AUDIENCE="authenticated",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWKS_URL="https://test.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_JWT_CLOCK_TOLERANCE=30,
            SUPABASE_JWT_MAX_TOKEN_SIZE=8192,
        ):
            response = self.client.get(
                "/api/auth/me/",
                HTTP_AUTHORIZATION=f"Bearer {token_v2}",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Vérifier que get_signing_key a été appelé avec le nouveau kid
        mock_cache.get_signing_key.assert_any_call(kid_2)


# ============================================================
# TESTS RENFORCEMENT JWT/JWKS (aucun appel réseau réel)
# ============================================================

from django.test import SimpleTestCase
from jwt.exceptions import PyJWKClientConnectionError
import io
import json


class JWTHardeningTests(SimpleTestCase):
    def setUp(self):
        self.addCleanup(setattr, JWKSCache, "_instance", None)
        JWKSCache._instance = None
        self.claims = dict(BASE_CLAIMS)
        self.claims.update(iat=int(time.time()) - 5, exp=int(time.time()) + 3600)
        self.key = jwt.PyJWK.from_dict(TEST_JWK_1)

    def _token(self, **overrides):
        return sign_token(dict(self.claims, **overrides), TEST_PRIVATE_KEY_1, TEST_KID_1)

    def _assert_rejected(self, token, code):
        with self.assertRaises(JWTVerificationError) as cm:
            verify_supabase_jwt(token)
        self.assertEqual(cm.exception.error_code, code)

    @patch("accounts.jwt_service.PyJWKClient")
    def test_lazy_initialization_and_config(self, client_class):
        client_class.return_value.get_signing_key.return_value = self.key
        self.assertFalse(get_jwks_cache().is_cache_valid())
        with override_settings(SUPABASE_JWKS_CACHE_TTL=120, SUPABASE_JWKS_NETWORK_TIMEOUT=3):
            self.assertEqual(verify_supabase_jwt(self._token()).sub, self.claims["sub"])
            self.assertEqual(verify_supabase_jwt(self._token()).sub, self.claims["sub"])
        client_class.assert_called_once_with(
            "https://test.supabase.co/auth/v1/.well-known/jwks.json",
            cache_keys=False, cache_jwk_set=True, lifespan=120,
            timeout=3, cooldown_duration=30,
        )

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_missing_required_claims_rejected_before_network(self, cache):
        for name in self.claims:
            with self.subTest(name=name):
                claims = dict(self.claims)
                del claims[name]
                self._assert_rejected(sign_token(claims, TEST_PRIVATE_KEY_1, TEST_KID_1), "MISSING_CLAIM")
        cache.assert_not_called()

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_strict_timestamp_types(self, cache):
        for field in ("exp", "iat", "nbf"):
            for value in (True, False, 1.5, "123", None, [], {}):
                with self.subTest(field=field, value=value):
                    self._assert_rejected(self._token(**{field: value}),
                                          "INVALID_NBF" if field == "nbf" else "INVALID_TIMESTAMP")
        cache.assert_not_called()

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_audience_array_rejected(self, cache):
        self._assert_rejected(self._token(aud=["authenticated"]), "INVALID_AUDIENCE")
        cache.assert_not_called()

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_wrong_curve_and_algorithm_rejected(self, cache):
        wrong_curve = ec.generate_private_key(ec.SECP384R1()).public_key()
        for key, algorithm in ((wrong_curve, "ES256"), (self.key.key, "ES384")):
            with self.subTest(algorithm=algorithm):
                cache.return_value.get_signing_key.return_value = MagicMock(key=key, algorithm_name=algorithm)
                self._assert_rejected(self._token(), "INVALID_KEY")

    @patch("accounts.jwt_service.get_jwks_cache")
    def test_wrong_algorithm_does_not_fetch_jwks(self, cache):
        token = jwt.encode(self.claims, "test-secret-for-HS256-at-least-32-bytes", algorithm="HS256", headers={"kid": TEST_KID_1})
        self._assert_rejected(token, "INVALID_ALGORITHM")
        cache.assert_not_called()

    @patch("accounts.authentication.verify_supabase_jwt")
    def test_invalid_bearer_encoding_returns_401_exception(self, verify):
        request = APIRequestFactory().get("/api/test/")
        request.META["HTTP_AUTHORIZATION"] = b"Bearer \xff"
        with self.assertRaises(AuthenticationFailed) as cm:
            SupabaseJWTAuthentication().authenticate(request)
        self.assertEqual(cm.exception.get_codes(), "INVALID_TOKEN")
        verify.assert_not_called()

    @patch("accounts.jwt_service.PyJWKClient")
    def test_network_failure_backoff_and_recovery(self, client_class):
        client = client_class.return_value
        client.get_signing_key.side_effect = [PyJWKClientConnectionError("offline"), self.key]
        cache = get_jwks_cache()
        cache.configure("https://test.supabase.co/jwks.json")
        with patch("accounts.jwt_service.time.monotonic", return_value=100.0):
            for _ in range(3):
                with self.assertRaises(JWKSUnavailableError):
                    cache.get_signing_key(TEST_KID_1)
            self.assertEqual(client.get_signing_key.call_count, 1)
        with patch("accounts.jwt_service.time.monotonic", return_value=106.0):
            self.assertIs(cache.get_signing_key(TEST_KID_1), self.key)
        self.assertEqual(client.get_signing_key.call_count, 2)

    @patch("accounts.jwt_service.PyJWKClient")
    def test_invalid_jwks_maps_to_503(self, client_class):
        client_class.return_value.get_signing_key.side_effect = ValueError("Invalid JSON")
        with self.assertRaises(JWKSUnavailableError):
            verify_supabase_jwt(self._token())

    @patch("jwt.jwks_client.urllib.request.build_opener")
    def test_real_client_cache_rotation_and_cooldown(self, opener):
        # Real PyJWKClient 2.15.1; only HTTP transport and time simulated.
        responses = [create_jwks([TEST_JWK_1]), create_jwks([TEST_JWK_2]), create_jwks([TEST_JWK_1])]
        open_http = opener.return_value.open
        open_http.side_effect = [io.BytesIO(json.dumps(body).encode()) for body in responses]
        cache = get_jwks_cache()
        cache.configure("https://test.supabase.co/jwks.json", cache_ttl=60, network_timeout=5, cooldown_duration=30)
        with patch("time.monotonic", return_value=100.0):
            self.assertEqual(cache.get_signing_key(TEST_KID_1).key_id, TEST_KID_1)
            self.assertTrue(cache.is_cache_valid())
            for kid in ("unknown-a", "unknown-b", TEST_KID_2):
                with self.assertRaises(PyJWKClientError):
                    cache.get_signing_key(kid)
            self.assertEqual(open_http.call_count, 1)
            self.assertEqual(open_http.call_args.kwargs["timeout"], 5)
        with patch("time.monotonic", return_value=131.0):
            self.assertEqual(cache.get_signing_key(TEST_KID_2).key_id, TEST_KID_2)
            with self.assertRaises(PyJWKClientError):
                cache.get_signing_key(TEST_KID_1)
            self.assertEqual(open_http.call_count, 2)
        with patch("time.monotonic", return_value=192.0):
            self.assertFalse(cache.is_cache_valid())
            self.assertEqual(cache.get_signing_key(TEST_KID_1).key_id, TEST_KID_1)
            self.assertEqual(open_http.call_count, 3)

    @patch("accounts.jwt_service.PyJWKClient")
    def test_config_change_replaces_client(self, client_class):
        cache = get_jwks_cache()
        cache.configure("https://test.supabase.co/jwks.json", cache_ttl=300)
        cache.configure("https://test.supabase.co/jwks.json", cache_ttl=120)
        self.assertEqual(client_class.call_count, 2)

    @patch("accounts.jwt_service.PyJWKClient")
    def test_config_mismatch_fails_before_network(self, client_class):
        with override_settings(SUPABASE_JWKS_URL="https://other.example/jwks.json"):
            with self.assertRaises(RuntimeError):
                verify_supabase_jwt(self._token())
        client_class.assert_not_called()
