import os
from google import genai


DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def get_gemini_client() -> genai.Client:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured on the server.")
    return genai.Client(api_key=api_key)


def generate_synthesis(text: str, language: str = "fr") -> str:
    clean_text = (text or "").strip()
    if not clean_text:
        raise ValueError("Text content is required for synthesis.")

    lang_label = {
        "fr": "français",
        "en": "English",
        "ar": "العربية",
    }.get(language, "français")

    prompt = (
        f"Tu es un assistant pédagogique expert. Rédige une synthèse claire, structurée "
        f"et rigoureuse en {lang_label} du contenu de cours suivant.\n"
        f"Mets en évidence : 1) les idées clés, 2) les définitions/notions essentielles, "
        f"3) les points à retenir pour l'examen.\n\n"
        f"CONTENU :\n{clean_text[:30000]}"
    )

    client = get_gemini_client()
    response = client.models.generate_content(
        model=DEFAULT_MODEL,
        contents=prompt,
    )
    return (response.text or "").strip()
