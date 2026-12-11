"""Prompt wiring and controller regressions; not evidence of new model reasoning."""
import tempfile, unittest
from context_quality import DISTRACTOR_FAMILIES, distractor_guidance, AUTHOR_RULES, AUDIT_RULES, enrich_pools
from simple import data, run, audit_defect, AUDIT
from engine import PROFILES, plan, Journal
from test_simple import body, Fake

class Distractors(unittest.TestCase):
    def test_eight_orientations_have_distinct_guidance(self):
        self.assertEqual(set(DISTRACTOR_FAMILIES), set(PROFILES))
        self.assertEqual(len(set(DISTRACTOR_FAMILIES.values())), 8)
        for o, families in DISTRACTOR_FAMILIES.items():
            self.assertGreaterEqual(len(set(families)), 2)
            self.assertEqual(distractor_guidance({},o)['families'],families)

    def test_module_metadata_or_source_fallback(self):
        b=body(); b['kb']['documents'][0]['module_title']='Analyse réelle'
        _,p,_=plan(b['kb'],b['selected'],b['selected'],10,1);enrich_pools(b['kb'],p)
        hint=data(dict(item=p['concepts'][0],orientation='concepts'),'fr')['distractor_hint']
        self.assertEqual(hint['domain'],'Analyse réelle')
        self.assertIn('domain and notion',distractor_guidance({'module_id':'opaque'},'concepts')['domain'])
        self.assertEqual(distractor_guidance({'discipline':'Physique'},'calcul')['domain'],'Physique')

    def test_guidance_is_not_a_hard_filter(self):
        self.assertIn('suggestions, not requirements',AUTHOR_RULES)
        self.assertIn('SAME question',AUTHOR_RULES)
        self.assertIn('x² >= -1 is also true',AUTHOR_RULES)
        self.assertIn('necessary-and-sufficient',AUTHOR_RULES)
        self.assertIn('explain ONLY that correct answer',AUDIT_RULES)
        self.assertIn('Do not discuss the distractors',AUDIT_RULES)

    def test_blind_judge_and_no_additional_calls(self):
        class Capture(Fake):
            def ask(self,task,inst,data,fields,temp):
                if task=='blind_audit':
                    assert 'distractor_hint' not in data
                    assert 'explain ONLY that correct answer' in inst
                    assert set(fields)==set(AUDIT)
                else:
                    assert data['distractor_hint']['families'] == DISTRACTOR_FAMILIES[data['orientation']]
                    assert 'SAME question' in inst
                return super().ask(task,inst,data,fields,temp)
        a,z=Capture(),Capture()
        with tempfile.TemporaryDirectory() as p:
            r=run(body(),a,z,Journal(p),simulation=True)
        self.assertTrue(r['complete']);self.assertEqual(len(a.calls),10);self.assertEqual(len(z.calls),10)

    def test_targeted_repair_and_reaudit(self):
        class Capture(Fake):
            def ask(self,task,inst,data,fields,temp):
                if task=='repair':
                    assert 'replace it with a different misconception' in inst
                    assert 'preserve the question and correct answer when they are sound' in inst
                return super().ask(task,inst,data,fields,temp)
        a,z=Capture(),Fake('repair')
        with tempfile.TemporaryDirectory() as p:
            r=run(body(),a,z,Journal(p),simulation=True)
        self.assertTrue(r['complete']);self.assertEqual(r['stats']['repairs'],10)
        self.assertEqual(len(z.calls),20)
        self.assertEqual(sum(t=='repair' for t,_ in a.calls),10)

    def test_consequence_replay(self):
        # Corrected human verdict for the weak-inequality failure mode.
        # Not a real Gemma inference or a symbolic proof of arbitrary statements.
        for keys in (['A','B'],['A','B','C']):
            self.assertIn('multiple',audit_defect({'reponses_correctes':keys,'explication':'Plusieurs réponses vraies.'},'A'))

if __name__=='__main__':unittest.main()
