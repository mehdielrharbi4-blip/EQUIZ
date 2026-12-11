"""Offline policy, native JSON and statistics regression tests."""
import json
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from test_simple import KB, raw
from simple_quiz import request_body, parse_rows
from academics.reserve_simple import BASELINE, module_groups, choose_pending, active_urgent, URGENT_KEY
from academics.statistics_service import summarize

class FinalRetouches(unittest.TestCase):
    def test_thirty_per_combination(self):
        module=SimpleNamespace(icone='📐',types_autorises=['knowledge','calculation','analysis','application'])
        self.assertEqual(BASELINE*len(module_groups(module)),360)
    def test_urgent_beats_background(self):
        a,b='medium:single:analysis','easy:single:knowledge'
        targets={a:30,b:30};urgent={a:{'minimum':10,'until':100}}
        self.assertEqual(choose_pending(targets,{a:9,b:0},urgent,0),a)
        self.assertEqual(choose_pending(targets,{a:9,b:0},urgent,0,{a}),b)
        self.assertEqual(choose_pending(targets,{a:10,b:0},urgent,0),b)
        self.assertEqual(active_urgent({URGENT_KEY:urgent},100),{})
    def test_latex_and_duplicate_context(self):
        body,sources=request_body(KB,'easy','single',5,1,excluded_stems=['Déjà proposé'])
        self.assertEqual(body['model'],'auto');self.assertEqual(len(body['messages']),2)
        self.assertEqual(json.loads(body['messages'][1]['content'])['existing_stems'],['Déjà proposé'])
        q=raw(r'Calculer $\int_0^1 x\,dx$')
        r=parse_rows(json.dumps({'questions':[q]}),sources,'easy','single')
        self.assertEqual(r[0]['stem'],q['stem'])
        q['stem']='Calculer \x0crac{1}{2}'
        self.assertEqual(parse_rows(json.dumps({'questions':[q]}),sources,'easy','single'),[])
    def test_orientation_stats_real_answers_and_unknown(self):
        questions=[{'correct':['A'],'choices':['a','b','c','d'],'orientation':'analysis','source':{'chapter':'c'}},
                   {'correct':['A'],'choices':['a','b','c','d'],'orientation':'analysis','source':{'chapter':'d'}},
                   {'correct':['A'],'choices':['a','b','c'],'source':{'chapter':'c'}}]
        row=SimpleNamespace(questions=questions,answers=[['A'],['B'],['A']],correct_count=2,configuration={'response_format':'single'},module_id='m',pk='a',ended_at=datetime.now(timezone.utc))
        data,_=summarize([row]);by={o['id']:o for o in data['orientations']}
        self.assertEqual((by['analysis']['correct'],by['analysis']['total'],by['analysis']['rate']),(1,2,50))
        self.assertEqual(by['unclassified']['rate'],100)
        data,_=summarize([row],'c');self.assertEqual(data['total'],2)
        self.assertEqual(next(o['rate'] for o in data['orientations'] if o['id']=='analysis'),100)
