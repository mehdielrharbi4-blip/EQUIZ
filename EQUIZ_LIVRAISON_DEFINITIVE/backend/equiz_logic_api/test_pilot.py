import json, os, time, unittest
from unittest.mock import patch
import httpx
from adaptive import MODELS, Pool, Worker, AdaptiveJournal
from pilot_config import prepare
from test_adaptive import cfg,response
from test_simple import Fake,body
from simple import run

class PilotTests(unittest.TestCase):
    def setUp(self):
        p=patch.dict(os.environ,{'EQUIZ_GROQ_API_KEY':'test','EQUIZ_FREE_ONLY_GROQ':'1','EQUIZ_OPENROUTER_API_KEY':'test','EQUIZ_FREE_ONLY_ROUTER':'1'},clear=True);p.start();self.addCleanup(p.stop)
    def test_catalog_paid_excluded_and_distinct(self):
        def h(req):
            if req.url.host=='api.groq.com':return httpx.Response(200,json={'data':[{'id':MODELS['qwen'].model},{'id':MODELS['oss120'].model}]})
            return httpx.Response(200,json={'data':[{'id':MODELS['nemotron'].model,'pricing':{'prompt':'0','completion':'0'}},{'id':MODELS['router-nano'].model,'pricing':{'prompt':'1','completion':'0'}}]})
        with httpx.Client(transport=httpx.MockTransport(h)) as c:
            conf,report=prepare(c)
        self.assertIn('nemotron',conf['judge']);self.assertNotIn('router-nano',conf['author']);self.assertNotIn('nim-deepseek-pro',conf['author'])
    def test_gemma_same_identity(self):
        self.assertEqual(MODELS['gemma26'].identity,MODELS['router-gemma26'].identity)
        self.assertEqual(MODELS['gemma31'].identity,MODELS['router-gemma31'].identity)
    def test_three_successive_with_groq_shared_quota(self):
        # Mock independent Router fallback; no external requests.
        conf=cfg(('qwen','router-nano'),('oss120','nemotron'))
        for round_ in range(3):
            a,j=Fake(),Fake()
            def h(req):
                d=json.loads(req.content);m=d['model']
                if round_>0 and req.url.host=='api.groq.com':return httpx.Response(429,text='organization daily requests',headers={'retry-after':'3600'})
                text=d['messages'][1]['content'];inst,suffix=text.split('\nReturn JSON conforming to this schema:\n',1);spec,payload=suffix.split('\nDATA JSON:\n',1);fields=json.loads(spec)['properties'];payload=json.loads(payload)
                task='blind_audit' if 'reponses_correctes' in fields else 'answer_first'
                return response((j if task=='blind_audit' else a).ask(task,inst,payload,fields,0),m)
            with httpx.Client(transport=httpx.MockTransport(h)) as c:
                pool=Pool(AdaptiveJournal(),time.monotonic()+10,c,conf)
                r=run(body(),Worker(pool,'author','fr'),Worker(pool,'judge','fr'),pool.journal,simulation=True)
                self.assertTrue(r['complete'],r['stats']);self.assertEqual(len(r['questions']),10)
                events=pool.journal.summary()['events']
                self.assertEqual(events[('qwen' if not round_ else 'router-nano')+':author:accepted'],10)
                self.assertEqual(events[('oss120' if not round_ else 'nemotron')+':judge:accepted'],10)
