import copy
from types import SimpleNamespace
from uuid import uuid4
from unittest import TestCase, skipUnless
from django.db import connection
from datetime import timedelta
import json
from django.test import TestCase as DatabaseTestCase
from django.utils import timezone
from accounts.models import User
from .models import AnneeUniversitaire,Cursus,Promotion,Module,Chapitre,Document,FastQuestion,FastScope
from .v42_contract import snapshot
from .fast_selection import POLICY,select
from .fast_bank import save_questions,generate
from .rag_provider import GenerationError

def fixture(doc=None,module='m'):
    text='Une fonction mesurable positive possède une intégrale définie dans les réels positifs étendus.'
    doc=doc or SimpleNamespace(pk='d',pages=[text],chapitre_id='c',empreinte='fp')
    did=str(doc.pk)
    payload={did:{'version':'test','items':[dict(id='i',page=1,start=0,end=len(text),title='Intégrale positive',kind='definition',evidence=text)]}}
    kb,_=snapshot([doc],payload,module,None,None,'test')
    rows=[]
    for n in range(40):
        q=dict(question=f'Question scientifique synthétique {n} ?',contexte='',explication='Justification synthétique.',bonne_reponse='Vraie',langue='fr',source_key=did+'::i',references=[dict(document_id=did,item_id='i',page=1,chapitre_id=str(doc.chapitre_id),extrait=text)],verification='direct_single_model_local_checks',propositions=['Fausse A','Vraie','Fausse B'],index_bonne_reponse=1,
               fast_review=dict(approved=True,author_route='provider/model-a',judge_route='provider/model-b'))
        rows.append(dict(question=q,policy=POLICY,reviewed=True,document=did,fingerprint=doc.empreinte,item='i'))
    return kb,rows,text

class SelectionTests(TestCase):
    def test_five_consecutive_novel_quizzes_with_reserve_replenishment(self):
        kb,records,_=fixture();history=[]
        for n in range(5):
            # Fifth quiz uses newly added records, never a reset of student history.
            if n==4:
                for i in range(10):
                    r=copy.deepcopy(records[i]);r['question']['question']=f'Nouvelle question {i} ?';records.append(r)
            chosen=select(records,kb,history,n)
            self.assertEqual(len(chosen),10)
            for q in chosen:
                self.assertEqual(q['choices']['ABC'.index(q['correct'][0])],'Vraie')
                self.assertEqual(len(q['choices']),3)
            history.extend(q['stem'] for q in chosen)
        self.assertEqual(len(set(history)),50)

    def test_source_revision_invalidates_reserve(self):
        kb,records,_=fixture();kb['documents'][0]['fingerprint']='new'
        self.assertEqual(select(records,kb),[])

    def test_no_partial_quiz(self):
        kb,records,_=fixture();self.assertEqual(select(records[:9],kb),[])

    def test_unreviewed_and_wrong_language_rejected(self):
        kb,records,_=fixture()
        for r in records:r['reviewed']=False
        self.assertEqual(select(records,kb),[])
        for r in records:r['reviewed']=True;r['question']['langue']='en'
        self.assertEqual(select(records,kb),[])

    def test_no_mutation_of_answer_key(self):
        kb,records,_=fixture();before=copy.deepcopy(records)
        select(records,kb,seed=7);self.assertEqual(records,before)

    def test_tampered_citation_rejected(self):
        kb,records,_=fixture()
        for r in records:r['question']['references'][0]['extrait']='invented'
        self.assertEqual(select(records,kb),[])

