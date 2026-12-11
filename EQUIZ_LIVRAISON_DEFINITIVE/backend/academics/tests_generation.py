"""Integration at D's real HTTP entry points, with synthetic sources and a controlled provider."""
import io
import json
import os
import random
from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from . import tests_quiz
from .models import QuizAttempt
from .pdf_extract import parse
from .quiz_rules import difficulty_plan
from .rag_provider import GenerationError, ask_model, completion_budget, numeric_header, quota_reason, reset_seconds, estimate_tokens, pace, remember_quota
from .rag_quiz import generate_quiz, make_index


TEXT = "Dans ce cours, la vitesse moyenne est la distance parcourue divisée par la durée."


class CourseProvider:
    """Deterministic transport double for contracts. Its output is never served in production."""
    def __init__(self, mutate=None):
        self.n = 0
        self.mutate = mutate
        self.tasks = []
        self.expected_orientations = {}

    def __call__(self, instructions, task):
        self.tasks.append(task)
        key = ["A"] if task["format"] == "single" else ["A", "C"]
        if "slots" in task:
            passage, text = next(iter(task["passages"].items()))
            rows = []
            for slot in task["slots"]:
                self.n += 1
                self.expected_orientations[f"Exercice de vitesse {self.n} ?"] = slot["orientation"]
                rows.append(dict(stem=f"Exercice de vitesse {self.n} ?", choices=["v", "t", "d", "m"],
                                 explanations=["Justification A", "Justification B", "Justification C", "Justification D"],
                                 correct=key, passage=passage, excerpt=text))
            result = {"questions": rows}
        else:
            result = {"verdicts": [{"supported": True, "language_ok": True, "correct": key, "orientation": self.expected_orientations[item["stem"]],
                                    "explanations": ["raison A", "raison B", "raison C", "raison D"]}
                                   for item in task["items"]]}
        if self.mutate:
            self.mutate(result)
        return result


