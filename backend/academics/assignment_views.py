"""Drafts and deadlines for chapter-bank assignments, with immutable submissions."""
import hashlib
import random

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from accounts.permissions import IsTeacherUser, IsStudentUser
from .chapter_bank import bank_candidates, select_questions, shuffle_choices
from .models import AssignmentAttempt, FastAssignment, FastAssignmentSubmission
from .module_views import ModuleBase, locked_active_teacher, missing, module_students, visible_modules
from .quiz_rules import score_question
from .quiz_views import QuizConfiguration, stock_error


class DraftInput(serializers.Serializer):
    title = serializers.CharField(max_length=180)
    kind = serializers.ChoiceField(choices=("homework",), default="homework")
    due_at = serializers.DateTimeField()
    config = serializers.DictField()
    recipients = serializers.ListField(child=serializers.UUIDField(), required=False, allow_empty=False, max_length=2000)


def info(assignment):
    chapters = list(dict.fromkeys(
        row.get("source", {}).get("chapter_title") for row in assignment.questions
        if row.get("source", {}).get("chapter_title")
    ))
    return {"id": str(assignment.pk), "title": assignment.title, "module": assignment.module.titre,
            "chapters": assignment.config.get("chapter_titles", chapters),
            "closed": timezone.now() >= assignment.due_at, "due_at": assignment.due_at.isoformat(),
            "published": assignment.published, "count": len(assignment.questions), "kind": assignment.kind,
            "format": assignment.config["response_format"], "difficulty": assignment.config["difficulty"],
            "orientations": assignment.config.get("orientations", []),
            "bank_based": assignment.config.get("source") == "chapter_bank"}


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
        source_mode = raw_config.pop("source", "bank")
        manual_questions = raw_config.pop("manual_questions", None)
        settings = QuizConfiguration(data=raw_config)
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
        if source_mode == "selected":
            if not isinstance(manual_questions, list) or len(manual_questions) != config["count"]:
                return Response({"code": "INVALID_SELECTED_QUESTIONS", "message": "Sélectionnez exactement le nombre de questions choisi."}, status=400)
            preview = []
            for idx, q in enumerate(manual_questions):
                if not isinstance(q, dict):
                    return Response({"code": "INVALID_SELECTED_QUESTIONS", "message": f"Question {idx + 1} invalide."}, status=400)
                stem = str(q.get("stem", "")).strip()
                choices = [str(c).strip() for c in (q.get("choices") or [])]
                correct = list(q.get("correct") or [])
                explanations = [str(e).strip() or "-" for e in (q.get("explanations") or ["-", "-", "-", "-"])]
                if not stem or len(choices) != 4 or any(not c for c in choices) or len(correct) != 1 or correct[0] not in ("A", "B", "C", "D"):
                    return Response({"code": "INVALID_SELECTED_QUESTIONS", "message": f"Question sélectionnée {idx + 1} incomplète."}, status=400)
                if len(explanations) != 4:
                    explanations = (explanations + ["-"] * 4)[:4]
                preview.append({
                    "id": str(q.get("id") or f"bank-{idx + 1}"),
                    "stem": stem,
                    "choices": choices,
                    "correct": correct,
                    "explanations": explanations,
                    "difficulty": str(q.get("difficulty") or config["difficulty"]),
                    "orientation": str(q.get("orientation") or (config["orientations"][0] if config["orientations"] else "knowledge")),
                })
            candidates = preview
        elif source_mode == "manual":
            if not isinstance(manual_questions, list) or len(manual_questions) != config["count"]:
                return Response({"code": "INVALID_MANUAL_QUESTIONS", "message": "Renseignez exactement le nombre de questions choisi."}, status=400)
            preview = []
            for idx, q in enumerate(manual_questions):
                if not isinstance(q, dict):
                    return Response({"code": "INVALID_MANUAL_QUESTIONS", "message": f"Question {idx + 1} invalide."}, status=400)
                stem = str(q.get("stem", "")).strip()
                choices = [str(c).strip() for c in (q.get("choices") or [])]
                correct = list(q.get("correct") or [])
                explanations = [str(e).strip() or "-" for e in (q.get("explanations") or ["-", "-", "-", "-"])]
                if not stem or len(choices) != 4 or any(not c for c in choices) or len(correct) != 1 or correct[0] not in ("A", "B", "C", "D"):
                    return Response({"code": "INVALID_MANUAL_QUESTIONS", "message": f"Complétez l'énoncé, les 4 propositions et la bonne réponse de la question {idx + 1}."}, status=400)
                if len(explanations) != 4:
                    explanations = (explanations + ["-"] * 4)[:4]
                preview.append({
                    "id": str(q.get("id") or f"manual-{idx + 1}"),
                    "stem": stem,
                    "choices": choices,
                    "correct": correct,
                    "explanations": explanations,
                    "difficulty": config["difficulty"],
                    "orientation": config["orientations"][0] if config["orientations"] else "knowledge",
                })
            candidates = preview
        else:
            candidates = bank_candidates(module, config)
            preview = select_questions(candidates, config, random.SystemRandom())
            if preview is None:
                return stock_error(candidates, config)
        titles = list(module.chapitres.filter(pk__in=config["chapters"]).order_by("date_creation").values_list("titre", flat=True))
        snapshot = {**config, "module": str(module.pk), "chapters": [str(pk) for pk in config["chapters"]],
                    "source": "chapter_bank", "chapter_titles": titles}
        assignment = FastAssignment.objects.create(module=module, title=data["title"], due_at=data["due_at"],
            config=snapshot, questions=preview, question_pool=candidates, kind=data["kind"],
            all_students=recipients is None)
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
            if assignment.config.get("source") != "chapter_bank":
                return Response({"code": "LEGACY_ASSIGNMENT_READ_ONLY", "message": "Créez un nouveau brouillon depuis la banque."}, status=409)
            if not assignment.all_students and not assignment.recipients.filter(pk__in=module_students(assignment.module)).exists():
                return Response({"code": "INVALID_RECIPIENTS", "message": "Aucun destinataire n’a encore accès au module."}, status=409)
            assignment.published = True
            assignment.save(update_fields=["published"])
            return Response(info(assignment))
        return Response({"code": "INVALID_ACTION"}, status=400)


def ordered(assignment, student):
    seed = int(hashlib.sha256(f"{assignment.pk}:{student.pk}".encode()).hexdigest(), 16)
    rng = random.Random(seed)
    if assignment.config.get("source") == "chapter_bank":
        return select_questions(assignment.question_pool, assignment.config, rng)
    rows = list(assignment.questions)
    rng.shuffle(rows)
    return [shuffle_choices(row, rng) for row in rows]


def assigned_questions(assignment, student):
    if assignment.config.get("source") != "chapter_bank":
        return ordered(assignment, student)
    attempt, _ = AssignmentAttempt.objects.get_or_create(
        assignment=assignment, student=student,
        defaults={"questions": lambda: ordered(assignment, student)},
    )
    return attempt.questions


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
        submission = FastAssignmentSubmission.objects.filter(assignment=assignment, student=request.user).first()
        out = {**info(assignment), "submitted": bool(submission)}
        if submission and out["closed"]:
            questions = submission.questions or ordered(assignment, request.user)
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
