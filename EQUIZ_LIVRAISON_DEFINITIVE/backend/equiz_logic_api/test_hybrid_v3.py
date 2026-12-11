"""Controller tests with synthetic workers only; no data published."""
import json, os, tempfile, time, unittest
from unittest.mock import patch
import httpx
from adaptive import Pool, Worker, AdaptiveJournal, MODELS
from simple import run
from test_simple import Fake, body
from test_adaptive import cfg, response
from hybrid_quality import notation_ok, check_presentation
from simple import Rejected
from gpu import repair_math_json

class QualityFake(Fake):
    def ask(self,task,inst,data,fields,temp):
        x=super().ask(task,inst,data,fields,temp)
        if task=='blind_audit':
            keys=x['reponses_correctes']
            x['analyse_options']='; '.join(k+'='+('V' if k in keys else 'F') for k in 'ABC')
            x['pedagogie']='ok'
        return x

class HybridTests(unittest.TestCase):
    def test_only_missing_questions_and_independence(self):
        a,j=QualityFake(),QualityFake();accepted=[]
        def handler(req):
            d=json.loads(req.content);m=d['model']
            inst,rest=d['messages'][1]['content'].split('\nReturn JSON conforming to this schema:\n',1)
            spec,payload=rest.split('\nDATA JSON:\n',1)
            fields=json.loads(spec)['properties'];payload=json.loads(payload)
            task='blind_audit' if 'reponses_correctes' in fields else 'answer_first'
            return response((j if task=='blind_audit' else a).ask(task,inst,payload,fields,0),m)
        env={'EQUIZ_GROQ_API_KEY':'fake','EQUIZ_FREE_ONLY_GROQ':'1'}
        with patch.dict(os.environ,env),httpx.Client(transport=httpx.MockTransport(handler)) as client:
            pool=Pool(AdaptiveJournal(),time.monotonic()+10,client,cfg(('qwen',),('oss120',)))
            r=run(body(),Worker(pool,'author','fr'),Worker(pool,'judge','fr'),pool.journal,simulation=True,
                  quota_override={'concepts':2},on_accept=accepted.append)
        self.assertTrue(r['complete']);self.assertEqual(len(accepted),2)
        self.assertEqual(len(a.calls),2);self.assertEqual(len(j.calls),2)
        self.assertEqual(accepted[0]['validation']['author'],[MODELS['qwen'].identity])
        self.assertEqual(accepted[0]['validation']['judge'],[MODELS['oss120'].identity])
    def test_partial_acceptance_survives_stop(self):
        from engine import WorkerFailure
        class Stop(QualityFake):
            def ask(self,*args):
                if len(self.calls)>=2:raise WorkerFailure('quota test')
                return super().ask(*args)
        accepted=[]
        with tempfile.TemporaryDirectory() as p:
            from engine import Journal
            r=run(body(),QualityFake(),Stop(),Journal(p),simulation=True,
                  quota_override={'concepts':5},on_accept=accepted.append)
        self.assertFalse(r['complete']);self.assertEqual(len(accepted),2)
    def test_quality_rejection(self):
        class Reject(QualityFake):
            def ask(self,*args):
                x=super().ask(*args)
                if args[0]=='blind_audit':x['pedagogie']='reject'
                return x
        accepted=[]
        from engine import Journal
        with tempfile.TemporaryDirectory() as p:
            r=run(body(2),QualityFake(),Reject(),Journal(p),simulation=True,
                  quota_override={'concepts':1},on_accept=accepted.append)
        self.assertFalse(r['complete']);self.assertEqual(accepted,[])
    def test_math_and_leak(self):
        for s in (r'$\\frac{1}{2}$'.replace('\\\\','\\'),r'\(\frac{1}{2}\)',r'$$x^2$$','Texte ordinaire'):
            self.assertTrue(notation_ok(s),repr(s))
        for s in (r'frac{1}{2}',r'\frac{1}{2}',r'$\frac{1}{2$', '\x0crac{1}{2}'):
            self.assertFalse(notation_ok(s),repr(s))
        with self.assertRaises(Rejected):
            check_presentation('Question ?', 'La valeur exacte est une constante positive.', ['une constante positive','négative','nulle'],'concepts')
    def test_math_delimiter_json(self):
        self.assertEqual(json.loads(repair_math_json(r'{"x":"\(a\)"}'))['x'],r'\(a\)')
