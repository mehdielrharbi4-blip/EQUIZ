# backend/academics/rag/jobs.py
"""Orchestration des GenerationJob : thread, verrou global, annulation."""
from __future__ import annotations
import random
import threading
import uuid
from django.db import connection, transaction
from django.utils import timezone
from accounts.models import User
from ..models import Chapitre, Document, DocumentChunk, FastAssignment, GenerationJob, Module
from ..question_format import fingerprint, shuffle_choices
from .llm_client import LLMInvalidJSON, LLMUnavailable, LLM_MODEL, chat_json_with_fallback
from .prompts import QUESTION_SCHEMA, build_system_prompt, build_user_message
from .validate import validate_draft

_MODEL_LOCK = threading.Lock()
_USER_LOCKS: dict[str, threading.Lock] = {}
_USER_LOCKS_GUARD = threading.Lock()
_CANCEL_EVENTS: dict[str, threading.Event] = {}

def _user_lock(owner_id: str) -> threading.Lock:
    with _USER_LOCKS_GUARD:
        lock = _USER_LOCKS.get(owner_id)
        if lock is None:
            lock = threading.Lock()
            _USER_LOCKS[owner_id] = lock
        return lock

def fail_stale_jobs() -> int:
    """Called once when the web server starts: no thread survives a restart."""
    now = timezone.now()
    Document.objects.filter(extraction=Document.EXTRACTION_PENDING).update(extraction=Document.EXTRACTION_FAILED)
    return GenerationJob.objects.filter(
        status__in=[GenerationJob.STATUS_QUEUED, GenerationJob.STATUS_RUNNING]
    ).update(status=GenerationJob.STATUS_FAILED, finished_at=now, error="Redémarrage serveur")

def _append_draft(job: GenerationJob, draft: dict) -> None:
    with transaction.atomic():
        job.refresh_from_db(fields=["drafts", "progress"])
        drafts = list(job.drafts or [])
        drafts.append(draft)
        progress = dict(job.progress or {})
        progress["done"] = progress.get("done", 0) + 1
        job.drafts = drafts
        job.progress = progress
        job.save(update_fields=["drafts", "progress"])

def _append_warning(job: GenerationJob, message: str) -> None:
    with transaction.atomic():
        job.refresh_from_db(fields=["warnings", "progress"])
        warnings = list(job.warnings or [])
        warnings.append(message)
        progress = dict(job.progress or {})
        progress["failed"] = progress.get("failed", 0) + 1
        job.warnings = warnings
        job.progress = progress
        job.save(update_fields=["warnings", "progress"])

def _existing_fingerprints(chapter: Chapitre) -> set[str]:
    """Stems already used for this chapter in the module's assignments."""
    seen: set[str] = set()
    for questions in FastAssignment.objects.filter(module_id=chapter.module_id, archived_at__isnull=True
                                                   ).values_list("questions", flat=True):
        for row in questions or []:
            if (row.get("source") or {}).get("chapter") == str(chapter.pk) and isinstance(row.get("stem"), str):
                seen.add(fingerprint(row["stem"]))
    return seen

def _chunk_ids(chapter: Chapitre, document_ids: list[str] | None) -> list:
    qs = DocumentChunk.objects.filter(
        document__chapitre=chapter, document__extraction=Document.EXTRACTION_READY,
        document__date_archivage__isnull=True,
    )
    if document_ids:
        qs = qs.filter(document_id__in=document_ids)
    ids = list(qs.values_list("pk", flat=True))
    random.shuffle(ids)
    return ids

def _mixed_chunk_ids(chapters: list, document_ids: list[str] | None) -> list:
    """Alternate between chapters so that each selected chapter is covered."""
    pools = [ids for ids in (_chunk_ids(chapter, document_ids) for chapter in chapters) if ids]
    random.shuffle(pools)
    mixed: list = []
    for rank in range(max(map(len, pools), default=0)):
        mixed.extend(pool[rank] for pool in pools if rank < len(pool))
    return mixed

def _support(sentence: str, text: str) -> float:
    """1.0 for a verbatim quote, otherwise the share of its words found in the chunk."""
    words = sentence.lower().split()
    if not words:
        return 0.0
    if sentence in text:
        return 1.0
    present = set(text.lower().split())
    return round(sum(word in present for word in words) / len(words), 2)

