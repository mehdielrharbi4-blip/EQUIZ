"""
Gestionnaires d'exceptions personnalisés pour l'application accounts.

Ce module définit un gestionnaire d'exceptions DRF qui inclut
le code d'erreur dans la réponse JSON pour les erreurs d'authentification.
"""

from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def custom_exception_handler(exc, context):
    """Gestionnaire d'exceptions personnalisé qui ajoute le code d'erreur dans la réponse.

    Pour les AuthenticationFailed avec un code, ajoute le champ 'code' à la réponse.
    Pour ServiceUnavailable, assure le format standard avec 'detail' et 'code'.
    """
    response = exception_handler(exc, context)

    if response is not None:
        if isinstance(response.data, list):
            response.data = {"detail": response.data}
        # Pour AuthenticationFailed, le code est dans exc.get_codes()
        if hasattr(exc, "get_codes"):
            codes = exc.get_codes()
            if codes:
                # Si c'est une liste, prendre le premier
                if isinstance(codes, list):
                    response.data["code"] = codes[0]
                elif isinstance(codes, dict):
                    # Prendre la première valeur
                    first_key = next(iter(codes))
                    response.data["code"] = codes[first_key]
                else:
                    response.data["code"] = codes

        # Pour ServiceUnavailable (notre exception personnalisée)
        if hasattr(exc, "default_code"):
            if "code" not in response.data:
                response.data["code"] = exc.default_code

        # Assurer que 'detail' est présent
        if "detail" not in response.data and "message" in response.data:
            response.data["detail"] = response.data.pop("message")

    return response