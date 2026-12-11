"""R4.2 persistence integration; use only config.settings_fast_pgtest."""
from uuid import uuid4
import json
from datetime import timedelta
from django.db import connection
from django.utils import timezone
from .course_knowledge import VERSION
from django.test import TestCase
from accounts.models import User
from .models import AnneeUniversitaire,Cursus,Promotion,Module,Chapitre,Document,FastQuestion,FastScope
from .fast_bank import save_questions,generate,enqueue,records_for,turn
from .reserve_simple import signatures, module_groups, URGENT_KEY, RETRY_KEY
from .rag_provider import GenerationError

class R42ReserveTests(TestCase):
    def setUp(self):
        teacher=User.objects.create_user(email='r42-teacher@example.com',nom='Test',prenom='Prof',role='TEACHER',statut='ACTIF',auth_user_id=uuid4())
        year=AnneeUniversitaire.objects.create(debut=2026)
        course=Cursus.objects.create(nom='R42 Test')
        promotion=Promotion.objects.create(annee=year,cursus=course,niveau='CI1',annee_diplomation=2029)
        self.module=Module.objects.create(titre='Mathématiques',code='R42',icone='📐',types_autorises=['analysis','calculation'],enseignant=teacher,promotion=promotion)
        chap=Chapitre.objects.create(module=self.module,titre='Intégration')
        self.text='Une mesure positive est monotone.'
        self.doc=Document.objects.create(chapitre=chap,nom='test.pdf',taille=100,empreinte='f'*64,pages=[self.text],extraction='PRET')
        self.kb={'documents':[{'doc_id':str(self.doc.pk),'fingerprint':self.doc.empreinte}]}
        self.config={'orientations':['analysis','calculation'],'difficulty':'medium','response_format':'single','count':10,'language':'fr'}
        self.allowed=['analysis','calculation']
    def raw(self,ori,i):
        return {'stem':f'{ori} question {i}','choices':['oui','non','peut-être','autre'],'correct':['A'],'explanations':['Justification','-','-','-'],'difficulty':'medium','orientation':ori,'source':{'document':str(self.doc.pk),'page':1,'excerpt':self.text}}
    def fill(self):
        for ori in self.allowed:
            self.assertEqual(save_questions(self.kb,[self.raw(ori,i) for i in range(10)],'medium:single:'+ori),10)
    def test_append_and_individual_history(self):
        self.fill();first=generate(self.kb,self.allowed,self.config,[],wait_seconds=0)
        history=[{'question':q['stem'],'attempt':'first'} for q in first]
        second=generate(self.kb,self.allowed,self.config,history,wait_seconds=0)
        other=generate(self.kb,self.allowed,self.config,[],wait_seconds=0)
        self.assertEqual(len(other),10);self.assertNotEqual(signatures(first),signatures(second))
        self.assertFalse(signatures(first)&signatures(second));self.assertEqual(FastQuestion.objects.count(),20)
        self.assertFalse(FastScope.objects.exists())
        self.assertEqual(save_questions(self.kb,[self.raw('analysis',99)],'medium:single:analysis'),1)
        self.assertEqual(FastQuestion.objects.count(),21)
    def test_manual_demand_preserves_rows(self):
        self.fill();enqueue(self.doc.pk,manual=True)
        targets=FastScope.objects.get(pk=self.doc.pk).targets
        self.assertEqual(set(targets),set(module_groups(self.module)))
        self.assertEqual(targets['medium:single:analysis'],40)
        self.assertEqual(FastQuestion.objects.count(),20)
    def test_no_partial_quiz_and_no_provider_in_request(self):
        save_questions(self.kb,[self.raw('analysis',i) for i in range(10)],'medium:single:analysis')
        with self.assertRaises(GenerationError):generate(self.kb,self.allowed,self.config,[],wait_seconds=0)
        self.assertEqual(FastQuestion.objects.count(),10)
        self.assertEqual(len(records_for(self.kb,'medium:single:calculation')),0)
    def test_revision_refuses_old_sources(self):
        self.fill();self.doc.empreinte='a'*64;self.doc.save(update_fields=['empreinte'])
        self.assertEqual(save_questions(self.kb,[self.raw('analysis',99)],'medium:single:analysis'),0)
        self.assertEqual(FastQuestion.objects.count(),20)

    def ready(self):
        payload={'version':VERSION,'items':[{'id':'i','evidence':self.text,'page':1,'start':0,'end':len(self.text),'title':'Mesure','kind':'definition'}]}
        with connection.cursor() as cur:
            cur.execute("INSERT INTO equiz_rag.course_knowledge (document_id,fingerprint,analyzer_version,state,payload) VALUES (%s,%s,%s,'READY',%s::jsonb)",[self.doc.pk,self.doc.empreinte,VERSION,json.dumps(payload)])

    def test_urgent_generation_persists_and_serves_quiz(self):
        self.ready(); cfg={**self.config,'orientations':['analysis'],'count':5}
        with self.assertRaises(GenerationError) as err:generate(self.kb,self.allowed,cfg,[],wait_seconds=0)
        self.assertEqual(err.exception.code,'GENERATOR_RESERVE_BUILDING')
        key='medium:single:analysis'
        self.assertEqual(FastScope.objects.get(pk=self.doc.pk).targets[URGENT_KEY][key]['minimum'],5)
        def fake(body):
            self.assertEqual((body['difficulty'],body['format'],body['orientation'],body['count']),('medium','single','analysis',5))
            return {'status':'ok','questions':[self.raw('analysis',i) for i in range(5)]}
        self.assertIsNotNone(turn(fake,urgent_only=True))
        self.assertEqual(FastQuestion.objects.count(),5)
        self.assertEqual(len(generate(self.kb,self.allowed,cfg,[],wait_seconds=0)),5)
        self.assertEqual(save_questions(self.kb,[self.raw('analysis',0)],key),0)
        self.assertNotIn(URGENT_KEY,FastScope.objects.get(pk=self.doc.pk).targets)

    def test_failure_isolated_by_combination(self):
        self.ready(); keys=['medium:single:'+o for o in self.allowed]
        for k in keys:enqueue(self.doc.pk,k,increment=5,urgent=True)
        calls=[]
        def fail(body):
            calls.append(body['orientation']);return {'status':'invalid_output','questions':[]}
        turn(fail,urgent_only=True)
        FastScope.objects.filter(pk=self.doc.pk).update(next_run=timezone.now()-timedelta(seconds=1))
        turn(fail,urgent_only=True)
        self.assertEqual(set(calls),set(self.allowed))
        self.assertEqual(set(FastScope.objects.get(pk=self.doc.pk).targets[RETRY_KEY]),set(keys))

    def test_unique_policy_keeps_historical_multiple_rows(self):
        from academics.reserve_simple import GROUPS, groups
        key='medium:multiple:analysis'
        row=self.raw('analysis',123);row['correct']=['A','B']
        FastQuestion.objects.create(id='f'*64,document=self.doc,fingerprint=self.doc.empreinte,policy='fast-r4-auto-v1',record={'group':key,'row':row})
        self.assertNotIn(key,GROUPS)
        self.assertEqual(len(module_groups(self.module)),6)
        self.assertEqual(records_for(self.kb,key),[])
        self.assertEqual(save_questions(self.kb,[row],key),0)
        with self.assertRaises(ValueError): groups({**self.config,'response_format':'multiple'},self.allowed)
        enqueue(self.doc.pk,manual=True)
        self.assertEqual(set(FastScope.objects.get(pk=self.doc.pk).targets),set(module_groups(self.module)))
        self.assertEqual(FastQuestion.objects.count(),1)
