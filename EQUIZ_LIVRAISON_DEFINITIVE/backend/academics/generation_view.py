"""The student sends a configuration. Only this trusted backend issues a D attempt."""
import logging
from hashlib import sha256
import time
from django.db import connection, transaction, close_old_connections, connections
from rest_framework.response import Response
from accounts.models import User
from accounts.permissions import IsStudentUser
from .attempt_service import issue_attempt
from .models import QuizAttempt
from .module_views import ModuleBase, visible_modules, missing
from .quiz_views import QuizConfiguration, available_documents, configuration_response
from .rag_provider import GenerationError
from .v42_gateway import configured, build, generate, digest
from .generation_gate import GenerationGate
from .generation_jobs import GenerationJobs
from re import fullmatch
from .v42_contract import canonical


logger = logging.getLogger(__name__)
# Two students, one active request per student, in the local backend process.
_generation_gate = GenerationGate(capacity=2)
_generation_jobs = GenerationJobs(_generation_gate)


def recent_history(student, module_id):
    history = QuizAttempt.objects.filter(student=student, module_id=module_id).order_by("-created_at")
    rows = []
    for attempt_id, questions in history.values_list("id", "questions").iterator(chunk_size=100):
        for q in questions:
            source = q.get("source")
            excerpt = source.get("excerpt") if isinstance(source, dict) else None
            fingerprint = sha256(excerpt.encode()).hexdigest() if isinstance(excerpt, str) else ""
            rows.append({"question": q["stem"], "source_hash": fingerprint, "attempt": str(attempt_id)})
    return rows


def recent_stems(student, module_id):
    return [row["question"] for row in recent_history(student, module_id)]


class GenerateQuizView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["post", "options"]

    def post(self, request):
        serializer = QuizConfiguration(data=request.data)
        serializer.is_valid(raise_exception=True)
        config = serializer.validated_data
        student = request.user
        check = configuration_response(student, config)
        if check.status_code != 200:
            return check
        if not configured():
            return Response({"code": "GENERATOR_UNCONFIGURED"}, status=503)
        module = visible_modules(student).filter(pk=config["module"]).first()
        if module is None:
            return missing()
        docs = available_documents(module).filter(pk__in=config["documents"],
                  chapitre_id__in=config["chapters"], extraction__in=("PRET","PARTIEL")).select_related(
                      "chapitre").only("id", "pages", "empreinte", "chapitre_id", "chapitre__titre").order_by("id")
        previous = recent_history(student, module.pk)
        refusal = _generation_gate.enter(student.pk)
        if refusal:
            return Response({"code": refusal, "retry_after": 15}, status=503, headers={"Retry-After": "15"})
        started = time.monotonic()
        try:
            return self._generate(request, student, module, docs, config, check, previous)
        finally:
            _generation_gate.leave(student.pk)
            logger.warning("Quiz generation elapsed: questions=%d seconds=%.1f", config["count"], time.monotonic()-started)

    def _generate(self, request, student, module, docs, config, check, previous):
        status, body, prepared = prepare_quiz(module, docs, config, previous)
        if status != 200:
            return Response(body, status=status)
        return issue_prepared(student, request.auth.session_id, request.data, config, prepared)


def prepare_quiz(module, docs, config, previous):
    try:
        kb, selected = build(docs.iterator(chunk_size=1), config, module)
        generated = generate(kb, selected, config, previous)
    except GenerationError as exc:
        logger.warning("Quiz generation refused: %s | HTTP upstream=%s | reason=%s", exc.code, exc.upstream_status, exc.upstream_detail)
        detail = exc.upstream_detail
        public_reasons = {"ANSWER_CARDINALITY", "SOURCE_REFERENCE", "DUPLICATE_STEM",
                          "DUPLICATE_CHOICES", "QUESTION_COUNT", "REVIEW_COUNT", "RESPONSE_JSON", "REVIEW_EXPLANATIONS",
                          "QUOTA_DAILY_REQUESTS", "QUOTA_DAILY_TOKENS", "QUOTA_MINUTE_TOKENS",
                          "QUOTA_MINUTE_REQUESTS", "QUOTA_REQUEST_TOO_LARGE", "QUOTA_UNKNOWN"}
        body = {"code": exc.code}
        if detail in public_reasons:
            body["reason"] = detail
        if exc.retry_after is not None:
            body["retry_after"] = exc.retry_after
        return exc.status, body, None
    return 200, None, (digest(kb), generated)


