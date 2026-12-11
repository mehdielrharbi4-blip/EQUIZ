"""Focused regression tests for partial documents, role-scoped notifications and admin directory."""
from datetime import timedelta
from uuid import uuid4
from django.db import connection
from django.test import TestCase
from django.utils import timezone
from accounts.jwt_service import JWTClaims
from rest_framework.test import APIClient
from accounts.models import User
from .models import (AnneeUniversitaire,Cursus,Promotion,AffectationEtudiant,AutorisationEnseignant,Module,Chapitre,Document,QuizAttempt,FastAssignment,SiteReport)
from .course_knowledge import claim,read_knowledge,finish,VERSION
from .course_status import attach_teacher_status
from .v42_contract import snapshot
from .course_analyzer import paragraph_spans

class FinalReleaseTests(TestCase):
    def setUp(self):
        self.client=APIClient()
        def user(role,n):
            return User.objects.create_user(email=f'{n}@example.com',nom=n,prenom='Test',role=role,statut='ACTIF',auth_user_id=uuid4())
        self.admin=user('ADMIN','admin');self.teacher=user('TEACHER','teacher');self.other=user('TEACHER','other');self.student=user('STUDENT','student');self.outsider=user('STUDENT','outsider')
        y=AnneeUniversitaire.objects.create(debut=2026);c=Cursus.objects.create(nom='Final test')
        self.p=Promotion.objects.create(annee=y,cursus=c,niveau='1A',annee_diplomation=2029)
        for t in (self.teacher,self.other):AutorisationEnseignant.objects.create(enseignant=t,promotion=self.p)
        AffectationEtudiant.objects.create(etudiant=self.student,promotion=self.p)
        self.module=Module.objects.create(titre='Informatique',code='JAVA',icone='💻',promotion=self.p,enseignant=self.teacher)
        ch=Chapitre.objects.create(module=self.module,titre='Java')
        self.doc=Document.objects.create(chapitre=ch,nom='partiel.pdf',taille=10,empreinte='a'*64,pages=['','Un objet Java possède un type.',''],extraction='PARTIEL')
        self.pending=Document.objects.create(chapitre=ch,nom='pending.pdf',taille=10,empreinte='b'*64,pages=[],extraction='PARTIEL')
        self.empty=Document.objects.create(chapitre=ch,nom='empty.pdf',taille=10,empreinte='c'*64,pages=[''],extraction='PARTIEL')
    def auth(self,u):
        self.client.force_authenticate(user=u,token=JWTClaims(sub=str(u.auth_user_id),session_id=str(uuid4()),role='authenticated',is_anonymous=False,aal='aal1',iss='https://test.supabase.co/auth/v1',aud='authenticated',exp=2000000000,iat=1700000000))
    def test_partial_document_keeps_page_and_blocks_empty(self):
        self.assertIsNone(claim(self.pending.pk));self.assertIsNone(claim(self.empty.pk))
        job=claim(self.doc.pk);self.assertEqual(job[0],self.doc.pk)
        spans=list(paragraph_spans(job[2]));self.assertEqual(spans[0][0],2)
        text=self.doc.pages[1]
        payload={'version':VERSION,'items':[{'id':'test','kind':'concept','title':'Objet','evidence':text,'page':2,'start':0,'end':len(text)}]}
        self.assertTrue(finish(self.doc.pk,self.doc.empreinte,payload=payload))
        kb,_=snapshot([self.doc],read_knowledge([self.doc.pk]),self.module.pk,None,None,VERSION)
        self.assertEqual(kb['documents'][0]['items'][0]['page'],2)
        rows=[{'id':str(d.pk),'extraction':d.extraction} for d in (self.doc,self.pending,self.empty)]
        attach_teacher_status(rows);self.assertEqual([x['analysis']['state'] for x in rows],['READY','BLOCKED','BLOCKED'])
        self.auth(self.student)
        r=self.client.get(f'/api/student/quiz/options/{self.module.pk}/')
        self.assertEqual(r.status_code,200); d=next(x for x in r.data['chapters'][0]['documents'] if x['id']==str(self.doc.pk));self.assertTrue(d['analysis_ready']);self.assertEqual(d['extraction'],'PARTIEL')
    def test_notifications_and_teacher_reports_scoped(self):
        now=timezone.now();assignment=FastAssignment.objects.create(module=self.module,title='TD Java',config={},questions=[],due_at=now+timedelta(days=1),published=True)
        FastAssignment.objects.create(module=self.module,title='Brouillon privé',config={},questions=[],due_at=now+timedelta(days=1),published=False)
        attempt=QuizAttempt.objects.create(student=self.student,module=self.module,session_id='x',lease_hash='x',state='SUBMITTED',configuration={'module_title':'Informatique'},questions=[{'stem':'Q','choices':['a','b','c','d'],'correct':['A'],'explanations':['ok','','','']}],answers=[['A']],correct_count=1,expires_at=now,ended_at=now)
        self.auth(self.student);r=self.client.post('/api/reports/',{'attempt_id':str(attempt.pk),'question_index':0,'reason':'OTHER','comment':'Questions répétitives : exemple'},format='json');self.assertEqual(r.status_code,201)
        rid=r.data['id'];self.assertEqual(self.client.get('/api/reports/').data['results'][0]['id'],rid)
        for u,expected in [(self.teacher,True),(self.other,False),(self.student,True),(self.outsider,False)]:
            self.auth(u);r=self.client.get('/api/notifications/');self.assertEqual(r.status_code,200);ids={n['id'] for n in r.data['results']};self.assertEqual(f'doc:{self.doc.pk}' in ids,expected);self.assertEqual(f'assignment:{assignment.pk}' in ids,expected);self.assertFalse(any('Brouillon privé' in n['message'] for n in r.data['results']))
            if u==self.teacher:self.assertIn(f'course-report:{rid}:NEW',ids)
            elif u==self.other:self.assertNotIn(f'course-report:{rid}:NEW',ids)
        self.auth(self.teacher);self.assertEqual(self.client.get('/api/teacher/reports/').data['results'][0]['id'],rid)
        self.auth(self.other);self.assertEqual(self.client.get('/api/teacher/reports/').data['results'],[])
        self.auth(self.student);self.assertEqual(self.client.get('/api/teacher/reports/').status_code,403)
        self.auth(self.admin);self.assertIn(f'report:{rid}:NEW',{v['id'] for v in self.client.get('/api/notifications/').data['results']})
    def test_admin_candidates_not_exposed(self):
        self.auth(self.student);self.assertEqual(self.client.get('/api/admin/promotions/?candidates=TEACHER').status_code,403)
        self.auth(self.admin);r=self.client.get('/api/admin/promotions/?candidates=TEACHER');self.assertEqual(r.status_code,200);self.assertEqual({v['email'] for v in r.data['results']},{self.teacher.email,self.other.email})

    def test_teacher_assignment_deletion_removes_only_its_submissions(self):
        from .models import FastAssignmentSubmission
        from .statistics_views import assignment_orientations
        from .assignment_views import ordered
        now=timezone.now()
        q={'stem':'Java est-il typé ?', 'choices':['Oui','Non','Jamais','Indéfini'], 'correct':['A'], 'explanations':['Oui.','-','-','-'],'orientation':'knowledge'}
        def assignment(title,published=True):
            return FastAssignment.objects.create(module=self.module,title=title,config={'response_format':'single','difficulty':'medium'},questions=[q],due_at=now-timedelta(days=1),published=published)
        a=assignment('Supprimer'); keep=assignment('Conserver'); draft=assignment('Brouillon',False)
        for row in (a,keep):
            FastAssignmentSubmission.objects.create(assignment=row,student=self.student,answers=[ordered(row,self.student)[0]['correct']],score=1)
        path=f'/api/teacher/assignments/{a.pk}/'
        self.auth(self.other); self.assertEqual(self.client.post(path,{'action':'delete'},format='json').status_code,404)
        self.auth(self.student); self.assertEqual(self.client.post(path,{'action':'delete'},format='json').status_code,403)
        self.auth(self.teacher); self.assertEqual(assignment_orientations(self.teacher,{})[0]['total'],2)
        self.assertEqual(self.client.post(path,{'action':'delete','extra':True},format='json').status_code,400)
        self.assertEqual(self.client.post(path,{'action':'delete'},format='json').status_code,200)
        self.assertFalse(FastAssignment.objects.filter(pk=a.pk).exists())
        self.assertFalse(FastAssignmentSubmission.objects.filter(assignment_id=a.pk).exists())
        self.assertTrue(FastAssignmentSubmission.objects.filter(assignment=keep).exists())
        self.assertEqual(assignment_orientations(self.teacher,{})[0]['total'],1)
        self.assertEqual(self.client.post(f'/api/teacher/assignments/{draft.pk}/',{'action':'delete'},format='json').status_code,200)
        self.assertTrue(Document.objects.filter(pk=self.doc.pk).exists())
        self.auth(self.student); self.assertEqual(self.client.get(f'/api/student/assignments/{a.pk}/').status_code,404)
        self.assertNotIn(f'assignment:{a.pk}',{n['id'] for n in self.client.get('/api/notifications/').data['results']})

    def test_teacher_dashboard_totals_are_scoped(self):
        self.auth(self.teacher)
        result=self.client.get('/api/teacher/documents/recent/')
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.data['summary'],{'modules':1,'chapters':1,'documents':3,'published_assignments':0})
        self.auth(self.other)
        self.assertEqual(self.client.get('/api/teacher/documents/recent/').data['summary'],{'modules':0,'chapters':0,'documents':0,'published_assignments':0})
