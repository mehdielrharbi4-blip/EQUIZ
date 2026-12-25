# backend/academics/tests_rag_pure.py
"""Tests unitaires des fonctions pures RAG (extract, chunking, BM25)."""
from __future__ import annotations
import io
import unittest
from pypdf import PdfWriter
from academics.rag.bm25 import BM25, _tokenize
from academics.rag.chunking import chunk_pages
from academics.rag.extract import ExtractionError, clean_pages, extract_pages, has_text

def _make_pdf_bytes(*page_texts: str) -> bytes:
    writer = PdfWriter()
    for text in page_texts:
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()

class ExtractPagesTests(unittest.TestCase):
    def test_valid_pdf_returns_list_of_pages(self) -> None:
        pdf_bytes = _make_pdf_bytes("page1", "page2")
        pages = extract_pages(pdf_bytes)
        self.assertEqual(len(pages), 2)
        self.assertEqual(pages[0]["page"], 1)
        self.assertEqual(pages[1]["page"], 2)
    def test_invalid_bytes_raise_extraction_error(self) -> None:
        with self.assertRaises(ExtractionError):
            extract_pages(b"not a pdf at all")
    def test_empty_bytes_raise_extraction_error(self) -> None:
        with self.assertRaises(ExtractionError):
            extract_pages(b"")
    def test_non_bytes_raise_extraction_error(self) -> None:
        with self.assertRaises(ExtractionError):
            extract_pages("not bytes")  # type: ignore[arg-type]

class CleanPagesTests(unittest.TestCase):
    def test_recolle_cesures(self) -> None:
        pages = [{"page": 1, "text": "calcu-\nlateur performant"}]
        cleaned = clean_pages(pages)
        self.assertIn("calculateur", cleaned[0]["text"])
    def test_normalise_ligatures(self) -> None:
        pages = [{"page": 1, "text": "ﬁnalement ﬂou"}]
        cleaned = clean_pages(pages)
        self.assertIn("finalement", cleaned[0]["text"])
        self.assertIn("flou", cleaned[0]["text"])
    def test_supprime_en_tetes_repetitifs(self) -> None:
        pages = [
            {"page": 1, "text": "Université X — Cours d'algo\nChapitre 1 : introduction"},
            {"page": 2, "text": "Université X — Cours d'algo\nChapitre 2 : graphes"},
            {"page": 3, "text": "Université X — Cours d'algo\nChapitre 3 : arbres"},
        ]
        cleaned = clean_pages(pages)
        for p in cleaned:
            self.assertNotIn("Université X", p["text"])
            self.assertIn("Chapitre", p["text"])
    def test_conserve_accents_francais(self) -> None:
        pages = [{"page": 1, "text": "élève français été"}]
        cleaned = clean_pages(pages)
        self.assertIn("élève", cleaned[0]["text"])
    def test_conserve_texte_arabe(self) -> None:
        pages = [{"page": 1, "text": "مرحبا بالعالم"}]
        cleaned = clean_pages(pages)
        self.assertIn("مرحبا", cleaned[0]["text"])

class HasTextTests(unittest.TestCase):
    def test_sufficient_text(self) -> None:
        pages = [{"page": 1, "text": "a" * 250}]
        self.assertTrue(has_text(pages, min_chars=200))
    def test_insufficient_text(self) -> None:
        pages = [{"page": 1, "text": "a" * 100}]
        self.assertFalse(has_text(pages, min_chars=200))
    def test_spaces_not_counted(self) -> None:
        pages = [{"page": 1, "text": " " * 500}]
        self.assertFalse(has_text(pages, min_chars=200))

class ChunkingTests(unittest.TestCase):
    def test_no_empty_chunks(self) -> None:
        pages = [{"page": 1, "text": "Phrase un. Phrase deux. Phrase trois."}]
        chunks = chunk_pages(pages, target_chars=20, overlap=5)
        self.assertGreater(len(chunks), 0)
        for chunk in chunks:
            self.assertTrue(chunk["text"].strip())
    def test_idx_contiguous_from_zero(self) -> None:
        pages = [{"page": 1, "text": "Mot. " * 200}]
        chunks = chunk_pages(pages, target_chars=100, overlap=20)
        self.assertEqual([c["idx"] for c in chunks], list(range(len(chunks))))
    def test_empty_page_produces_no_chunk(self) -> None:
        pages = [{"page": 1, "text": ""}, {"page": 2, "text": ""}]
        chunks = chunk_pages(pages, target_chars=100, overlap=10)
        self.assertEqual(chunks, [])
    def test_text_hash_is_sha256_hex(self) -> None:
        pages = [{"page": 1, "text": "Bonjour le monde."}]
        chunks = chunk_pages(pages, target_chars=100, overlap=10)
        self.assertEqual(len(chunks[0]["text_hash"]), 64)
        int(chunks[0]["text_hash"], 16)

class BM25Tests(unittest.TestCase):
    def test_ranking_contains_term(self) -> None:
        docs = ["Le chat mange la souris", "Le chien court dans le jardin", "Le chat et le chien sont amis"]
        bm25 = BM25(docs)
        scores = bm25.scores("chat")
        self.assertGreater(scores[0], scores[1])
        self.assertGreater(scores[2], scores[1])
    def test_accents_ignored(self) -> None:
        docs = ["Éléphant", "elephant", "ÉLÉPHANT"]
        bm25 = BM25(docs)
        scores = bm25.scores("elephant")
        self.assertAlmostEqual(scores[0], scores[1])
        self.assertAlmostEqual(scores[1], scores[2])
    def test_stop_words_ignored(self) -> None:
        docs = ["le chat", "le chien"]
        bm25 = BM25(docs)
        scores = bm25.scores("le")
        self.assertEqual(scores, [0.0, 0.0])
    def test_empty_corpus_returns_empty(self) -> None:
        bm25 = BM25([])
        self.assertEqual(bm25.scores("chat"), [])

if __name__ == "__main__":
    unittest.main()
