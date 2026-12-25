# backend/academics/rag/ingest.py
"""Ingestion asynchrone des PDF : extraction, chunking, embeddings."""
from __future__ import annotations
import threading
from django.db import connection, transaction
from . import extract, chunking
from .embeddings import EMBED_MODEL, EmbeddingError, embed
from ..models import Chapitre, Document, DocumentChunk

def _run_ingestion(document_id: str) -> None:
    try:
        document = Document.objects.get(pk=document_id)
    except Document.DoesNotExist:
        return
    try:
        from .. import document_storage as storage
        pdf_bytes = storage.download(document.pk)
    except Exception:
        with transaction.atomic():
            document.extraction = Document.EXTRACTION_FAILED
            document.save(update_fields=["extraction"])
        return
    try:
        pages = extract.extract_pages(pdf_bytes)
        pages = extract.clean_pages(pages)
    except Exception:
        with transaction.atomic():
            document.extraction = Document.EXTRACTION_FAILED
            document.save(update_fields=["extraction"])
        return
    if not extract.has_text(pages):
        with transaction.atomic():
            document.extraction = Document.EXTRACTION_NO_TEXT
            document.pages = [p["text"] for p in pages]
            document.save(update_fields=["extraction", "pages"])
        return
    try:
        chunks = chunking.chunk_pages(pages)
    except Exception:
        with transaction.atomic():
            document.extraction = Document.EXTRACTION_FAILED
            document.save(update_fields=["extraction"])
        return
    if not chunks:
        with transaction.atomic():
            document.extraction = Document.EXTRACTION_NO_TEXT
            document.pages = [p["text"] for p in pages]
            document.save(update_fields=["extraction", "pages"])
        return
    try:
        # (document, text_hash) is unique: identical repeated chunks are stored once.
        unique = list({c["text_hash"]: c for c in chunks}.values())
        chunks = [{**c, "idx": idx} for idx, c in enumerate(unique)]
        embeddings = embed([c["text"] for c in chunks])
    except EmbeddingError:
        with transaction.atomic():
            document.extraction = Document.EXTRACTION_FAILED
            document.save(update_fields=["extraction"])
        return
    with transaction.atomic():
        DocumentChunk.objects.filter(document=document).delete()
        DocumentChunk.objects.bulk_create([
            DocumentChunk(document=document, idx=c["idx"], page_start=c["page_start"],
                page_end=c["page_end"], text=c["text"], text_hash=c["text_hash"],
                embedding=emb, embed_model=EMBED_MODEL)
            for c, emb in zip(chunks, embeddings)
        ])
        document.pages = [p["text"] for p in pages]
        document.extraction = Document.EXTRACTION_READY
        document.save(update_fields=["pages", "extraction"])

def _thread_main(document_id: str) -> None:
    try:
        _run_ingestion(document_id)
    except Exception:
        Document.objects.filter(pk=document_id).update(extraction=Document.EXTRACTION_FAILED)
    finally:
        connection.close()

def start_ingestion(document: Document) -> None:
    with transaction.atomic():
        document.extraction = Document.EXTRACTION_PENDING
        document.save(update_fields=["extraction"])
    thread = threading.Thread(target=_thread_main, args=(str(document.pk),), daemon=True)
    thread.start()

def reindex_chapter(chapter: Chapitre, document_id: str | None = None) -> None:
    qs = Document.objects.filter(chapitre=chapter, date_archivage__isnull=True)
    if document_id:
        qs = qs.filter(pk=document_id)
    for doc in qs.exclude(extraction=Document.EXTRACTION_PENDING).defer("pages"):
        start_ingestion(doc)
