# backend/academics/management/commands/rag_selftest.py
"""Commande de diagnostic RAG : vérifie Ollama, les modèles et la génération."""
from django.core.management.base import BaseCommand
from academics.rag.llm_client import health, chat_json, LLM_MODEL, EMBED_MODEL
from academics.rag.prompts import QUESTION_SCHEMA, build_system_prompt, build_user_message
from academics.rag.validate import validate_draft

class Command(BaseCommand):
    help = "Diagnostic RAG : Ollama, modèles, génération test."
    def handle(self, *args, **options):
        self.stdout.write("=== État d'Ollama ===")
        h = health()
        for key, value in h.items():
            self.stdout.write(f"  {key}: {value}")
        if not h["ollama"]:
            self.stderr.write(self.style.ERROR("Ollama injoignable."))
            return
        if not h["models_present"]:
            self.stderr.write(self.style.ERROR(f"Modèles manquants : {LLM_MODEL} ou {EMBED_MODEL}"))
            return
        self.stdout.write("\n=== Test de génération ===")
        chunk_text = "Python est un langage de programmation interprété, multiparadigme et multiplateformes."
        system = build_system_prompt(language="fr", orientation="knowledge", difficulty="easy", stems="", instructions="")
        user = build_user_message(chunk_text)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        try:
            raw = chat_json(messages, QUESTION_SCHEMA, model=LLM_MODEL, seed=42, temperature=0.3)
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"Échec : {exc}"))
            return
        result = validate_draft(raw, chunk_text=chunk_text, existing_fingerprints=set())
        if result["ok"]:
            self.stdout.write(self.style.SUCCESS(f"Question générée : {result['draft']['stem'][:80]}..."))
            self.stdout.write(f"  Flags : {result['flags']}")
        else:
            self.stderr.write(self.style.ERROR(f"Validation échouée : {result['errors']}"))
