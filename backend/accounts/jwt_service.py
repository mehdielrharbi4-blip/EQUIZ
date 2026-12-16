"""Vérification des JWT Supabase E-QUIZ (ES256 uniquement).

PyJWT 2.15.1 gère le cache JWKS et le cooldown des rotations. Ce module
configure le client à la demande, borne les tentatives lors des pannes,
et valide les claims métier avant de les transmettre à DRF.
"""
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlsplit
from uuid import UUID

import jwt
from jwt import PyJWKClient, PyJWKClientError
from jwt.exceptions import (
    ExpiredSignatureError, ImmatureSignatureError, InvalidAlgorithmError,
    InvalidAudienceError, InvalidIssuerError, InvalidKeyError,
    InvalidSignatureError, InvalidTokenError, MissingRequiredClaimError,
    PyJWKClientConnectionError, PyJWKSetError, PyJWKError,
)
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class JWTClaims:
    sub: str
    session_id: str
    role: str
    is_anonymous: bool
    aal: str
    iss: str
    aud: str
    exp: int
    iat: int
    nbf: Optional[int] = None


class JWTVerificationError(Exception):
    def __init__(self, message: str, http_status: int = 401,
                 error_code: str = "INVALID_TOKEN") -> None:
        super().__init__(message)
        self.http_status = http_status
        self.error_code = error_code


class JWKSUnavailableError(JWTVerificationError):
    def __init__(self, message: str = "Service de vérification temporairement indisponible") -> None:
        super().__init__(message, http_status=503, error_code="JWKS_UNAVAILABLE")


def _unknown_kid(error: PyJWKClientError) -> bool:
    # Message exact de PyJWT 2.15.1, pas de recherche générique de "kid".
    return str(error).startswith("Unable to find a signing key that matches:")


class JWKSCache:
    """Singleton par processus; verrou pour configuration et accès réseau.

    Le cache JWK Set expire selon le TTL. Le LRU par clé est désactivé.
    Après un échec de récupération, les vérifications sont suspendues
    pendant 5 secondes dans ce processus (503), sans accepter de clé périmée.
    """
    _instance: Optional["JWKSCache"] = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                instance = super().__new__(cls)
                instance._jwks_client = None
                instance._configuration = None
                instance._fetch_lock = threading.RLock()
                instance._retry_after = 0.0
                cls._instance = instance
            return cls._instance

    def configure(self, jwks_url: str, cache_ttl: int = 300,
                  network_timeout: int = 5, cooldown_duration: int = 30) -> None:
        configuration = (jwks_url, cache_ttl, network_timeout, cooldown_duration)
        with self._fetch_lock:
            if self._jwks_client is not None and self._configuration == configuration:
                return
            client = PyJWKClient(
                jwks_url, cache_keys=False, cache_jwk_set=True,
                lifespan=cache_ttl, timeout=network_timeout,
                cooldown_duration=cooldown_duration,
            )
            self._jwks_client = client
            self._configuration = configuration
            self._retry_after = 0.0

    def get_signing_key(self, kid: str) -> jwt.PyJWK:
        with self._fetch_lock:
            if self._jwks_client is None:
                raise RuntimeError("JWKSCache not configured. Call configure() first.")
            if time.monotonic() < self._retry_after:
                raise JWKSUnavailableError()
            try:
                return self._jwks_client.get_signing_key(kid)
            except PyJWKClientConnectionError as exc:
                self._retry_after = time.monotonic() + 5
                raise JWKSUnavailableError() from exc
            except PyJWKClientError as exc:
                if _unknown_kid(exc):
                    raise
                self._retry_after = time.monotonic() + 5
                raise JWKSUnavailableError() from exc
            except (PyJWKSetError, PyJWKError, InvalidKeyError, ValueError, TypeError, OSError) as exc:
                self._retry_after = time.monotonic() + 5
                raise JWKSUnavailableError() from exc

    def is_cache_valid(self) -> bool:
        with self._fetch_lock:
            if self._jwks_client is None:
                return False
            cache = self._jwks_client.jwk_set_cache
            return cache is not None and cache.get() is not None


def get_jwks_cache() -> JWKSCache:
    return JWKSCache()