class GenerationContractTests(SimpleTestCase):
    def run_quiz(self, provider, pages=None, fmt="single", count=5):
        doc = SimpleNamespace(pk="doc", pages=pages if pages is not None else ["", TEXT])
        cfg = {"response_format": fmt, "orientations": ["knowledge", "analysis"]}
        return generate_quiz([doc], cfg, difficulty_plan("progressive", count),
                             provider=provider, rng=random.Random(3))

    def test_plans_keys_sources_and_blind_key(self):
        for count in (5, 10, 15, 20, 30):
            for fmt in ("single", "multiple"):
                provider = CourseProvider()
                quiz = self.run_quiz(provider, fmt=fmt, count=count)
                self.assertEqual([q["difficulty"] for q in quiz], difficulty_plan("progressive", count))
                self.assertEqual({q["orientation"] for q in quiz}, {"knowledge", "analysis"})
                self.assertTrue(all(q["source"]["page"] == 2 and q["source"]["excerpt"] == TEXT for q in quiz))
                self.assertTrue(all("correct" not in item and "explanations" not in item and "orientation" not in item
                                    for task in provider.tasks for item in task.get("items", [])))

    def test_requested_language_and_concise_correction(self):
        for language in ("fr", "en", "ar"):
            provider = CourseProvider()
            config = {"response_format": "multiple", "orientations": ["knowledge"], "language": language}
            quiz = generate_quiz([SimpleNamespace(pk="doc", pages=[TEXT])], config,
                                 difficulty_plan("easy", 5), provider=provider)
            self.assertTrue(all(t["target_language"] == language for t in provider.tasks))
            self.assertTrue(all(q["explanations"] == ["raison A", "-", "raison C", "-"] for q in quiz))
        def reject(payload):
            for verdict in payload.get("verdicts", []):
                verdict["language_ok"] = False
        with self.assertRaises(GenerationError) as exc:
            self.run_quiz(CourseProvider(reject))
        self.assertEqual(exc.exception.code, "LANGUAGE_MISMATCH")

    def test_scientific_notation_survives_validation(self):
        from .rag_quiz import Passage, read_draft, reviewed_question
        formulas = [r"\(\int_0^1 x^2\,dx\)", r"\(\sigma=E\varepsilon\)",
                    r"\(\vec F=m\vec a\)", r"\(\mathrm{H_2O}\)",
                    r"\(J=-D\nabla C\)", r"\(PV=nRT\)", r"\(U=RI\)",
                    r"\(\mathbb P(X\le x)\)", r"\(O(n\log n)\)"]
        source = Passage("doc", 2, "Texte source original, non reformatté", 1, 0.0)
        slot = {"difficulty": "easy", "orientation": "knowledge"}
        for formula in formulas:
            choices = [formula, "Option B", "Option C", "Option D"]
            explanations = ["Justification " + formula, "B", "C", "D"]
            stem = "Identifier " + formula
            draft = read_draft({"stem": stem, "choices": choices, "correct": ["A"],
                                "passage": "p"}, slot, {"p": source}, "single", set())
            checked = reviewed_question(draft, {"supported": True, "orientation": "knowledge",
                                                  "correct": ["A"], "explanations": explanations}, "single")
            self.assertEqual(checked["stem"], stem)
            self.assertEqual(checked["choices"], choices)
            self.assertEqual(checked["explanations"], explanations)
            self.assertEqual(checked["source"]["excerpt"], source.text)

    def test_internal_references_and_choice_prefixes(self):
        from .rag_quiz import Passage, read_draft
        source = Passage("doc", 2, TEXT, 1, 0.0)
        slot = {"difficulty": "easy", "orientation": "knowledge"}
        row = {"stem": "Quelle relation définit la vitesse moyenne ?", "choices": ["A. v", "B. t", "C. d", "D. m"], "correct": ["A"], "passage": "P3"}
        result = read_draft(row, slot, {"P3": source}, "single", set())
        self.assertEqual(result["choices"], ["v", "t", "d", "m"])
        self.assertEqual(result["correct"], ["A"])
        row["stem"] = "Dans le passage P3, quel symbole est utilisé ?"
        with self.assertRaises(GenerationError) as error:
            read_draft(row, slot, {"P3": source}, "single", set())
        self.assertEqual(error.exception.upstream_detail, "INTERNAL_REFERENCE")
        row["stem"] = r"Que représente \(P_3\) ?"
        row["choices"] = ["A", "B", "C", "D"]
        self.assertEqual(read_draft(row, slot, {"P3": source}, "single", set())["choices"], row["choices"])

    def test_all_eight_orientations_and_mixed_quiz(self):
        from .catalog import QUESTION_TYPES
        for requested in [[o] for o in QUESTION_TYPES] + [list(QUESTION_TYPES)]:
            config = {"response_format": "multiple", "orientations": requested}
            result = generate_quiz([SimpleNamespace(pk="doc", pages=[TEXT])], config,
                                   difficulty_plan("progressive", 10), provider=CourseProvider())
            self.assertEqual({q["orientation"] for q in result}, set(requested))

    def test_retry_on_insufficient_passages_uses_unseen_source(self):
        engine = CourseProvider()
        first = None
        def run(instructions, task):
            nonlocal first
            if "slots" in task and first is None:
                first = set(task["passages"].values())
                return {"insufficient": True, "questions": []}
            if "retry_reason" in task:
                self.assertTrue(first.isdisjoint(task["passages"].values()))
            return engine(instructions, task)
        self.assertEqual(len(self.run_quiz(run, pages=[TEXT + str(i) for i in range(9)])), 5)

    def test_compact_budgets_and_retrieval(self):
        self.assertEqual(completion_budget({"slots":[{}]*3, "passages":{}}), 2304)
        self.assertEqual(completion_budget({"slots":[{}]*2, "passages":{}}), 1792)
        self.assertEqual(completion_budget({"items":[{}]*3}), 1472)
        self.assertEqual(completion_budget({"items":[{}]*2}), 1152)
        provider = CourseProvider()
        self.run_quiz(provider, pages=[TEXT + str(i) for i in range(12)])
        self.assertTrue(all(len(task["passages"]) <= 3 for task in provider.tasks if "slots" in task))

    def test_numeric_quota_headers(self):
        for invalid in ("nan", "inf", "-1", "arbitrary text", "", "1e100"):
            self.assertIsNone(numeric_header({"Retry-After":invalid}, "Retry-After"))
        self.assertEqual(numeric_header({"Retry-After":"2.5"}, "Retry-After"), 2.5)

    def test_quota_categories_and_duration(self):
        def body(message):
            return json.dumps({"error":{"message":message}}).encode()
        self.assertEqual(quota_reason({}, body("Rate limit reached for tokens per day (TPD)")), "QUOTA_DAILY_TOKENS")
        self.assertEqual(quota_reason({}, body("Rate limit reached for tokens per minute (TPM): Limit 8000, Used 7900, Requested 1000")), "QUOTA_MINUTE_TOKENS")
        self.assertEqual(quota_reason({}, body("Rate limit reached (TPM): Limit 8000, Used 0, Requested 9000")), "QUOTA_REQUEST_TOO_LARGE")
        self.assertEqual(quota_reason({}, b"<html>private</html>"), "QUOTA_UNKNOWN")
        self.assertEqual(reset_seconds("1m2.5s"), 62.5)
        self.assertIsNone(reset_seconds("bad"))

    @patch("academics.rag_provider.time.sleep")
    @patch("academics.rag_provider.time.monotonic", return_value=100)
    def test_proactive_wait_uses_success_headers(self, clock, sleep):
        from . import rag_provider
        with patch.dict(rag_provider._quota, {"remaining":None,"limit":None,"reset_at":0}, clear=True):
            remember_quota({"x-ratelimit-remaining-tokens":"100", "x-ratelimit-limit-tokens":"8000", "x-ratelimit-reset-tokens":"8s"})
            pace({"messages":[{"content":"test"}],"max_completion_tokens":500})
            sleep.assert_called_once_with(8.25)
            self.assertIsNone(rag_provider._quota["remaining"])

    @patch.dict(os.environ, {"EQUIZ_GROQ_API_KEY":"motor-test"})
    @patch("academics.rag_provider.cloud_request")
    def test_review_deduplicates_passages(self, transport):
        transport.return_value = {"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}
        ask_model("system", {"items":[{"stem":"a","excerpt":TEXT},{"stem":"b","excerpt":TEXT}]})
        payload = transport.call_args.args[0]
        task = json.loads(payload["messages"][1]["content"])
        self.assertEqual(task["excerpts"], {"P1":TEXT})
        self.assertEqual([q["passage"] for q in task["items"]], ["P1","P1"])
        self.assertNotIn("excerpt", task["items"][0])
        self.assertGreater(estimate_tokens(payload),payload["max_completion_tokens"])

    def test_oversized_group_splits_without_skipping_validation(self):
        engine = CourseProvider()
        def provider(instructions, task):
            if len(task.get("slots",task.get("items",[])))>1:
                raise GenerationError("GENERATOR_RATE_LIMITED",429,429,"QUOTA_REQUEST_TOO_LARGE")
            return engine(instructions,task)
        result = self.run_quiz(provider)
        self.assertEqual(len(result),5)
        self.assertEqual(sum("slots" in task for task in engine.tasks),5)
        self.assertEqual(sum("items" in task for task in engine.tasks),5)

    def test_orientation_count_cannot_silently_drop_a_requested_skill(self):
        from .catalog import QUESTION_TYPES
        with self.assertRaises(GenerationError) as exc:
            generate_quiz([], {"response_format": "single", "orientations": QUESTION_TYPES},
                          difficulty_plan("easy", 5), provider=CourseProvider())
        self.assertEqual(exc.exception.code, "TOO_MANY_ORIENTATIONS")

    def test_actual_citations_balance_documents(self):
        docs = [SimpleNamespace(pk="a", pages=[TEXT]), SimpleNamespace(pk="b", pages=[TEXT])]
        cfg = {"response_format": "single", "orientations": ["knowledge"]}
        quiz = generate_quiz(docs, cfg, difficulty_plan("easy", 10),
                             provider=CourseProvider(), rng=random.Random(3))
        self.assertEqual({q["source"]["document"] for q in quiz}, {"a", "b"})
        from collections import Counter
        counts = Counter(q["source"]["document"] for q in quiz)
        self.assertLessEqual(abs(counts["a"] - counts["b"]), 3)

    def test_actual_pdf_extraction_preserves_blank_page(self):
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=200)
        page = writer.add_blank_page(width=300, height=200)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 100 Td (Speed equals distance divided by time.) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        buf = io.BytesIO()
        writer.write(buf)
        pages = parse(buf.getvalue())
        q = self.run_quiz(CourseProvider(), pages=pages)[0]
        self.assertEqual(q["source"], {"document":"doc","page":2,"excerpt":"Speed equals distance divided by time."})

    def test_scan_without_text_and_insufficiency(self):
        for provider, pages in [(CourseProvider(), ["", " "]), (lambda *_: {"insufficient": True}, [TEXT])]:
            with self.assertRaises(GenerationError) as e:
                self.run_quiz(provider, pages)
            self.assertEqual(e.exception.code, "SOURCES_INSUFFICIENT")

    def test_malformed_or_unjustified_answers_fail(self):
        mutations = [
            ("questions", "choices", ["a"]*4), ("questions","correct",["A","B"]),
            ("verdicts","explanations",["only one"]), ("verdicts","orientation","grammar"),
            ("questions","passage","P55"), ("verdicts","supported",False), ("verdicts","language_ok",False), ("verdicts","correct",["B"]),
        ]
        for section, key, value in mutations:
            def mutate(payload):
                if section in payload:
                    payload[section][0][key] = value
            with self.subTest(key=key), self.assertRaises(GenerationError):
                self.run_quiz(CourseProvider(mutate))
        with self.assertRaises(GenerationError):
            self.run_quiz(lambda *_: {"questions": []})

    def test_transient_bad_batch_recovers_without_regenerating_accepted_groups(self):
        provider = CourseProvider()
        failed = False
        def transient(instructions, task):
            nonlocal failed
            result = provider(instructions, task)
            if "slots" in task and len(task["slots"]) == 2 and not failed:
                failed = True
                result["questions"][0]["passage"] = "P99"
            return result
        quiz = self.run_quiz(transient)
        self.assertEqual(len(quiz), 5)
        self.assertEqual(quiz[0]["stem"], "Exercice de vitesse 1 ?")
        writes = [task for task in provider.tasks if "slots" in task]
        self.assertEqual(len(writes), 3)
        self.assertEqual(writes[-1]["retry_reason"], "SOURCE_REFERENCE")
        self.assertEqual(len(writes[-1]["slots"]), 1)
        self.assertEqual(quiz[-1]["stem"], "Exercice de vitesse 5 ?")

    def test_server_copies_original_pdf_text_even_if_model_proposes_an_excerpt(self):
        text = TEXT.replace("distance parcourue", "distance\n parcourue")
        def mutate(payload):
            for q in payload.get("questions", []):
                q["excerpt"] = "invented by model"
        quiz = self.run_quiz(CourseProvider(mutate), pages=[text])
        self.assertTrue(all(q["source"]["excerpt"] == text for q in quiz))

    def test_retry_is_bounded_and_does_not_retry_quota(self):
        provider = CourseProvider(lambda p: p["questions"][0].update(passage="P99") if "questions" in p else None)
        with self.assertRaises(GenerationError):
            self.run_quiz(provider)
        self.assertEqual(sum("slots" in t for t in provider.tasks), 2)
        with patch("academics.rag_quiz.generate_group", side_effect=GenerationError("GENERATOR_RATE_LIMITED", 429)) as group:
            with self.assertRaises(GenerationError):
                self.run_quiz(CourseProvider())
            group.assert_called_once()

    @patch.dict(os.environ, {"EQUIZ_GROQ_API_KEY":"motor-test"})
    @patch("academics.rag_provider.cloud_request")
    def test_strict_schema_for_generation_and_review(self, transport):
        transport.return_value = {"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}
        for task, name in (({"slots":[{}],"passages":{"P1":TEXT}}, "course_questions"),
                           ({"items":[{}]}, "course_review")):
            ask_model("test", task)
            fmt = transport.call_args.args[0]["response_format"]
            self.assertEqual(fmt["type"], "json_schema")
            schema = fmt["json_schema"]
            self.assertTrue(schema["strict"])
            self.assertEqual(schema["name"], name)
            self.assertFalse(schema["schema"]["additionalProperties"])
            self.assertEqual(set(schema["schema"]["required"]), set(schema["schema"]["properties"]))

    @patch.dict(os.environ, {"EQUIZ_GROQ_API_KEY":"motor-test"})
    @patch("academics.rag_provider.build_opener")
    def test_transport_protocol(self, factory):
        transport = factory.return_value.open
        read = transport.return_value.__enter__.return_value.read
        read.return_value = json.dumps({"choices":[{"finish_reason":"stop","message":{"content":'{"questions":[]}'}}]}).encode()
        self.assertEqual(ask_model("system", {"slots":[]}), {"questions":[]})
        req = transport.call_args.args[0]
        self.assertEqual(req.full_url,"https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(json.loads(req.data)["stream"],False)
        self.assertEqual(req.get_header("Authorization"), "Bearer motor-test")
        self.assertEqual(req.get_header("User-agent"), "EQUIZ/1.0")
        self.assertEqual(req.get_header("Accept"), "application/json")
        self.assertEqual(json.loads(req.data)["response_format"], {"type":"json_object"})
        self.assertEqual(json.loads(req.data)["model"], "openai/gpt-oss-120b")
        for raw in (b"[]", b"{}", b"bad", b"x"*262145):
            read.return_value = raw
            with self.assertRaises(GenerationError):
                ask_model("system", {})
        transport.side_effect = TimeoutError()
        with self.assertRaises(GenerationError) as exc:
            ask_model("system", {})
        self.assertEqual(exc.exception.status, 503)


    @patch.dict(os.environ, {"EQUIZ_GROQ_API_KEY":"motor-test"})
    @patch("academics.rag_provider.build_opener")
    def test_cloud_refusal_diagnostic(self, factory):
        from urllib.error import HTTPError
        from email.message import Message
        from io import BytesIO
        transport = factory.return_value.open
        for content_type, expected in (("text/html", "HTML_REFUSAL"),
                                       ("application/json", "API_JSON_REFUSAL")):
            with self.subTest(content_type=content_type):
                headers = Message()
                headers["Content-Type"] = content_type
                transport.reset_mock()
                transport.side_effect = HTTPError("https://api.groq.com", 403,
                    "forbidden", headers, BytesIO(b"synthetic-private-body"))
                with self.assertRaises(GenerationError) as exc:
                    ask_model("system", {})
                self.assertEqual(exc.exception.upstream_status, 403)
                self.assertEqual(exc.exception.upstream_detail, expected)
                self.assertNotIn("synthetic-private-body", str(exc.exception))
                self.assertEqual(transport.call_count, 1)

    @patch.dict(os.environ, {"EQUIZ_GROQ_API_KEY":"motor-test"})
    @patch("academics.rag_provider.time.sleep")
    @patch("academics.rag_provider.build_opener")
    def test_cloud_rate_limit(self, factory, sleep):
        from urllib.error import HTTPError
        from email.message import Message
        headers = Message()
        headers["Retry-After"] = "2"
        transport = factory.return_value.open
        transport.side_effect = [HTTPError("https://api.groq.com", 429, "quota", headers, None),
                                 transport.return_value]
        transport.return_value.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"finish_reason":"stop", "message":{"content":"{}"}}]}).encode()
        self.assertEqual(ask_model("system", {}), {})
        sleep.assert_called_once_with(2.0)
        headers.replace_header("Retry-After", "3600")
        transport.side_effect = HTTPError("https://api.groq.com", 429, "quota", headers, None)
        with self.assertRaises(GenerationError) as exc:
            ask_model("system", {})
        self.assertEqual((exc.exception.code, exc.exception.status), ("GENERATOR_RATE_LIMITED", 429))



    @patch.dict(os.environ, {"EQUIZ_GROQ_API_KEY":"motor-test"})
    @patch("academics.rag_provider.time.sleep")
    @patch("academics.rag_provider.build_opener")
    def test_exhausted_daily_request_quota_not_retried(self, factory, sleep):
        from urllib.error import HTTPError
        from email.message import Message
        headers = Message()
        headers["Retry-After"] = "2"
        headers["x-ratelimit-remaining-requests"] = "0"
        factory.return_value.open.side_effect = HTTPError("https://api.groq.com", 429, "quota", headers, None)
        with self.assertRaises(GenerationError) as exc:
            ask_model("system", {})
        self.assertEqual(exc.exception.status, 429)
        self.assertEqual(exc.exception.upstream_detail, "QUOTA_DAILY_REQUESTS")
        factory.return_value.open.assert_called_once()
        sleep.assert_not_called()