def issue_prepared(student, session_id, raw_config, config, prepared):
    expected_digest, generated = prepared
    # Keep inference outside transactions. Serialize only the short issuance step.
    close_old_connections()
    with transaction.atomic():
        if connection.vendor == "postgresql":
            lock_key = int.from_bytes(student.pk.bytes[:8], "big", signed=True)
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_key])
        active = User.objects.filter(pk=student.pk, role=User.Role.STUDENT,
                                    statut=User.Statut.ACTIF, is_active=True,
                                    auth_user_id=student.auth_user_id).first()
        if active is None:
            return missing()
        recheck = configuration_response(active, config)
        if recheck.status_code != 200:
            return recheck
        current_module = visible_modules(active).filter(pk=config["module"]).first()
        if current_module is None:
            return missing()
        try:
            current, _ = build(selected_docs(current_module, config), config, current_module)
            if digest(current) != expected_digest:
                return Response({"code": "SOURCES_CHANGED"}, status=409)
        except GenerationError:
            return Response({"code": "SOURCES_CHANGED"}, status=409)
        from .reserve_simple import signatures
        signature = signatures(generated)
        if any(signatures(questions) == signature for questions in QuizAttempt.objects.filter(student=active,module=current_module).values_list("questions",flat=True).iterator(chunk_size=100)):
            return Response({"code": "GENERATION_DUPLICATE"}, status=409)
        ticket = issue_attempt(active, session_id, raw_config, generated, option_count=4)
    return Response(ticket, status=201)



def selected_docs(module, config):
    return available_documents(module).filter(pk__in=config["documents"],
        chapitre_id__in=config["chapters"], extraction__in=("PRET","PARTIEL")).select_related(
            "chapitre").only("id", "pages", "empreinte", "chapitre_id", "chapitre__titre").order_by("id")


def prepare_background(student_id, auth_user_id, config):
    started = time.monotonic()
    try:
        close_old_connections()
        serializer = QuizConfiguration(data=config)
        serializer.is_valid(raise_exception=True)
        config = serializer.validated_data
        student = User.objects.filter(pk=student_id, auth_user_id=auth_user_id,
            role=User.Role.STUDENT, statut=User.Statut.ACTIF, is_active=True).first()
        if student is None:
            return 404, {"code": "NOT_FOUND"}, None
        check = configuration_response(student, config)
        if check.status_code != 200:
            return check.status_code, check.data, None
        if not configured():
            return 503, {"code": "GENERATOR_UNCONFIGURED"}, None
        module = visible_modules(student).filter(pk=config["module"]).first()
        if module is None:
            return 404, {"code": "NOT_FOUND"}, None
        return prepare_quiz(module, selected_docs(module, config), config, recent_history(student, module.pk))
    finally:
        connections.close_all()
        logger.warning("Async quiz generation elapsed: seconds=%.1f", time.monotonic()-started)


class GenerationJobView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["get", "post", "options"]

    def key(self, request, launch):
        if not fullmatch(r"[a-f0-9]{32}", launch) or not request.auth.session_id:
            return None
        return (request.user.pk, str(request.auth.session_id), launch)

    def post(self, request, launch):
        key = self.key(request, launch)
        if key is None:
            return missing()
        serializer = QuizConfiguration(data=request.data)
        serializer.is_valid(raise_exception=True)
        config = dict(serializer.validated_data)
        # Keep a JSON-compatible, validated configuration for later issuance.
        config["module"] = str(config["module"])
        for field in ("documents", "chapters"):
            config[field] = [str(v) for v in config[field]]
        student_id, auth_user_id = request.user.pk, request.user.auth_user_id
        status, body = _generation_jobs.start(key, config, lambda: prepare_background(
            student_id, auth_user_id, config))
        return Response(body, status=status)

    def get(self, request, launch):
        key = self.key(request, launch)
        if key is None:
            return missing()
        status, body = _generation_jobs.poll(key)
        return Response(body, status=status)


class GenerationClaimView(GenerationJobView):
    http_method_names = ["post", "options"]

    def post(self, request, launch):
        key = self.key(request, launch)
        if key is None:
            return missing()
        def issue(raw, prepared):
            serializer = QuizConfiguration(data=raw)
            serializer.is_valid(raise_exception=True)
            response = issue_prepared(request.user, request.auth.session_id, raw,
                                      serializer.validated_data, prepared)
            return response.status_code, response.data
        status, body = _generation_jobs.claim(key, issue)
        return Response(body, status=status)


class GenerationCancelView(GenerationJobView):
    http_method_names = ["post", "options"]

    def post(self, request, launch):
        key = self.key(request, launch)
        if key is None:
            return missing()
        status, body = _generation_jobs.cancel(key)
        return Response(body, status=status)
