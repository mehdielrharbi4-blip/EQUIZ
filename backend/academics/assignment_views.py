"""Drafts and deadlines for assignments (manual, JSON or AI questions), with immutable submissions."""
import hashlib
import random
import uuid

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from accounts.permissions import IsTeacherUser, IsStudentUser
from .catalog import QUESTION_TYPES, module_orientations
from .models import AssignmentAttempt, Document, FastAssignment, FastAssignmentSubmission
from .module_views import ModuleBase, locked_active_teacher, missing, module_students, visible_modules
from .question_format import DIFFICULTIES, question_fields, shuffle_choices
from .quiz_rules import score_question

SOURCES = ("manual", "json", "ai")
MAX_QUESTIONS = 30


class DraftInput(serializers.Serializer):
    title = serializers.CharField(max_length=180)
    kind = serializers.ChoiceField(choices=("homework",), default="homework")
    due_at = serializers.DateTimeField()
    config = serializers.DictField()
    recipients = serializers.ListField(child=serializers.UUIDField(), required=False, allow_empty=False, max_length=2000)


class AssignmentConfiguration(serializers.Serializer):
    source = serializers.ChoiceField(choices=SOURCES)
    response_format = serializers.ChoiceField(choices=("single",), default="single")
    module = serializers.UUIDField()
    chapters = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=100)
    orientations = serializers.ListField(child=serializers.ChoiceField(choices=QUESTION_TYPES), default=list, max_length=8)
    difficulty = serializers.ChoiceField(choices=DIFFICULTIES)
    count = serializers.IntegerField(min_value=1, max_value=MAX_QUESTIONS)
    language = serializers.ChoiceField(choices=("fr", "en", "ar"), default="fr")

    def validate(self, attrs):
        if not set(self.initial_data) <= set(self.fields):
            raise ValidationError({"message": "Paramètres de devoir inconnus."})
        for field in ("chapters", "orientations"):
            if len(set(attrs[field])) != len(attrs[field]):
                raise ValidationError({"message": "Une sélection apparaît plusieurs fois."})
        if len(attrs["orientations"]) > attrs["count"]:
            raise ValidationError({"message": "Le devoir doit avoir au moins une question par orientation sélectionnée."})
        return attrs


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def _question_source(raw, source_mode, chapters, documents):
    """Resolve the chapter on the server: client-provided titles are never trusted."""
    given = raw.get("source") if isinstance(raw.get("source"), dict) else {}
    if source_mode == "ai":
        document = documents.get(_uuid(given.get("document_id")))
        if document is None:
            raise ValueError("source introuvable dans les chapitres choisis")
        pages = given.get("pages") if isinstance(given.get("pages"), list) else []
        chapter = chapters[document.chapitre_id]
        extra = {"document_id": str(document.pk), "document_name": document.nom,
                 "pages": [page for page in pages if type(page) is int and page > 0][:50],
                 "excerpt": str(given.get("excerpt", ""))[:600]}
    else:
        chosen = raw.get("chapter") or given.get("chapter")
        if chosen:
            chapter = chapters.get(_uuid(chosen))
        else:
            chapter = next(iter(chapters.values())) if len(chapters) == 1 else None
        if chapter is None:
            raise ValueError("précisez un chapitre parmi les chapitres choisis")
        extra = {}
    return {"chapter": str(chapter.pk), "chapter_title": chapter.titre, **extra}


def build_questions(rows, config, module):
    chapters = {chapter.pk: chapter for chapter in module.chapitres.filter(
        pk__in=config["chapters"], date_archivage__isnull=True)}
    if len(chapters) != len(config["chapters"]):
        raise ValueError("Un chapitre sélectionné est inaccessible.")
    documents = {doc.pk: doc for doc in Document.objects.filter(
        chapitre_id__in=chapters, date_archivage__isnull=True).defer("pages")}
    allowed = module_orientations(module)
    fallback = config["orientations"][0] if config["orientations"] else allowed[0]
    questions = []
    for index, raw in enumerate(rows, 1):
        try:
            if not isinstance(raw, dict):
                raise ValueError("objet attendu")
            data = dict(raw)
            if isinstance(data.get("correct"), str):
                data["correct"] = [data["correct"]]
            explanations = data.get("explanations")
            if not isinstance(explanations, list):
                explanations = []
            data["explanations"] = [str(e).strip() or "-" for e in (explanations + ["-"] * 4)[:4]]
            content = question_fields(data)
            orientation = raw.get("orientation") or fallback
            if orientation not in allowed:
                raise ValueError("orientation désactivée pour ce module")
            questions.append({
                "id": f"q{index}", **content, "difficulty": config["difficulty"], "orientation": orientation,
                "source": _question_source(raw, config["source"], chapters, documents),
            })
        except ValueError as error:
            raise ValueError(f"Question {index} : {error}.") from error
    return questions


