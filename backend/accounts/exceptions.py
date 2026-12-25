"""
Exceptions personnalisées pour l'application accounts.

Ce module définit des exceptions spécifiques à l'authentification Supabase
qui correspondent aux codes de statut HTTP appropriés.
"""

from rest_framework.exceptions import APIException


class ServiceUnavailable(APIException):
    """
    Exception pour indiquer qu'un service externe est temporairement indisponible (HTTP 503).

    Utilisée quand le service JWKS de Supabase Auth n'est pas accessible.
    """

    status_code = 503
    default_detail = "Service d'authentification temporairement indisponible"
    default_code = "service_unavailable"

    def __init__(self, detail=None, code=None):
        super().__init__(detail=detail, code=code)