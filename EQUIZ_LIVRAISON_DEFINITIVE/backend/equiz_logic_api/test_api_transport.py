import json
import os
import time
import unittest
from unittest.mock import patch
import httpx
from api_transport import APIWorker, SafeJournal, APIError, AUTHOR_MODEL, JUDGE_MODEL, request_json
from api_cli import validate_context
from simple import run, Invalid
from test_simple import Fake, body

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.keypatch=patch.dict(os.environ,{'EQUIZ_GROQ_API_KEY':'fake-test-key'});self.keypatch.start();self.addCleanup(self.keypatch.stop)

    def test_full_original_pipeline_via_mock_http(self):
        a,z=Fake(),Fake();seen=[]
        def handler(req):
            d=json.loads(req.content);model=d['model'];text=d['messages'][1]['content'];inst,suffix=text.split('\nReturn JSON conforming to this schema:\n',1);schema,payload=suffix.split('\nDATA JSON:\n',1);fields=json.loads(schema)['properties'];payload=json.loads(payload)
            self.assertEqual(d['response_format'],{'type':'json_object'})
            self.assertEqual(req.url.host,'api.groq.com')
            task='blind_audit' if 'reponses_correctes' in fields else 'answer_first'
            fake=z if model==JUDGE_MODEL else a
            self.assertEqual(model,JUDGE_MODEL if task=='blind_audit' else AUTHOR_MODEL)
            seen.append(model)
            r=fake.ask(task,inst,payload,fields,0)
            return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(r)}}]})
        journal=SafeJournal();deadline=time.monotonic()+50
        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            w1=APIWorker(0,AUTHOR_MODEL,journal,1,deadline,c);w2=APIWorker(1,JUDGE_MODEL,journal,1,deadline,c)
            b=body();b['kb']['documents'][0]['page_contexts']={str(i['page']):i['texte_source'] for i in b['kb']['documents'][0]['items']};validate_context(b)
            r=run(b,w1,w2,journal,simulation=True)
        self.assertTrue(r['complete']);self.assertTrue(r['simulation']);self.assertEqual(len(r['questions']),10);self.assertTrue(all(len(q['propositions'])==3 for q in r['questions']));self.assertEqual(seen.count(AUTHOR_MODEL),10);self.assertEqual(seen.count(JUDGE_MODEL),10)

    def test_daily_quota_no_retry(self):
        with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(429,headers={'retry-after':'1'},text='Tokens per day limit reached'))) as c:
            with self.assertRaises(APIError) as e:request_json(c,'https://api.groq.com','key',{},time.monotonic()+5,sleep=lambda n:self.fail('retried daily quota'))
            self.assertEqual(e.exception.reason,'QUOTA_DAILY_TOKENS')

    def test_short_retry(self):
        calls=[]
        def h(req):
            calls.append(req);return httpx.Response(429,headers={'retry-after':'1'},text='minute') if len(calls)==1 else httpx.Response(200,json={'ok':True})
        with httpx.Client(transport=httpx.MockTransport(h)) as c:self.assertEqual(request_json(c,'https://api.groq.com','key',{},time.monotonic()+10,sleep=lambda n:None),{'ok':True})
        self.assertEqual(len(calls),2)

    def test_wrong_model_role(self):
        with self.assertRaises(ValueError):APIWorker(0,JUDGE_MODEL,SafeJournal(),1,time.monotonic()+1)

    def test_missing_context(self):
        with self.assertRaises(ValueError):validate_context(body())

    def test_truncated_rejected(self):
        with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'choices':[{'finish_reason':'length','message':{'content':'{}'}}]}))) as c:
            w=APIWorker(0,AUTHOR_MODEL,SafeJournal(),1,time.monotonic()+5,c)
            with self.assertRaises(Invalid):w.ask('preflight','instruction',{}, {'value':None})

    def test_403_not_retried(self):
        with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(403,text='1010'))) as c:
            with self.assertRaises(APIError) as e:request_json(c,'https://api.groq.com','key',{},time.monotonic()+5,sleep=lambda n:self.fail('retried forbidden'))
            self.assertEqual(e.exception.status,403)
