import os, json, time, unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import httpx
from adaptive import Pool, Worker, AdaptiveJournal, MODELS, RemoteError, error_for, approved
from api_transport import APIError
from simple import run
from test_simple import Fake, body

scope={'orientations':['concepts'],'languages':['fr']}
def cfg(auth=('qwen','oss20'), judge=('oss120',)):
    return {'author':{a:scope for a in auth},'judge':{a:scope for a in judge}}

def response(obj,model=None):
    return httpx.Response(200,json={'model':model,'choices':[{'finish_reason':'stop','message':{'content':json.dumps(obj)}}],'usage':{'total_tokens':10}})

class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        values={m.keyvar:'test-only' for m in MODELS.values()};values.update({'EQUIZ_FREE_ONLY_'+m.provider.upper():'1' for m in MODELS.values()});values['EQUIZ_CF_ACCOUNT_ID']='a'*32
        p=patch.dict(os.environ,values);p.start();self.addCleanup(p.stop)
    def pool(self,handler,config=None,state=None,max_calls=80):
        c=httpx.Client(transport=httpx.MockTransport(handler));self.addCleanup(c.close)
        return Pool(AdaptiveJournal(),time.monotonic()+3,c,config or cfg(),state,max_calls)
    def test_ten_preserved_with_midquiz_429(self):
        a,j=Fake(),Fake();seen=[];author_calls=0
        def handler(req):
            nonlocal author_calls
            d=json.loads(req.content);model=d['model'];text=d['messages'][1]['content'];inst,suffix=text.split('\nReturn JSON conforming to this schema:\n',1);spec,payload=suffix.split('\nDATA JSON:\n',1);fields=json.loads(spec)['properties'];payload=json.loads(payload)
            task='blind_audit' if 'reponses_correctes' in fields else 'answer_first';seen.append((model,task))
            if task!='blind_audit':
                author_calls+=1
                if model==MODELS['qwen'].model and author_calls==5:return httpx.Response(429,text='model '+model+' tokens per day',headers={'retry-after':'3600'})
            return response((j if task=='blind_audit' else a).ask(task,inst,payload,fields,0),model)
        p=self.pool(handler);r=run(body(),Worker(p,'author','fr'),Worker(p,'judge','fr'),p.journal,simulation=True)
        self.assertTrue(r['complete']);self.assertEqual(len(r['questions']),10);self.assertEqual(len(a.calls),10);self.assertEqual(len(j.calls),10)
        self.assertEqual(p.journal.summary()['events']['qwen:QUOTA_DAILY_TOKENS'],1);self.assertIn((MODELS['oss20'].model,'answer_first'),seen)
        self.assertEqual(p.journal.summary()['accepted'],10)
    def test_repair_keeps_original_independent_pair(self):
        a,j=Fake(),Fake('repair')
        def handler(req):
            d=json.loads(req.content);model=d['model'];text=d['messages'][1]['content'];inst,suffix=text.split('\nReturn JSON conforming to this schema:\n',1);spec,payload=suffix.split('\nDATA JSON:\n',1);fields=json.loads(spec)['properties'];payload=json.loads(payload)
            task='blind_audit' if 'reponses_correctes' in fields else 'repair' if 'previous' in payload else 'answer_first'
            self.assertEqual(model,MODELS['oss120' if task=='blind_audit' else 'qwen'].model)
            return response((j if task=='blind_audit' else a).ask(task,inst,payload,fields,0),model)
        p=self.pool(handler,cfg(('qwen',),('oss120',)));r=run(body(),Worker(p,'author','fr'),Worker(p,'judge','fr'),p.journal,simulation=True)
        self.assertTrue(r['complete']);self.assertEqual(r['stats']['repairs'],10);self.assertEqual(len(j.calls),20)
    def test_503_cross_provider(self):
        calls=[]
        def h(req):
            calls.append(req.url.host)
            if req.url.host=='api.groq.com':return httpx.Response(503,text='busy',headers={'retry-after':'120'})
            return response({'value':'12'},MODELS['nemotron'].model)
        p=self.pool(h,cfg(('qwen','nemotron')));w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'})
        self.assertEqual(w.ask('preflight','test',{}, {'value':None})['value'],'12');self.assertEqual(calls,['api.groq.com','openrouter.ai'])
    def test_shared_quota_does_not_rotate_within_provider(self):
        calls=[]
        def h(req):
            calls.append(req.url.host)
            if req.url.host=='api.groq.com':return httpx.Response(429,text='organization daily requests',headers={'retry-after':'3600'})
            return response({'value':'12'},MODELS['nemotron'].model)
        p=self.pool(h,cfg(('qwen','oss20','nemotron')));w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'});w.ask('preflight','test',{}, {'value':None})
        self.assertEqual(calls,['api.groq.com','openrouter.ai']);self.assertIn('groq',p.cooldowns)
    def test_alias_identity_not_independent(self):
        p=self.pool(lambda r:self.fail('must not call'),cfg(('gemma26',),('cf-gemma26',)))
        w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'})
        with self.assertRaises(APIError):w.ask('preflight','test',{}, {'value':None})
    def test_cannot_select_only_judge_as_author(self):
        p=self.pool(lambda r:self.fail('must not call'),cfg(('oss120',),('oss120',)))
        w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'})
        with self.assertRaises(APIError):w.ask('preflight','test',{}, {'value':None})
    def test_invalid_json_fallback(self):
        calls=[]
        def h(req):
            model=json.loads(req.content)['model'];calls.append(model)
            return response({'wrong':'bad'} if model==MODELS['qwen'].model else {'value':'12'},model)
        p=self.pool(h);w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'});self.assertEqual(w.ask('preflight','test',{}, {'value':None})['value'],'12');self.assertEqual(len(calls),2)
    def test_paid_or_unknown_config_rejected(self):
        with patch.dict(os.environ,{'EQUIZ_ADAPTIVE_APPROVALS':json.dumps(cfg(('openrouter/auto',)))}):
            with self.assertRaises(ValueError):approved()
    def test_router_zero_price_and_no_model_switch(self):
        def h(req):
            data=json.loads(req.content);self.assertTrue(data['model'].endswith(':free'));self.assertEqual(data['provider']['max_price'],{'prompt':0,'completion':0});self.assertTrue(data['provider']['allow_fallbacks']);self.assertNotIn('data_collection',data['provider']);return response({'value':'12'},'unexpected')
        p=self.pool(h,cfg(('nemotron',)));w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'})
        from simple import Invalid
        with self.assertRaises(Invalid):w.ask('preflight','test',{}, {'value':None})
    def test_missing_free_flag_blocks(self):
        with patch.dict(os.environ,{'EQUIZ_FREE_ONLY_GROQ':'0'}):
            p=self.pool(lambda r:self.fail('must not call'));w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'})
            with self.assertRaises(APIError):w.ask('preflight','test',{}, {'value':None})
    def test_persistent_cooldown(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)/'cooldown.json';p=self.pool(lambda r:self.fail('must not call'),state=state);p.defer(RemoteError(429,'QUOTA_UNKNOWN','groq',3600));p2=self.pool(lambda r:self.fail('must not call'),state=state)
            self.assertGreater(p2.cooldowns['groq'],time.time());w=Worker(p2,'author','fr');w.begin_candidate({'orientation':'concepts'})
            with self.assertRaises(APIError):w.ask('preflight','test',{}, {'value':None})
    def test_budget(self):
        p=self.pool(lambda r:self.fail('must not call'),max_calls=0);w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'})
        with self.assertRaises(APIError):w.ask('preflight','test',{}, {'value':None})
    def test_google_native_format(self):
        def h(req):
            self.assertEqual(req.headers['x-goog-api-key'],'test-only');self.assertNotIn('Authorization',req.headers);self.assertIn('contents',json.loads(req.content));return httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"value":"12"}'}]}}]})
        p=self.pool(h,cfg(('gemma26',)));w=Worker(p,'author','fr');w.begin_candidate({'orientation':'concepts'});self.assertEqual(w.ask('preflight','test',{}, {'value':None})['value'],'12')
    def test_router_missing_approval_not_called(self):
        p=self.pool(lambda r:self.fail('must not call'),cfg(('qwen',),('oss120',)));self.assertNotIn('nemotron',[m.alias for m in p.eligible('author','concepts','fr',set())])

if __name__=='__main__':unittest.main()
