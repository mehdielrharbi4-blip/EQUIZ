from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .gemini_service import generate_synthesis


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def ai_synthesis_view(request):
    text = request.data.get("text", "")
    language = request.data.get("language", "fr")

    if not isinstance(text, str) or not text.strip():
        return Response(
            {"error": "Le champ 'text' est requis pour générer une synthèse."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        summary = generate_synthesis(text=text, language=language)
        return Response({"synthesis": summary}, status=status.HTTP_200_OK)
    except RuntimeError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    except Exception as exc:
        return Response(
            {"error": f"Erreur lors de l'appel Gemini: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