def _get_jwt_config() -> dict[str, Any]:
    return {
        "issuer": getattr(settings, "SUPABASE_JWT_ISSUER", None),
        "audience": getattr(settings, "SUPABASE_JWT_AUDIENCE", None),
        "algorithm": getattr(settings, "SUPABASE_JWT_ALGORITHM", "ES256"),
        "jwks_url": getattr(settings, "SUPABASE_JWKS_URL", None),
        "clock_tolerance": getattr(settings, "SUPABASE_JWT_CLOCK_TOLERANCE", 30),
        "max_token_size": getattr(settings, "SUPABASE_JWT_MAX_TOKEN_SIZE", 8192),
        "jwks_cache_ttl": getattr(settings, "SUPABASE_JWKS_CACHE_TTL", 300),
        "jwks_network_timeout": getattr(settings, "SUPABASE_JWKS_NETWORK_TIMEOUT", 5),
        "jwks_cooldown": 30,
    }


def _validate_config(config: dict[str, Any]) -> None:
    for key in ("issuer", "audience", "algorithm", "jwks_url"):
        if not isinstance(config.get(key), str) or not config[key]:
            raise RuntimeError(f"Configuration JWT manquante ou invalide: {key}")
    if config["algorithm"] != "ES256" or config["audience"] != "authenticated":
        raise RuntimeError("ES256 et audience authenticated obligatoires.")
    issuer = urlsplit(config["issuer"])
    if (issuer.scheme != "https" or not issuer.hostname or issuer.username is not None
            or issuer.password is not None or issuer.query or issuer.fragment
            or issuer.path != "/auth/v1"):
        raise RuntimeError("Issuer Supabase HTTPS invalide.")
    if config["jwks_url"] != config["issuer"] + "/.well-known/jwks.json":
        raise RuntimeError("URL JWKS incohérente avec l'issuer configuré.")
    for key, low, high in (("clock_tolerance", 0, 30), ("max_token_size", 1, 8192),
                           ("jwks_cache_ttl", 1, 300), ("jwks_network_timeout", 1, 5)):
        if type(config[key]) is not int or not low <= config[key] <= high:
            raise RuntimeError(f"Configuration JWT hors limites: {key}")


def _configured_cache(config: dict[str, Any]) -> JWKSCache:
    cache = get_jwks_cache()
    cache.configure(config["jwks_url"], cache_ttl=config["jwks_cache_ttl"],
                    network_timeout=config["jwks_network_timeout"],
                    cooldown_duration=config["jwks_cooldown"])
    return cache


def initialize_jwt_service() -> None:
    config = _get_jwt_config()
    _validate_config(config)
    _configured_cache(config)


def _extract_kid(token: str) -> str:
    try:
        header = jwt.get_unverified_header(token)
    except (InvalidTokenError, ValueError, TypeError) as exc:
        raise JWTVerificationError("Header JWT invalide", error_code="INVALID_HEADER") from exc
    if header.get("alg") != "ES256":
        raise JWTVerificationError("Algorithme non autorisé", error_code="INVALID_ALGORITHM")
    if "kid" not in header or header["kid"] is None or header["kid"] == "":
        raise JWTVerificationError("Header JWT sans kid", error_code="MISSING_KID")
    kid = header["kid"]
    if not isinstance(kid, str) or not kid.strip() or len(kid) > 255:
        raise JWTVerificationError("Format kid invalide", error_code="INVALID_KID")
    return kid


_REQUIRED = ["sub", "session_id", "role", "is_anonymous", "aal", "iss", "aud", "exp", "iat"]


