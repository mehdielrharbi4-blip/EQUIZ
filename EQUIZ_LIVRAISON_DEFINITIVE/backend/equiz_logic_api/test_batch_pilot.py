import json, os, time, unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import httpx
from adaptive import Pool, AdaptiveJournal, MODELS
from batch_pilot import run_batch, redundant_options
from test_simple import body
from test_adaptive import response
from test_hybrid_v3 import QualityFake
from contract3 import convert, ContractError

class BatchTests(unittest.TestCase):
    def execute(self,b=None,bad=False,quota=False,oversize=False,invalid_slot=False,return_pool=False,state=None,midstop=False):
        b=b or body(35,['concepts','analyse']); calls=[];a=QualityFake();j=QualityFake();failed=False; sizes=[]; dropped=False
        def handler(req):
            nonlocal failed,dropped
            d=json.loads(req.content);model=d['model'];calls.append(model)
            if midstop and len(calls)>3:return httpx.Response(429,text='organization tokens per day',headers={'retry-after':'3600'})
            if quota and not failed and model==MODELS['qwen'].model:
                failed=True;return httpx.Response(429,text='model '+model+' tokens per day',headers={'retry-after':'3600'})
            _,suffix=d['messages'][1]['content'].split('\nKeys: ',1)
            names,payload=suffix.split('\nDATA JSON:\n',1);fields=json.loads(names);payload=json.loads(payload);out={}
            sizes.append((len(req.content),len(payload)))
            self.assertTrue(all('course_context' not in item for item in payload.values()))
            self.assertLessEqual(len(payload),3)
            if oversize and len(payload)>1:return httpx.Response(413,text='request too large')
            for sid,item in payload.items():
                fs={k[len(sid)+1:]:None for k in fields if k.startswith(sid+'_')}
                task='blind_audit' if 'reponses_correctes' in fs else 'solve' if 'bonne_reponse' in fs else 'question_first'
                if task=='blind_audit':
                    self.assertEqual(model,MODELS['oss120'].model)
                    val=j.ask(task,'',item,fs,0)
                    if bad:val.update(reponses_correctes=['A','C'],analyse_options='A=V; B=F; C=V')
                else:
                    self.assertNotEqual(model,MODELS['oss120'].model)
                    self.assertNotIn('bonne_reponse',item)
                    val=a.ask(task,'',item,fs,0)
                out.update({sid+'_'+k:val[k] for k in fs})
            if invalid_slot and not dropped:
                dropped=True;out.pop(next(iter(out)))
            return response(out,model)
        scope={'orientations':['concepts','analyse'],'languages':['fr']}
        conf={'author':{'qwen':scope,'oss20':scope},'judge':{'oss120':scope}}
        with patch.dict(os.environ,{'EQUIZ_FREE_ONLY_GROQ':'1','EQUIZ_GROQ_API_KEY':'fake'}),httpx.Client(transport=httpx.MockTransport(handler)) as client:
            pool=Pool(AdaptiveJournal(),time.monotonic()+10,client,conf,state=state,max_calls=80)
            r=run_batch(b,pool,pool.journal,simulation=True)
        return (r,calls,pool.journal.summary(),sizes) if return_pool else (r,calls)
    def test_success_twelve_calls(self):
        r,calls=self.execute();self.assertTrue(r['complete']);self.assertEqual(len(calls),12);self.assertEqual(len(r['questions']),10);self.assertEqual(r['stats']['counts'],{'concepts':5,'analyse':5})
        with self.assertRaises(ContractError):convert(r,body(35,['concepts','analyse'])['kb'],['concepts','analyse'],'fr')
    def test_quota_rotation(self):
        r,calls=self.execute(quota=True);self.assertTrue(r['complete']);self.assertEqual(len(calls),13);self.assertIn(MODELS['oss20'].model,calls)
    def test_reject_multi_answer(self):
        r,calls=self.execute(bad=True);self.assertFalse(r['complete']);self.assertEqual(r['questions'],[]);self.assertLessEqual(len(calls),60)
    def test_successive(self):
        b=body(70,['concepts','analyse']);seen=set()
        for n in range(5):
            b['seed']=n+1;b['history']=[dict(question=s,contexte='',source_key='',orientation='') for s in seen]
            r,calls=self.execute(b);self.assertTrue(r['complete']);stems={q['question'] for q in r['questions']};self.assertFalse(seen&stems);seen.update(stems)
    def test_midquiz_daily_quota_preserves_partial_in_process(self):
        r,calls,metrics,sizes=self.execute(midstop=True,return_pool=True)
        self.assertFalse(r['complete']);self.assertEqual(len(r['questions']),3)
        self.assertEqual(metrics['accepted'],3);self.assertIn('429',r['stats']['stop'])
    def test_successive_persisted_model_quota(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)/'quota.json'
            b=body(40,['concepts','analyse']);r,calls=self.execute(b,quota=True,state=state)
            self.assertTrue(r['complete']);self.assertTrue(state.exists())
            b['history']=r['questions'];b['seed']=2
            r2,calls=self.execute(b,state=state)
            self.assertTrue(r2['complete']);self.assertNotIn(MODELS['qwen'].model,calls)
            self.assertFalse({q['question'] for q in r['questions']}&{q['question'] for q in r2['questions']})
    def test_remote_413_split(self):
        r,calls,metrics,sizes=self.execute(oversize=True,return_pool=True)
        self.assertTrue(r['complete']);self.assertEqual(metrics['accepted'],10)
        self.assertGreater(metrics['events']['transport:remote_split'],0)
        self.assertEqual(set(calls),{MODELS['qwen'].model,MODELS['oss120'].model})
        self.assertTrue(any(n==1 for _,n in sizes))
    def test_missing_slot_retains_other_slots(self):
        r,calls,metrics,sizes=self.execute(invalid_slot=True,return_pool=True)
        self.assertTrue(r['complete']);self.assertEqual(metrics['accepted'],10)
        self.assertEqual(metrics['events']['qwen:INVALID_SLOT'],1)
    def test_huge_context_not_sent(self):
        b=body(35,['concepts','analyse'])
        doc=b['kb']['documents'][0]
        doc['page_contexts']={str(x['page']):x['texte_source']+' Z'*50000 for x in doc['items']}
        r,calls,metrics,sizes=self.execute(b,return_pool=True)
        self.assertTrue(r['complete']);self.assertLess(metrics['events']['transport:max_bytes'],6000)
    def test_repeated_premises(self):
        shared='La famille contient ensemble vide et est stable par passage au complémentaire et par '
        self.assertTrue(redundant_options([shared+s for s in ('union finie','union dénombrable','intersection dénombrable')]))
        self.assertFalse(redundant_options(['Union finie','Union dénombrable','Intersection dénombrable']))
if __name__=='__main__':unittest.main()