def _cancelled(job: GenerationJob, cancel_event: threading.Event) -> bool:
    # The database is checked too: the cancel request may reach another process.
    return cancel_event.is_set() or GenerationJob.objects.filter(
        pk=job.pk, status=GenerationJob.STATUS_CANCELLED).exists()

def _generate_one(job: GenerationJob, chunk_id, existing_fps: set[str], cancel_event: threading.Event,
                  orientation: str, unique: bool = False) -> str | None:
    """Append one draft. Returns "LLM_UNAVAILABLE" when the model could not be reached."""
    chunk = DocumentChunk.objects.select_related("document__chapitre").filter(pk=chunk_id).first()
    if chunk is None:
        _append_warning(job, "Aucun chunk disponible : réindexez les documents.")
        return None
    job.refresh_from_db(fields=["drafts"])
    stems = " ; ".join((d.get("stem", "")[:80] for d in (job.drafts or [])[-5:]))
    system = build_system_prompt(language=job.language, orientation=orientation,
        difficulty=job.difficulty, stems=stems, instructions=job.instructions)
    user = build_user_message(chunk.text)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    attempts = [(0.3, job.seed), (0.2, job.seed + 1), (0.4, job.seed + 2)]
    last_error: str | None = None
    unavailable = False
    for temperature, seed in attempts:
        if _cancelled(job, cancel_event):
            return None
        try:
            with _MODEL_LOCK:
                raw = chat_json_with_fallback(messages, QUESTION_SCHEMA, seed=seed, temperature=temperature)
        except LLMUnavailable as exc:
            last_error, unavailable = f"LLM indisponible : {exc}", True
            continue
        except LLMInvalidJSON as exc:
            last_error, unavailable = f"JSON invalide : {exc}", False
            continue
        unavailable = False
        result = validate_draft(raw, chunk_text=chunk.text, existing_fingerprints=existing_fps)
        if not (result["ok"] and result["draft"]):
            last_error = "; ".join(result["errors"]) or "Brouillon non conforme"
            continue
        if unique and "NEAR_DUPLICATE" in result["flags"]:
            last_error = "Question déjà posée"
            continue
        draft = result["draft"]
        sentence = draft.get("evidence", "")[:200]
        shuffled = shuffle_choices(draft, random.Random(seed))
        shuffled.update(
            draft_id=str(uuid.uuid4()), difficulty=job.difficulty, orientation=orientation,
            correct=shuffled["correct"][0], flags=result["flags"],
            source={
                "document_id": str(chunk.document_id), "document_name": chunk.document.nom,
                "chapter_title": chunk.document.chapitre.titre,
                "chunk_id": str(chunk.pk), "pages": list(range(chunk.page_start, chunk.page_end + 1)),
                "excerpt": chunk.text[:600], "support_sentence": sentence,
                "support_score": _support(sentence, chunk.text),
            },
        )
        existing_fps.add(fingerprint(shuffled["stem"]))
        _append_draft(job, shuffled)
        return None
    _append_warning(job, last_error or "Échec de génération")
    return "LLM_UNAVAILABLE" if unavailable else None

