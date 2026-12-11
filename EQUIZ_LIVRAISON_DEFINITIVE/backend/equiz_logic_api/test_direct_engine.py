"""No live provider calls: HTTP simulation and real concurrent local state."""
import json, re, time, tempfile, unittest, threading, subprocess, os, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import httpx
from direct_engine import Gateway, Rotation, CANDIDATES, build_row, run, prompt, similar, SKILLS, clean_notation
from adaptive import AdaptiveJournal
from simple import Rejected
from test_simple import body


def payload(n=90,orientations=None,module='m'):
    b=body(n,orientations or ['concepts','analyse'])
    b['kb']['module_id']=module
    d=b['kb']['documents'][0];d['module_id']=module;d['doc_id']=module+'-doc'
    d['page_contexts']={str(i['page']):i['texte_source'] for i in d['items']}
    return b

def draft(n,lang='fr',o='concepts'):
    # Structurally valid synthetic output, not a real model-quality benchmark.
    return dict(question=f'Quelle valeur correspond à la propriété P{n} ?',contexte='',bonne_reponse=str(100+n),d1=str(101+n),d2=str(102+n),explication=f'La valeur définie dans le passage est {100+n}.',execution_kind='none',execution='NA')

class DirectTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'rotation.sqlite3';self.calls=[];self.lock=threading.Lock();self.inflight=set();self.overlap=False;self.collisions=[]
    def gateway(self,quota=False,bad=False,slow=False):
        def handler(req):
            self.assertEqual(req.url.host,'127.0.0.1')
            if req.url.path.endswith('/models'):
                return httpx.Response(200,json={'data':[{'id':m} for m in CANDIDATES+['auto','llama-guard-3-8b']]})
            obj=json.loads(req.content);m=obj['model'];p=obj['messages'][0]['content']
            self.assertEqual(len(obj['messages']),1);self.assertIn('Write ONE',p);self.assertNotIn('course_context',p)
            source=json.loads(p.split('\nSOURCE JSON: ')[1]);n=int(re.search(r'P(\d+)',source).group(1));
            with self.lock:
                self.calls.append(m)
                if m in self.inflight:self.collisions.append(m)
                self.inflight.add(m);self.overlap|=len(self.inflight)>1
            try:
                if slow:time.sleep(.01)
                if quota and m==CANDIDATES[0]:return httpx.Response(429,headers={'retry-after':'3600'},json={'error':'quota'})
                if bad and m==CANDIDATES[1]:return httpx.Response(200,json={'choices':[{'message':{'content':'not json'}}]})
                out=draft(n)
                if 'interpret a supplied verbatim reading passage' in p:out['contexte']=source
                return httpx.Response(200,headers={'x-routed-via':'mock/'+m},json={'choices':[{'message':{'content':json.dumps(out,ensure_ascii=False)},'finish_reason':'stop'}],'usage':{'total_tokens':350}})
            finally:
                with self.lock:self.inflight.discard(m)
        client=httpx.Client(transport=httpx.MockTransport(handler),trust_env=False);self.addCleanup(client.close)
        j=AdaptiveJournal();return Gateway(client,Rotation(self.path),j,time.monotonic()+15),j
    def test_three_successive_quizzes_and_rotation(self):
        b=payload();history=[];prev=set()
        for i in range(3):
            b['seed']=i+7;b['history']=history[:];g,j=self.gateway();r=run(b,g,j)
            self.assertTrue(r['complete'],r['stats']);self.assertEqual(j.accepted,10);self.assertEqual(r['stats']['counts'],{'concepts':5,'analyse':5})
            stems={q['question'] for q in r['questions']};self.assertFalse(stems&prev);prev.update(stems);history=r['questions']+history
        self.assertGreaterEqual(len(set(self.calls)),30)
    def test_ten_calls_without_rejections(self):
        g,j=self.gateway();r=run(payload(),g,j);self.assertTrue(r['complete']);self.assertEqual(g.calls,10);self.assertEqual(len(set(self.calls)),10)
    def test_quota_and_malformed_output(self):
        g,j=self.gateway(quota=True,bad=True);r=run(payload(),g,j);self.assertTrue(r['complete']);self.assertEqual(g.calls,12)
        g,j=self.gateway();r=run(payload(),g,j);self.assertTrue(r['complete']);self.assertNotIn(CANDIDATES[0],self.calls[12:])
    def test_concurrent_two_modules(self):
        g1,j1=self.gateway(slow=True);g2,j2=self.gateway(slow=True)
        with ThreadPoolExecutor(2) as pool:
            f=pool.submit(run,payload(module='a'),g1,j1);h=pool.submit(run,payload(module='b'),g2,j2);r1,r2=f.result(),h.result()
        self.assertTrue(r1['complete'] and r2['complete']);self.assertTrue(self.overlap);self.assertEqual(self.collisions,[])
        for r,m in ((r1,'a'),(r2,'b')):self.assertTrue(all(q['references'][0]['document_id']==m+'-doc' for q in r['questions']))
    def test_all_orientations_balanced(self):
        g,j=self.gateway();b=payload(100,list(SKILLS));r=run(b,g,j)
        self.assertTrue(r['complete'],r['stats'])
        self.assertEqual(r['stats']['counts'],r['stats']['quota']);self.assertEqual(set(r['stats']['counts']),set(SKILLS));self.assertEqual(sum(r['stats']['quota'].values()),10)
    def test_presentation_and_exact_source(self):
        b=payload();item=b['kb']['documents'][0]['items'][0]|{'key':'m-doc::0','doc_id':'m-doc'}
        d=draft(0);q=build_row(d,item,'concepts','fr',1,1);self.assertEqual(q['verification'],'direct_single_model_local_checks')
        self.assertEqual(q['references'][0]['extrait'],item['texte_source']);self.assertEqual(q['propositions'][q['index_bonne_reponse']],d['bonne_reponse'])
        with self.assertRaises(Rejected):build_row(d|{'d1':d['bonne_reponse']},item,'concepts','fr',1,1)
        with self.assertRaises(Rejected):build_row(d|{'explication':'La formule est frac{a}{b}.'},item,'concepts','fr',1,1)
        with self.assertRaises(Rejected):build_row(d|{'question':'Quelle est la définition de cette propriété ?'},item,'analyse','fr',1,1)
        with self.assertRaises(Rejected):build_row(d|{'contexte':'Passage inventé.'},item,'comprehension','fr',1,1)
        self.assertTrue(similar('Quel est le résultat de cette opération ?', 'Quel est le resultat de cette opération ?'))
        self.assertFalse(similar('Calculer 2+3','Calculer 2+4'))
        self.assertTrue(clean_notation(r'La fraction \( \frac{a}{b} \)'))
        self.assertFalse(clean_notation(r'La fraction \( frac{a}{b} \)'))
    def test_cli_no_silent_groq_fallback(self):
        from api_cli import run_api
        from api_transport import APIError
        with patch.dict(os.environ,{'EQUIZ_QUIZ_TRANSPORT':'groq','EQUIZ_GROQ_API_KEY':'fake'}):
            with self.assertRaises(APIError):run_api(payload())
    def test_language_prompt(self):
        i={'texte_source':'Test'}
        for lang,word in [('fr','French'),('en','English'),('ar','Arabic')]:self.assertIn('Language: '+word,prompt(i,'concepts',lang,[]))

if __name__=='__main__':unittest.main()
