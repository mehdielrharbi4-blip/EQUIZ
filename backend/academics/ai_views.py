from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status

from accounts.permissions import IsTeacherUser
from .gemini_service import generate_synthesis
from .rag.llm_client import LLMInvalidJSON, LLMUnavailable


@api_view(["POST"])
@permission_classes([IsTeacherUser])
def ai_synthesis_view(request):
    data = request.data if isinstance(request.data, dict) else {}
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return Response(
            {"error": "Le champ 'text' est requis pour générer une synthèse."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        summary = generate_synthesis(text=text, language=str(data.get("language", "fr")))
    except LLMUnavailable:
        return Response({"code": "LLM_UNAVAILABLE", "error": "Le modèle local ne répond pas."},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE)
    except LLMInvalidJSON:
        return Response({"code": "LLM_INVALID_RESPONSE", "error": "Réponse du modèle inexploitable."},
                        status=status.HTTP_502_BAD_GATEWAY)
    return Response({"synthesis": summary}, status=status.HTTP_200_OK)