def _run_job(job_id: str, document_ids: list[str] | None = None, practice: dict | None = None) -> None:
    cancel_event = _CANCEL_EVENTS.get(job_id)
    if cancel_event is None:
        return
    try:
        with transaction.atomic():
            job = GenerationJob.objects.select_for_update().get(pk=job_id)
            if job.status != GenerationJob.STATUS_QUEUED:
                return
            job.status = GenerationJob.STATUS_RUNNING
            job.started_at = timezone.now()
            job.progress = {"requested": job.requested_count, "done": 0, "failed": 0}
            job.save(update_fields=["status", "started_at", "progress"])
        chapter = job.chapter
        if practice:
            # Student practice: no teacher review, questions only need to differ within the quiz.
            existing_fps: set[str] = set()
            chunk_ids = _mixed_chunk_ids(list(Chapitre.objects.filter(pk__in=practice["chapters"])), None)
            orientations = practice["orientations"]
        else:
            existing_fps = _existing_fingerprints(chapter)
            chunk_ids = _chunk_ids(chapter, document_ids)
            orientations = [job.orientation]
        if not chunk_ids:
            _append_warning(job, "Aucun chunk disponible : réindexez les documents.")
        failure = None
        for index in range(job.requested_count if chunk_ids else 0):
            if _cancelled(job, cancel_event):
                break
            # Every chunk is used once before any chunk is reused.
            failure = _generate_one(job, chunk_ids[index % len(chunk_ids)], existing_fps, cancel_event,
                                    orientations[index % len(orientations)], unique=bool(practice))
            if practice and failure == "LLM_UNAVAILABLE":
                break
        with transaction.atomic():
            job = GenerationJob.objects.select_for_update().get(pk=job_id)
            if job.status != GenerationJob.STATUS_RUNNING:
                return  # cancelled (or failed at restart) in the meantime
            done = (job.progress or {}).get("done", 0)
            job.status = GenerationJob.STATUS_DONE if done > 0 else GenerationJob.STATUS_FAILED
            if not done and failure:
                job.error = failure
            job.finished_at = timezone.now()
            job.save(update_fields=["status", "error", "finished_at"])
    except Exception as exc:
        GenerationJob.objects.filter(pk=job_id).update(
            status=GenerationJob.STATUS_FAILED, error=str(exc)[:500], finished_at=timezone.now())
    finally:
        _CANCEL_EVENTS.pop(job_id, None)

def _thread_main(job_id: str, document_ids: list[str] | None, practice: dict | None) -> None:
    try:
        _run_job(job_id, document_ids, practice)
    finally:
        connection.close()

def create_job(*, owner, module: Module, chapter: Chapitre, count: int, difficulty: str,
               orientation: str, language: str = "fr", instructions: str = "",
               document_ids: list[str] | None = None, seed: int | None = None,
               practice: dict | None = None) -> dict:
    if not 1 <= count <= 20:
        raise ValueError("count doit être entre 1 et 20")
    if difficulty not in ("easy", "medium", "hard"):
        raise ValueError("difficulty invalide")
    lock = _user_lock(str(owner.pk))
    if not lock.acquire(blocking=False):
        raise PermissionError("GENERATION_BUSY")
    try:
        with transaction.atomic():
            # Row lock so two processes cannot both pass the "one active job" check.
            User.objects.select_for_update().get(pk=owner.pk)
            if GenerationJob.objects.filter(owner=owner,
                    status__in=[GenerationJob.STATUS_QUEUED, GenerationJob.STATUS_RUNNING]).exists():
                raise PermissionError("GENERATION_BUSY")
            job = GenerationJob.objects.create(
                owner=owner, module=module, chapter=chapter, requested_count=count,
                difficulty=difficulty, orientation=orientation, language=language,
                instructions=instructions[:300],
                seed=seed if seed is not None and 0 <= seed < 2**31 - 3 else random.randint(0, 2**31 - 4),
                model=LLM_MODEL, progress={"requested": count, "done": 0, "failed": 0},
            )
        _CANCEL_EVENTS[str(job.pk)] = threading.Event()
        thread = threading.Thread(target=_thread_main, args=(str(job.pk), document_ids, practice), daemon=True)
        thread.start()
        return {"job_id": str(job.pk), "status": job.status, "queue_position": 0}
    finally:
        lock.release()

def cancel_job(job_id: str, owner) -> bool:
    try:
        job = GenerationJob.objects.get(pk=job_id, owner=owner)
    except GenerationJob.DoesNotExist:
        return False
    if job.status not in (GenerationJob.STATUS_QUEUED, GenerationJob.STATUS_RUNNING):
        return False
    event = _CANCEL_EVENTS.get(str(job.pk))
    if event is not None:
        event.set()
    with transaction.atomic():
        job.refresh_from_db()
        if job.status in (GenerationJob.STATUS_QUEUED, GenerationJob.STATUS_RUNNING):
            job.status = GenerationJob.STATUS_CANCELLED
            job.finished_at = timezone.now()
            job.save(update_fields=["status", "finished_at"])
    return True
