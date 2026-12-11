import copy
import json
import unittest
from collections import Counter
from types import SimpleNamespace
import httpx
from test_simple import KB, ENV, BODY, raw
from simple_quiz import ORIENTATIONS, request_body, execute
from academics.catalog import QUESTION_TYPES, module_orientations
from academics.reserve_simple import groups, module_groups, select_grouped, signatures, allocations, unseen

class OrientationTests(unittest.TestCase):
    def test_historical_catalog_matches_prompt(self):
        self.assertEqual(tuple(ORIENTATIONS), QUESTION_TYPES)
        for orientation in QUESTION_TYPES:
            b,_=request_body(KB,'medium','single',10,1,'Cours',orientation)
            self.assertEqual(b['model'],'auto')
            self.assertIn(ORIENTATIONS[orientation], b['messages'][0]['content'])
            self.assertEqual(b['response_format'],{'type':'json_object'})
    def test_defaults_and_explicit_permissions(self):
        self.assertEqual(module_orientations(SimpleNamespace(icone='🇫🇷',types_autorises=[])), ['grammar','vocabulary','reading_comprehension'])
        module=SimpleNamespace(icone='📐',types_autorises=['calculation','analysis'])
        self.assertEqual(len(module_groups(module)),6)
        self.assertTrue(all(k.endswith(('calculation','analysis')) for k in module_groups(module)))
    def test_disallowed_orientation_and_too_many(self):
        for selected,count in [(['grammar'],5),(['analysis','calculation'],1)]:
            with self.assertRaises(ValueError):groups(dict(orientations=selected,count=count,difficulty='hard',response_format='single'),['analysis','calculation'])
    def test_one_call_per_lot_and_auto_classification(self):
        calls=[]
        def handle(req):
            data=json.loads(req.content);calls.append(data)
            self.assertIn(ORIENTATIONS['calculation'],data['messages'][0]['content'])
            return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'questions':[raw(f'Calcul {i}', ['A']) for i in range(5)]})},'finish_reason':'stop'}]})
        with httpx.Client(transport=httpx.MockTransport(handle)) as c:
            result=execute({**BODY,'format':'single','orientation':'calculation'},c,ENV)
        self.assertEqual(len(calls),1)
        self.assertEqual(result['status'],'ok')
        self.assertEqual({r['orientation'] for r in result['questions']},{'calculation'})
        self.assertEqual(len(result['questions']),5)
    def test_all_formats_and_difficulties_passed_through(self):
        for count in [5,10,15,20]:
            for d in ['easy','medium','hard']:
                for fmt in ['single']:
                    body,_=request_body(KB,d,fmt,count,1,orientation='analysis')
                    self.assertIn(f'{count} QCM',body['messages'][0]['content'])
                    self.assertIn('"A","C"' if fmt=='multiple' else '"A"',body['messages'][0]['content'])
    def fixture(self):
        keys=groups(dict(orientations=['analysis','calculation'],count=10,difficulty='medium',response_format='single'),QUESTION_TYPES)
        records={k:[dict(stem=f'{k} question {i}',orientation=k.rsplit(':',1)[-1],choices=['Correct','No 1','No 2','No 3'],correct=['A'],explanations=['Justification','-','-','-']) for i in range(7)] for k in keys}
        return keys,records
    def test_mixed_selection_balanced_and_keys_valid(self):
        keys,records=self.fixture(); original=copy.deepcopy(records)
        quiz=select_grouped(records,keys,[],10,42)
        self.assertEqual(Counter(q['orientation'] for q in quiz),{'analysis':5,'calculation':5})
        self.assertEqual(len(signatures(quiz)),10)
        for q in quiz:self.assertEqual(q['choices']['ABCD'.index(q['correct'][0])],'Correct')
        self.assertEqual(original,records)
    def test_two_students_and_successive_quizzes(self):
        keys,records=self.fixture()
        first=select_grouped(records,keys,[],10,1)
        second=select_grouped(records,keys,[q['stem'] for q in first],10,2)
        other=select_grouped(records,keys,[],10,3)
        self.assertNotEqual(signatures(first),signatures(second))
        self.assertEqual(len(signatures(first)&signatures(second)),6)
        self.assertEqual(len(other),10)
        self.assertEqual(sum(map(len,records.values())),14)
        self.assertEqual(sum(unseen(records[k],[q['stem'] for q in first+second]) for k in keys),0)
    def test_insufficient_mixed_reserve_no_partial_quiz(self):
        keys,records=self.fixture();records[keys[1]]=records[keys[1]][:2]
        self.assertEqual(select_grouped(records,keys,[],10,42),[])
    def test_odd_count_distribution(self):
        keys,records=self.fixture();quiz=select_grouped(records,keys,[],5,42)
        self.assertEqual(sorted(Counter(q['orientation'] for q in quiz).values()),[2,3])
        self.assertEqual(sum(allocations(keys,5).values()),5)
    def test_duplicate_text_across_groups_never_repeated_in_quiz(self):
        keys,records=self.fixture()
        records[keys[0]][0]['stem']=records[keys[1]][0]['stem']='Commun'
        quiz=select_grouped(records,keys,[],10,42)
        self.assertEqual(len(signatures(quiz)),10)

if __name__=='__main__':unittest.main()