class GenerateRouteTests(TestCase):
    """Real HTTP route and attempt lifecycle, with LOGIC output as a test double."""
    teacher_url = tests_quiz.QuizConfigTests.teacher_url
    user = tests_quiz.QuizConfigTests.user
    auth = tests_quiz.QuizConfigTests.auth
    create = tests_quiz.QuizConfigTests.create

    def setUp(self):
        tests_quiz.QuizConfigTests.setUp(self)
        self.doc.pages=["", TEXT]; self.doc.extraction="PRET"; self.doc.save()
        self.url="/api/student/quiz/generate/"

    def generate(self, **changes):
        return self.client.post(self.url,{**self.data,**changes},format="json")

    def output(self,kb,selected,config,previous):
        from .v42_contract import convert
        d=kb['documents'][0];i=d['items'][0]
        rows=[]
        for n in range(10):
            rows.append({'question':f'Question de test {n}?','contexte':'','bonne_reponse':'Une réponse','explication':'Justification synthétique','orientation':selected[n%len(selected)],'langue':config['language'],'propositions':['Une réponse','Choix B','Choix C'],'index_bonne_reponse':0,'source_key':d['doc_id']+'::'+i['item_id'],'references':[{'document_id':d['doc_id'],'page':i['page'],'chapitre_id':i['chapitre_id'],'item_id':i['item_id'],'extrait':i['texte_source']}],'verification':'v42_independent_resolution_and_audit'})
        return convert({'questions':rows,'complete':True,'simulation':False,'status':'success','option_count':3},kb,selected,config['language'],previous)

    def test_fixed_contract(self):
        from .quiz_views import QuizConfiguration
        for count in (5,7,15,20,30):
            self.assertFalse(QuizConfiguration(data={**self.data,'count':count}).is_valid())
        self.assertTrue(QuizConfiguration(data=self.data).is_valid())
        for changes in ({'response_format':'multiple'},{'difficulty':'hard'},{'language':'de'},{'questions':[]}):
            self.assertFalse(QuizConfiguration(data={**self.data,**changes}).is_valid())
        self.assertFalse(QuizConfiguration(data={k:v for k,v in self.data.items() if k!='count'}).is_valid())

    def test_through_submit_history_no_groq(self):
        with patch('academics.generation_view.generate',side_effect=self.output) as gpu, patch('academics.rag_provider.cloud_request') as groq:
            res=self.generate()
        self.assertEqual(res.status_code,201,res.data);gpu.assert_called_once();groq.assert_not_called()
        self.assertEqual(len(res.data['questions']),10)
        self.assertEqual(set(res.data['questions'][0]),{'stem','choices','difficulty','orientation'})
        self.assertTrue(all(len(q['choices'])==3 for q in res.data['questions']))
        uri=f"/api/student/quiz/attempts/{res.data['id']}/submit/"
        payload={'lease':res.data['lease'],'answers':[['A']]*10}
        invalid={**payload,'answers':[['D']]+[['A']]*9}
        self.assertEqual(self.client.post(uri,invalid,format='json').status_code,400)
        end=self.client.post(uri,payload,format='json')
        self.assertEqual(end.status_code,200,end.data);self.assertEqual(end.data['score'],20)
        self.assertEqual(end.data['questions'][0]['source']['excerpt'],TEXT)
        self.assertEqual(end.data['questions'][0]['source']['page'],2)
        self.assertEqual(self.client.post(uri,payload,format='json').status_code,409)
        self.assertEqual(self.client.get('/api/student/quiz/history/').data['results'][0]['state'],'SUBMITTED')
        self.assertEqual(QuizAttempt.objects.count(),1)

    def test_route_forwards_language(self):
        for language in ('fr','en','ar'):
            with patch('academics.generation_view.generate',side_effect=GenerationError('GENERATOR_UNAVAILABLE',503)) as gpu:
                self.assertEqual(self.generate(language=language).status_code,503)
                self.assertEqual(gpu.call_args.args[2]['language'],language)
        self.assertEqual(QuizAttempt.objects.count(),0)

    def test_denials_before_inference(self):
        with patch('academics.generation_view.generate') as gpu:
            for actor,code in ((self.admin,403),(self.teacher,403),(self.other_student,404)):
                self.auth(actor);self.assertEqual(self.generate().status_code,code)
            self.auth(self.student)
            for changes in ({'questions':[]},{'orientations':['grammar']},{'count':7},{'response_format':'multiple'}):
                self.assertEqual(self.generate(**changes).status_code,400)
            self.doc.extraction='PARTIEL';self.doc.save()
            self.assertEqual(self.generate().status_code,409);gpu.assert_not_called()

    def test_mixed_ready_and_pending_never_calls_gpu(self):
        from .models import Document
        pending=Document.objects.create(chapitre=self.chapter,nom='pending.pdf',taille=20,empreinte='b'*64,pages=[],extraction='PARTIEL')
        with patch('academics.generation_view.generate') as gpu:
            res=self.generate(documents=[str(self.doc.pk),str(pending.pk)])
            self.assertEqual(res.status_code,409)
            self.assertEqual(res.data['code'],'DOCUMENT_ANALYSIS_NOT_READY')
            gpu.assert_not_called()
        self.assertEqual(QuizAttempt.objects.count(),0)

    def test_archive_during_generation_prevents_issuance(self):
        def changed(*args):
            result=self.output(*args)
            self.doc.date_archivage=timezone.now();self.doc.save(update_fields=['date_archivage'])
            return result
        with patch('academics.generation_view.generate',side_effect=changed):
            self.assertNotEqual(self.generate().status_code,201)
        self.assertEqual(QuizAttempt.objects.count(),0)