def _is_valid_uuid(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        UUID(value)
        return True
    except (ValueError, TypeError):
        return False


def _verify_token_structure(claims: dict[str, Any], config: dict[str, Any], *,
                            check_order: bool = True) -> JWTClaims:
    for claim in _REQUIRED:
        if claim not in claims:
            raise JWTVerificationError("Claim obligatoire manquant", error_code="MISSING_CLAIM")
    if not _is_valid_uuid(claims["sub"]):
        raise JWTVerificationError("Claim sub invalide", error_code="INVALID_SUB")
    if not _is_valid_uuid(claims["session_id"]):
        raise JWTVerificationError("Claim session_id invalide", error_code="INVALID_SESSION_ID")
    if claims["role"] != "authenticated":
        raise JWTVerificationError("Rôle technique invalide", error_code="INVALID_ROLE")
    if claims["is_anonymous"] is not False:
        raise JWTVerificationError("Token anonyme interdit", error_code="ANONYMOUS_TOKEN")
    if claims["aal"] not in ("aal1", "aal2"):
        raise JWTVerificationError("Niveau AAL invalide", error_code="INVALID_AAL")
    if claims["iss"] != config["issuer"]:
        raise JWTVerificationError("Issuer invalide", error_code="INVALID_ISSUER")
    if claims["aud"] != config["audience"]:
        raise JWTVerificationError("Audience invalide", error_code="INVALID_AUDIENCE")
    if type(claims["exp"]) is not int or type(claims["iat"]) is not int:
        raise JWTVerificationError("Timestamps entiers requis", error_code="INVALID_TIMESTAMP")
    if check_order and claims["iat"] > claims["exp"]:
        raise JWTVerificationError("iat postérieur à exp", error_code="INVALID_TIMESTAMP_ORDER")
    if "nbf" in claims and type(claims["nbf"]) is not int:
        raise JWTVerificationError("Claim nbf invalide", error_code="INVALID_NBF")
    return JWTClaims(**{name: claims[name] for name in _REQUIRED}, nbf=claims.get("nbf"))


def verify_supabase_jwt(token: str) -> JWTClaims:
    config = _get_jwt_config()
    _validate_config(config)
    if not isinstance(token, str) or not token or not token.isascii():
        raise JWTVerificationError("Token invalide")
    if len(token) > config["max_token_size"]:
        raise JWTVerificationError("Token trop volumineux", error_code="TOKEN_TOO_LARGE")
    kid = _extract_kid(token)

    # Rejeter les structures manifestement invalides avant toute requête JWKS.
    # Aucun claim non signé ne sert à autoriser une requête.
    try:
        unverified = jwt.decode(token, options={"verify_signature": False})
    except (InvalidTokenError, ValueError, TypeError, OverflowError) as exc:
        raise JWTVerificationError("JWT malformé", error_code="MALFORMED_TOKEN") from exc
    _verify_token_structure(unverified, config, check_order=False)

    cache = _configured_cache(config)
    try:
        signing_key = cache.get_signing_key(kid)
    except PyJWKClientConnectionError as exc:
        raise JWKSUnavailableError() from exc
    except PyJWKClientError as exc:
        if _unknown_kid(exc):
            raise JWTVerificationError("Clé de signature inconnue", error_code="UNKNOWN_KID") from exc
        raise JWKSUnavailableError() from exc
    except (PyJWKSetError, PyJWKError, ValueError, TypeError, OSError) as exc:
        raise JWKSUnavailableError() from exc

    key = signing_key.key
    if (signing_key.algorithm_name != "ES256" or not isinstance(key, ec.EllipticCurvePublicKey)
            or not isinstance(key.curve, ec.SECP256R1)):
        raise JWTVerificationError("Clé de vérification non ES256/P-256", error_code="INVALID_KEY")
    try:
        claims = jwt.decode(
            token, key, algorithms=["ES256"], issuer=config["issuer"],
            audience=config["audience"], leeway=config["clock_tolerance"],
            options={"require": _REQUIRED, "strict_aud": True,
                     "verify_signature": True, "verify_exp": True,
                     "verify_iat": True, "verify_nbf": True,
                     "verify_iss": True, "verify_aud": True},
        )
    except ExpiredSignatureError:
        raise JWTVerificationError("Token expiré", error_code="TOKEN_EXPIRED")
    except ImmatureSignatureError:
        raise JWTVerificationError("Token pas encore valide", error_code="TOKEN_IMMATURE")
    except InvalidIssuerError:
        raise JWTVerificationError("Issuer invalide", error_code="INVALID_ISSUER")
    except InvalidAudienceError:
        raise JWTVerificationError("Audience invalide", error_code="INVALID_AUDIENCE")
    except InvalidAlgorithmError:
        raise JWTVerificationError("Algorithme non autorisé", error_code="INVALID_ALGORITHM")
    except InvalidSignatureError:
        raise JWTVerificationError("Signature invalide", error_code="INVALID_SIGNATURE")
    except InvalidKeyError:
        raise JWTVerificationError("Clé de vérification invalide", error_code="INVALID_KEY")
    except MissingRequiredClaimError:
        raise JWTVerificationError("Claim requis manquant", error_code="MISSING_CLAIM")
    except (InvalidTokenError, ValueError, TypeError, OverflowError):
        raise JWTVerificationError("Token invalide", error_code="INVALID_TOKEN")
    return _verify_token_structure(claims, config)