class PersistenceTests(DatabaseTestCase):
    def setUp(self):
        teacher=User.objects.create_user(email='fast-test@example.com',nom='Test',prenom='Test',role='TEACHER',statut='ACTIF',auth_user_id=uuid4())
        year=AnneeUniversitaire.objects.create(debut=2026)
        cursus=Cursus.objects.create(nom='Test')
        promotion=Promotion.objects.create(annee=year,cursus=cursus,niveau='CI1',annee_diplomation=2029)
        module=Module.objects.create(titre='Mathématiques',code='FAST_TEST',icone='',types_autorises=[],enseignant=teacher,promotion=promotion)
        chapter=Chapitre.objects.create(module=module,titre='Intégration')
        _,_,text=fixture()
        self.doc=Document.objects.create(chapitre=chapter,nom='test.pdf',taille=100,empreinte='f'*64,pages=[text],extraction='PRET')
        self.kb,self.records,_=fixture(self.doc,str(module.pk))

    def test_bank_hit_requires_no_provider(self):
        self.assertEqual(save_questions(self.kb,[r['question'] for r in self.records]),40)
        chosen=generate(self.kb,[],{'language':'fr'},[])
        self.assertEqual(len(chosen),10)
        self.assertFalse(FastScope.objects.exists())  # enough unseen after this selection
        self.assertFalse(any('bank' in k or 'reserve' in k for q in chosen for k in q))

    def test_individual_exhaustion_coalesces_without_consuming_global_reserve(self):
        save_questions(self.kb,[r['question'] for r in self.records])
        history=[]
        for _ in range(4):
            rows=generate(self.kb,[],{'language':'fr'},history,wait_seconds=0)
            history.extend(row['stem'] for row in rows)
        self.assertEqual(len(set(history)),40)
        self.assertEqual(FastScope.objects.get().demand,60)
        for _ in range(2):
            with self.assertRaises(GenerationError):
                generate(self.kb,[],{'language':'fr'},history,wait_seconds=0)
        self.assertEqual(FastScope.objects.get().demand,60)
        second=generate(self.kb,[],{'language':'fr'},[],wait_seconds=0)
        self.assertEqual(len(second),10)
        self.assertEqual(FastQuestion.objects.count(),40)

    def test_teacher_summary_only_for_owner(self):
        from .fast_teacher_status import teacher_reserve_status
        from django.core.exceptions import PermissionDenied
        save_questions(self.kb,[r['question'] for r in self.records])
        owner=self.doc.chapitre.module.enseignant
        other=User.objects.create_user(email='other-fast@example.com',nom='Autre',prenom='Test',role='TEACHER',statut='ACTIF',auth_user_id=uuid4())
        summary=teacher_reserve_status(owner,[self.doc.pk])[str(self.doc.pk)]
        self.assertEqual(summary['validated_count'],40)
        self.assertTrue(summary['ready'])
        self.assertEqual(set(summary),{'validated_count','state','ready','replenishment_pending','retry_at'})
        self.assertEqual(teacher_reserve_status(other,[self.doc.pk]),{})
        with self.assertRaises(PermissionDenied):
            teacher_reserve_status(SimpleNamespace(is_authenticated=True,role='STUDENT',statut='ACTIF'),[self.doc.pk])

    def test_save_idempotent_and_revision_safe(self):
        q=self.records[0]['question']
        self.assertEqual(save_questions(self.kb,[q,q]),1)
        self.doc.empreinte='e'*64;self.doc.save(update_fields=['empreinte'])
        self.assertEqual(save_questions(self.kb,[self.records[1]['question']]),0)

    def test_archive_during_generation_discards_result(self):
        self.doc.date_archivage=timezone.now();self.doc.save(update_fields=['date_archivage'])
        self.assertEqual(save_questions(self.kb,[r['question'] for r in self.records]),0)

    def test_missing_or_same_reviewer_never_saved(self):
        q=copy.deepcopy(self.records[0]['question']);q['fast_review']['judge_route']=q['fast_review']['author_route']
        self.assertEqual(save_questions(self.kb,[q]),0)

    def test_insufficient_reserve_is_not_issued(self):
        with self.assertRaises(GenerationError):generate(self.kb,[],{'language':'fr'},[],wait_seconds=0)
        self.assertEqual(FastQuestion.objects.count(),0)

    def test_non_french_refused_before_demand(self):
        with self.assertRaises(GenerationError):generate(self.kb,[],{'language':'ar'},[])
        self.assertFalse(FastScope.objects.exists())

    @skipUnless(connection.vendor=='postgresql','PostgreSQL integration')
    def test_refill_is_durable_and_failure_preserves_existing_questions(self):
        from .course_knowledge import VERSION
        from .fast_bank import turn
        text=self.doc.pages[0]
        payload=dict(version=VERSION,items=[dict(id='i',page=1,start=0,end=len(text),title='Intégrale positive',kind='definition',evidence=text)])
        with connection.cursor() as c:
            c.execute("INSERT INTO equiz_rag.course_knowledge(document_id,fingerprint,analyzer_version,state,payload) VALUES(%s,%s,%s,'READY',%s::jsonb)",[self.doc.pk,self.doc.empreinte,VERSION,json.dumps(payload)])
        calls=[]
        def produce(body):
            calls.append(body)
            return {'questions':[r['question'] for r in self.records[:2]],'retry_after':0}
        self.assertEqual(turn(produce)[1],'READY')
        self.assertEqual(FastQuestion.objects.count(),2)
        self.assertIsNone(FastScope.objects.get().lease_until)
        self.assertIsNone(turn(produce))
        self.assertEqual(len(calls),1)
        FastScope.objects.update(next_run=timezone.now()-timedelta(seconds=1))
        def limited(body):return {'questions':[],'retry_after':700}
        self.assertEqual(turn(limited)[1],'WAIT')
        scope=FastScope.objects.get()
        self.assertGreater(scope.next_run,timezone.now()+timedelta(seconds=690))
        self.assertEqual(FastQuestion.objects.count(),2)
        # A newly eligible document/queue entry cannot bypass the provider cooldown.
        FastScope.objects.update(next_run=timezone.now()-timedelta(seconds=1))
        self.assertIsNone(turn(produce))
        self.assertEqual(len(calls),1)

    @skipUnless(connection.vendor=='postgresql','PostgreSQL integration')
    def test_private_tables_have_row_level_security_and_no_public_grant(self):
        with connection.cursor() as c:
            c.execute("SELECT relrowsecurity FROM pg_class WHERE oid IN ('academics_fastquestion'::regclass,'academics_fastscope'::regclass)")
            self.assertEqual(c.fetchall(),[(True,),(True,)])
            c.execute("SELECT count(*) FROM pg_class c CROSS JOIN LATERAL aclexplode(COALESCE(c.relacl,acldefault('r',c.relowner))) a WHERE c.oid IN ('academics_fastquestion'::regclass,'academics_fastscope'::regclass) AND a.grantee=0")
            self.assertEqual(c.fetchone()[0],0)


class CompleteHistoryTests(TestCase):
    def test_all_attempts_are_read_not_just_five(self):
        from unittest.mock import patch, MagicMock
        from .generation_view import recent_history
        query=MagicMock()
        query.order_by.return_value=query
        query.values_list.return_value=query
        query.iterator.return_value=iter([[{'stem':f'Question {n}', 'source':{}}] for n in range(12)])
        with patch('academics.generation_view.QuizAttempt.objects.filter',return_value=query):
            rows=recent_history('student','module')
        self.assertEqual(len(rows),12)
        self.assertEqual(rows[-1]['question'],'Question 11')
        query.iterator.assert_called_once_with(chunk_size=100)
