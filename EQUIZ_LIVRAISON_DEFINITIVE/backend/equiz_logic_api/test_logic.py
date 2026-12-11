import json, os, tempfile, unittest, zipfile
from pathlib import Path
from logic_checks import relation_hints, unchanged_repair, explicit_verdict
from simple import audit_defect,run
from engine import Journal
from test_simple import Fake,body

class LogicTests(unittest.TestCase):
    def test_implication_and_equivalence(self):
        self.assertEqual(relation_hints(['x² ≥ 0','x^2 >= -1','x² < 0']),['A implies B for the common scalar'])
        self.assertEqual(relation_hints(['x=0','x>=0','x<=0']),['A implies B for the common scalar','A implies C for the common scalar'])
        self.assertEqual(relation_hints(['x>0','x ≥ 0','x >= 0']),['A implies B for the common scalar','A implies C for the common scalar','B iff C for the common scalar'])
    def test_no_symbol_or_domain_guess(self):
        self.assertEqual(relation_hints(['x2>=0','x² >= -1','X²>=0']),[])
        self.assertEqual(relation_hints(['F = F⊥⊥','F⊥⊥ = adhérence F','F est fini']),[])
    def test_context_dependent_implication_is_hint_only(self):
        self.assertIsNone(audit_defect({'analyse_options':'A=V; B=F; C=F','reponses_correctes':['A']},'A'))
    def test_private_conflict(self):
        for check in ('A=V; B=V; C=F','A=V; B=U; C=F'):
            self.assertIn('inconsistent',audit_defect({'analyse_options':check,'reponses_correctes':['A']},'A'))
        self.assertIsNone(audit_defect({'analyse_options':'A=F; B=V; C=F','reponses_correctes':['B']},'B'))
    def test_unchanged_and_permuted(self):
        old=dict(question='Quelle relation ?',contexte='',bonne_reponse='x=0',d1='x>=0',d2='x<=0')
        new=dict(old,d1='x<=0',d2='x>=0')
        self.assertTrue(unchanged_repair(old,new,'audit: multiple correct options A,B'))
        self.assertFalse(unchanged_repair(old,dict(new,d1='x=2'),'audit: multiple correct options A,B'))
        self.assertFalse(unchanged_repair(old,new,'invalid independent explanation'))
        self.assertFalse(unchanged_repair(old,dict(old,bonne_reponse=old['d1'],d1=old['bonne_reponse']),'author/judge answer disagreement'))
        self.assertTrue(unchanged_repair(old,new,'author/judge answer disagreement'))
    def test_real_rejected_projection_replay(self):
        f=os.environ.get('EQUIZ_NEIGHBORS_RESULTS')
        if not f:self.skipTest('historical archive not supplied')
        with zipfile.ZipFile(f) as z:
            drafts=[json.loads(x) for x in z.read('simple/run_01/drafts.jsonl').splitlines()]
        rows=[r for r in drafts if r['candidate']==11]
        self.assertEqual(len(rows),2)
        self.assertTrue(unchanged_repair(rows[0]['draft'],rows[1]['draft'],'audit: multiple correct options A,B'))
    def test_no_second_audit_for_unchanged_multiple(self):
        class Author(Fake):
            def ask(self,task,inst,data,fields,temp):
                r=super().ask(task,inst,data,fields,temp)
                if task=='repair':
                    self.assert_feedback(data)
                    return {k:data['previous'][k] for k in fields}
                return r
            def assert_feedback(self,data):
                assert set(data['audit_feedback']['options'])=={'A','B','C'}
        class Judge(Fake):
            def ask(self,task,inst,data,fields,temp):
                r=super().ask(task,inst,data,fields,temp)
                if data['notion']=='Propriété P0':r.update(analyse_options='A=V; B=V; C=F',reponses_correctes=['A','B'])
                return r
        b=body(11);b['history']=[dict(source_key='d::'+str(i),question='Historique '+str(i),contexte='',orientation='concepts') for i in range(1,11)]
        with tempfile.TemporaryDirectory() as p:
            a,z=Author(),Judge();r=run(b,a,z,Journal(p),simulation=True)
        self.assertTrue(r['complete']);self.assertEqual(len(z.calls),11);self.assertEqual(r['stats']['repairs'],1);self.assertEqual(r['stats']['abandoned'],1)
        self.assertEqual(sum(d['notion']=='Propriété P0' for _,d in z.calls),1)
    def test_rekey_requires_fresh_judge(self):
        class Judge(Fake):
            def ask(self,task,inst,data,fields,temp):
                r=super().ask(task,inst,data,fields,temp)
                if data['notion']=='Propriété P0':
                    # Deliberately disagree with correct source value, twice.
                    r.update(reponses_correctes=[next(k for k in 'ABC' if k not in r['reponses_correctes'])])
                return r
        b=body(11);b['history']=[dict(source_key='d::'+str(i),question='Historique '+str(i),contexte='',orientation='concepts') for i in range(1,11)]
        with tempfile.TemporaryDirectory() as p:r=run(b,Fake(),Judge(),Journal(p),simulation=True)
        self.assertTrue(r['complete']);self.assertNotIn('d::0',{q['source_key'] for q in r['questions']})

if __name__=='__main__':unittest.main()