def is_closed(assignment):
    return timezone.now() >= assignment.due_at


def publishable(assignment):
    return (not assignment.published and not is_closed(assignment) and bool(assignment.questions)
            and assignment.config.get("source") in SOURCES)


def info(assignment):
    chapters = list(dict.fromkeys(
        row.get("source", {}).get("chapter_title") for row in assignment.questions
        if row.get("source", {}).get("chapter_title")
    ))
    return {"id": str(assignment.pk), "title": assignment.title, "module": assignment.module.titre,
            "chapters": assignment.config.get("chapter_titles", chapters),
            "closed": is_closed(assignment), "due_at": assignment.due_at.isoformat(),
            "published": assignment.published, "count": len(assignment.questions), "kind": assignment.kind,
            "format": assignment.config["response_format"], "difficulty": assignment.config.get("difficulty"),
            "orientations": assignment.config.get("orientations", []),
            "publishable": publishable(assignment)}


def assignments_for(user):
    rows = FastAssignment.objects.filter(module__in=visible_modules(user), archived_at__isnull=True).select_related("module").defer("question_pool")
    if user.role == "STUDENT":
        target = Exists(FastAssignment.recipients.through.objects.filter(fastassignment_id=OuterRef("pk"), user_id=user.pk))
        rows = rows.filter(Q(all_students=True) | Q(target), published=True)
    return rows


class TeacherAssignments(ModuleBase):
    permission_classes = [IsTeacherUser]

    def get(self, request):
        return Response([info(row) for row in assignments_for(request.user).order_by("-created_at")[:200]])

    @transaction.atomic
    def post(self, request):
        form = DraftInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        raw_config = dict(data["config"])
        rows = raw_config.pop("questions", None)
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_QUESTIONS:
            return Response({"code": "INVALID_QUESTIONS", "message": f"Fournissez entre 1 et {MAX_QUESTIONS} questions."}, status=400)
        raw_config["count"] = len(rows)  # the stored count is always the real number
        settings = AssignmentConfiguration(data=raw_config)
        settings.is_valid(raise_exception=True)
        config = settings.validated_data
        if data["due_at"] <= timezone.now():
            return Response({"code": "DEADLINE_PAST", "message": "Choisissez une échéance future."}, status=400)
        teacher = locked_active_teacher(request.user)
        module = visible_modules(teacher).select_for_update(of=("self",)).filter(pk=config["module"]).first() if teacher else None
        if module is None:
            return missing()
        recipients = data.get("recipients")
        if recipients is not None:
            valid = list(module_students(module).filter(pk__in=recipients).values_list("pk", flat=True))
            if len(valid) != len(recipients):
                return Response({"code": "INVALID_RECIPIENTS", "message": "Un destinataire est en double ou n’a plus accès au module."}, status=400)
        try:
            questions = build_questions(rows, config, module)
        except ValueError as error:
            return Response({"code": "INVALID_QUESTIONS", "message": str(error)}, status=400)
        titles = list(module.chapitres.filter(pk__in=config["chapters"]).order_by("date_creation").values_list("titre", flat=True))
        snapshot = {**config, "module": str(module.pk), "chapters": [str(pk) for pk in config["chapters"]],
                    "chapter_titles": titles}
        assignment = FastAssignment.objects.create(module=module, title=data["title"], due_at=data["due_at"],
            config=snapshot, questions=questions, kind=data["kind"], all_students=recipients is None)
        if recipients is not None:
            assignment.recipients.set(valid)
        return Response(info(assignment), status=201)


