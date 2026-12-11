"""Regression tests for the new hint and private audit; model answers simulated."""
import json, os, tempfile, unittest
from copy import deepcopy
from pathlib import Path
from context_quality import enrich_pools, distractor_guidance, neighbor_titles, AUDIT_RULES, AUTHOR_RULES
from simple import run, AUDIT, audit_defect
from gpu import schema, parse_output
from engine import plan, Journal
from test_simple import body, Fake

class Neighbors(unittest.TestCase):
    def test_same_doc_chapter_orientation_and_range(self):
        b=body(12); items=b['kb']['documents'][0]['items']; items[0]['notion']='Projection orthogonale'; items[0]['page']=10
        for x in items[8:]:x['page']=50
        for i, title, page in [(1,'Projection vectorielle',11),(2,'Norme du résidu',10),(3,'Produit scalaire',9),(4,'Projection hors chapitre',10),(5,'Projection hors orientation',10),(6,'Projection lointaine',25),(7,'Projection orthogonale',10)]:
            items[i].update(notion=title,page=page)
        items[4]['chapitre_id']='other';items[5]['orientations']=['calcul']
        d2=deepcopy(b['kb']['documents'][0]);d2['doc_id']='other';d2['items'][1]['notion']='Projection autre document';b['kb']['documents'].append(d2)
        _,p,_=plan(b['kb'],['concepts'],['concepts'],10,1);enrich_pools(b['kb'],p)
        i=next(x for x in p['concepts'] if x['key']=='d::0')
        hint=distractor_guidance(i,'concepts')['nearby_notions']
        self.assertEqual(hint,['Projection vectorielle','Norme du résidu','Produit scalaire'])
        self.assertEqual(distractor_guidance(i,'calcul')['nearby_notions'],[])
    def test_no_neighbors_is_not_a_rejection(self):
        b=body(10)
        for i,x in enumerate(b['kb']['documents'][0]['items']):x['page']=10*i+1
        with tempfile.TemporaryDirectory() as p:
            a,z=Fake(),Fake();r=run(b,a,z,Journal(p),simulation=True)
        self.assertTrue(r['complete']); self.assertTrue(all(d['distractor_hint']['nearby_notions']==[] for _,d in a.calls));self.assertEqual(len(a.calls)+len(z.calls),20)
    def test_private_analysis_is_not_published(self):
        class Capture(Fake):
            def ask(self,task,inst,data,fields,temp):
                r=super().ask(task,inst,data,fields,temp)
                if task=='blind_audit':
                    assert 'distractor_hint' not in data
                    assert list(fields)==['analyse_options','reponses_correctes','explication']
                    r['analyse_options']='PRIVATE A/B/C CHECK'
                return r
        with tempfile.TemporaryDirectory() as p:
            a,z=Fake(),Capture();r=run(body(),a,z,Journal(p),simulation=True)
            self.assertIn('PRIVATE A/B/C CHECK', (Path(p)/'audits.jsonl').read_text())
        self.assertTrue(r['complete']);self.assertNotIn('PRIVATE A/B/C CHECK',json.dumps(r));self.assertEqual(len(z.calls),10)
    def test_weak_inequality_verdict_and_schema(self):
        raw={'analyse_options':'A vraie (carré positif ou nul), B vraie (majoration plus faible), C fausse.','reponses_correctes':['A','B'],'explication':'Deux propositions vraies.'}
        r=parse_output(json.dumps(raw),AUDIT)
        self.assertIn('multiple',audit_defect(r,'A'))
        self.assertEqual(schema(AUDIT)['required'],['analyse_options','reponses_correctes','explication'])
        self.assertIn('count BOTH',AUDIT_RULES)
        self.assertIn('not evidence for the correct answer',AUTHOR_RULES)
    def test_real_export_titles_verbatim(self):
        from benchmark import load_export
        f=os.environ.get('EQUIZ_TEST_EXPORT')
        if not f:self.skipTest('real export not supplied')
        kb,s=load_export(f,['concepts']);_,p,_=plan(kb,s,s,10,104729);enrich_pools(kb,p)
        titles={x['notion'].strip() for x in p['concepts']};seen=0
        for i in p['concepts']:
            h=i['neighbor_titles']['concepts'];self.assertLessEqual(len(h),3)
            self.assertTrue(set(h)<=titles);self.assertNotIn(i['notion'].strip(),h);seen+=bool(h)
        self.assertGreater(seen,0)

if __name__=='__main__':unittest.main()
