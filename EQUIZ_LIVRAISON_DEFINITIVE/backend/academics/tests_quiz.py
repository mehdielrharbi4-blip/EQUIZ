from django.test import TestCase, SimpleTestCase
from unittest.mock import patch
from django.utils import timezone
from . import tests_modules
from .models import Chapitre, Document
from .quiz_rules import difficulty_plan, score_question


class QuizConfigTests(TestCase):
    teacher_url = tests_modules.ModuleTests.teacher_url
    user = tests_modules.ModuleTests.user
    auth = tests_modules.ModuleTests.auth
    create = tests_modules.ModuleTests.create

    def setUp(self):
        tests_modules.ModuleTests.setUp(self)
        self.module = self.create(types_autorises=['knowledge', 'analysis', 'calculation'])
        self.chapter = Chapitre.objects.create(module=self.module, titre='Cours')
        self.doc = Document.objects.create(chapitre=self.chapter, nom='cours.pdf', taille=20, empreinte='a'*64, pages=['Cours de mécanique'], extraction='PRET')
        self.options = f'/api/student/quiz/options/{self.module.pk}/'
        self.url = '/api/student/quiz/validate/'
        self.data = dict(response_format='single', module=str(self.module.pk), chapters=[str(self.chapter.pk)], documents=[str(self.doc.pk)], orientations=['knowledge','analysis','calculation'], difficulty='medium', count=10)
        self.auth(self.student)
        # Isolated endpoint tests; the real relay and GPU are tested separately.
        def knowledge(ids):
            docs=Document.objects.filter(pk__in=ids,extraction__in=('PRET','PARTIEL'),date_archivage__isnull=True)
            return {str(d.pk):{'version':'course-knowledge-4','items':[{'id':'fixture','page':i+1,'start':0,'end':len(p),'evidence':p,'kind':'relation','title':'Relation'} for i,p in enumerate(d.pages) if p.strip()]} for d in docs}
        for target, fn in [('academics.quiz_views.read_knowledge',knowledge),('academics.v42_gateway.ck.read_knowledge',knowledge),('academics.quiz_views.configured',lambda:True),('academics.generation_view.configured',lambda:True),('academics.generation_view.close_old_connections',lambda:None)]:
            m=patch(target,side_effect=fn);m.start();self.addCleanup(m.stop)

    def post(self, **changes):
        return self.client.post(self.url, {**self.data, **changes}, format='json')

    def test_options_and_fixed_configuration(self):
        res = self.client.get(self.options)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['chapters'][0]['documents'][0]['id'], str(self.doc.pk))
        self.assertNotIn('pages', res.data['chapters'][0]['documents'][0])
        res = self.post()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['difficulty_plan'], ['medium']*10)
        self.assertTrue(res.data['generation_available'])
        self.assertTrue(self.client.get(self.options).data['chapters'][0]['documents'][0]['analysis_ready'])

    def test_role_and_promotion_scope(self):
        for actor, status in ((self.other_student, 404), (self.teacher, 403), (self.admin, 403)):
            self.auth(actor)
            self.assertEqual(self.client.get(self.options).status_code, status)
            self.assertEqual(self.post().status_code, status)

    def test_invalid_config(self):
        for changes in (dict(count=16), dict(difficulty='progressive'), dict(response_format='mixed'), dict(response_format='multiple'), dict(orientations=['code']), dict(documents=[]), dict(chapters=[str(self.chapter.pk)]*2), dict(extra=True)):
            self.assertEqual(self.post(**changes).status_code, 400, changes)

    def test_scan_and_archive(self):
        self.doc.extraction = 'SCAN'
        self.doc.pages = ['']
        self.doc.save()
        self.assertEqual(self.post().data['code'], 'DOCUMENT_ANALYSIS_NOT_READY')
        self.doc.date_archivage = timezone.now()
        self.doc.save()
        self.assertEqual(self.post().status_code, 404)

    def test_wrong_chapter_and_partial(self):
        self.doc.extraction = 'PARTIEL'
        self.doc.pages = ['', 'Cours']
        self.doc.save()
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post().data['partial_document_count'], 1)
        self.doc.pages = ['', '  ']
        self.doc.save()
        self.assertEqual(self.post().data['code'], 'DOCUMENT_ANALYSIS_NOT_READY')
        other = Chapitre.objects.create(module=self.module, titre='Autre')
        self.assertEqual(self.post(chapters=[str(self.chapter.pk), str(other.pk)]).data['code'], 'CHAPTER_WITHOUT_DOCUMENT')

    def test_pending_pdf_is_visible_but_not_admissible(self):
        pending = Document.objects.create(chapitre=self.chapter, nom='pending.pdf', taille=20, empreinte='b'*64, pages=[], extraction='PARTIEL')
        rows = self.client.get(self.options).data['chapters'][0]['documents']
        row = next(r for r in rows if r['id'] == str(pending.pk))
        self.assertFalse(row['analysis_ready'])
        self.assertEqual(row['analysis_state'], 'PROCESSING')
        self.assertNotIn('pages', row)
        result = self.post(documents=[str(self.doc.pk), str(pending.pk)])
        self.assertEqual(result.status_code, 409)
        self.assertEqual(result.data['code'], 'DOCUMENT_ANALYSIS_NOT_READY')
        self.assertEqual(self.post().status_code, 200)

    def test_extracted_but_not_analyzed_or_empty_knowledge(self):
        for payload in ({}, {str(self.doc.pk): {'version':'course-knowledge-4','items':[]}}):
            with patch('academics.quiz_views.read_knowledge', return_value=payload):
                row = self.client.get(self.options).data['chapters'][0]['documents'][0]
                self.assertFalse(row['analysis_ready'])
                self.assertEqual(self.post().status_code, 409)


class QuizRulesTests(SimpleTestCase):
    def test_progressive_counts(self):
        for n in (5,10,15,20,30):
            plan = difficulty_plan('progressive', n)
            self.assertEqual(len(plan), n)
            self.assertEqual(plan, sorted(plan, key=['easy','medium','hard'].index))
        self.assertEqual(difficulty_plan('hard', 5), ['hard']*5)

    def test_exact_scoring(self):
        self.assertEqual(score_question(['A'], ['A'], 'single'), 1)
        self.assertEqual(score_question(['A'], [], 'single'), 0)
        self.assertEqual(score_question(['A','C'], ['C','A'], 'multiple'), 1)
        self.assertEqual(score_question(['A','C'], ['A'], 'multiple'), 0)
        self.assertEqual(score_question(['A','C'], ['A','B','C'], 'multiple'), 0)
        for key, answer, fmt in [(['A','A'], ['A'], 'multiple'), (['A'], ['A','B'], 'single'), (['A'], ['A'], 'multiple')]:
            with self.assertRaises(ValueError):
                score_question(key, answer, fmt)