class TeacherAssignmentDetail(ModuleBase):
    permission_classes = [IsTeacherUser]

    def get(self, request, assignment_id):
        assignment = assignments_for(request.user).filter(pk=assignment_id).first()
        if assignment is None:
            return missing()
        results = assignment.fastassignmentsubmission_set.values("student__prenom", "student__nom", "score", "submitted_at")
        return Response({**info(assignment), "questions": assignment.questions, "results": list(results)})

    @transaction.atomic
    def post(self, request, assignment_id):
        assignment = assignments_for(request.user).select_for_update(of=("self",)).filter(pk=assignment_id).first()
        if assignment is None:
            return missing()
        if not isinstance(request.data, dict):
            return Response({"code": "INVALID_ACTION"}, status=400)
        action = request.data.get("action")
        if action == "delete" and set(request.data) == {"action"}:
            assignment.archived_at = timezone.now()
            assignment.save(update_fields=["archived_at"])
            return Response({"ok": True})
        if assignment.published or assignment.due_at <= timezone.now():
            return Response({"code": "ASSIGNMENT_CLOSED"}, status=409)
        if action == "publish" and set(request.data) == {"action"}:
            if not publishable(assignment):
                return Response({"code": "LEGACY_ASSIGNMENT_READ_ONLY", "message": "Ancien brouillon en lecture seule : créez un nouveau devoir."}, status=409)
            if not assignment.all_students and not assignment.recipients.filter(pk__in=module_students(assignment.module)).exists():
                return Response({"code": "INVALID_RECIPIENTS", "message": "Aucun destinataire n’a encore accès au module."}, status=409)
            assignment.published = True
            assignment.save(update_fields=["published"])
            return Response(info(assignment))
        return Response({"code": "INVALID_ACTION"}, status=400)


def ordered(assignment, student):
    """Deterministic per-student order of the frozen questions."""
    seed = int(hashlib.sha256(f"{assignment.pk}:{student.pk}".encode()).hexdigest(), 16)
    rng = random.Random(seed)
    rows = list(assignment.questions)
    rng.shuffle(rows)
    return [shuffle_choices(row, rng) for row in rows]


def assigned_questions(assignment, student):
    # Orders already frozen for older assignments stay authoritative.
    attempt = AssignmentAttempt.objects.filter(assignment=assignment, student=student).first()
    return attempt.questions if attempt else ordered(assignment, student)


class StudentAssignments(ModuleBase):
    permission_classes = [IsStudentUser]

    def get(self, request):
        rows = list(assignments_for(request.user).order_by("due_at")[:200])
        done = set(FastAssignmentSubmission.objects.filter(student=request.user, assignment__in=rows).values_list("assignment_id", flat=True))
        return Response([{**info(row), "submitted": row.pk in done} for row in rows])


class StudentAssignmentDetail(ModuleBase):
    permission_classes = [IsStudentUser]

    @transaction.atomic
    def get(self, request, assignment_id):
        assignment = assignments_for(request.user).select_for_update(of=("self",)).filter(pk=assignment_id).first()
        if assignment is None:
            return missing()
        if not assignment.questions:
            return Response({"code": "LEGACY_ASSIGNMENT", "message": "Cette ancienne activité n'est plus disponible."}, status=410)
        submission = FastAssignmentSubmission.objects.filter(assignment=assignment, student=request.user).first()
        out = {**info(assignment), "submitted": bool(submission)}
        if submission and out["closed"]:
            questions = submission.questions or assigned_questions(assignment, request.user)
            out.update(score=submission.score, questions=[
                {**question, "submitted": answer} for question, answer in zip(questions, submission.answers)
            ])
        elif not submission and not out["closed"]:
            out["questions"] = [{key: question[key] for key in ("stem", "choices")} for question in assigned_questions(assignment, request.user)]
        return Response(out)

    @transaction.atomic
    def post(self, request, assignment_id):
        assignment = assignments_for(request.user).select_for_update(of=("self",)).filter(pk=assignment_id).first()
        if assignment is None:
            return missing()
        if not assignment.questions:
            return Response({"code": "LEGACY_ASSIGNMENT", "message": "Cette ancienne activité n'est plus disponible."}, status=410)
        if timezone.now() >= assignment.due_at or FastAssignmentSubmission.objects.filter(assignment=assignment, student=request.user).exists():
            return Response({"code": "ASSIGNMENT_CLOSED"}, status=409)
        answers = request.data.get("answers") if isinstance(request.data, dict) else None
        if not isinstance(answers, list) or len(answers) != len(assignment.questions):
            return Response({"code": "INVALID_ANSWERS"}, status=400)
        rows = assigned_questions(assignment, request.user)
        try:
            score = sum(score_question(question["correct"], answer, assignment.config["response_format"],
                        option_count=len(question["choices"])) for question, answer in zip(rows, answers))
        except ValueError:
            return Response({"code": "INVALID_ANSWERS"}, status=400)
        FastAssignmentSubmission.objects.create(assignment=assignment, student=request.user, answers=answers,
                                               questions=rows, score=score)
        return Response({"submitted": True}, status=201)
