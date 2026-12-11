import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from adaptive import MODELS, DEFAULT, Pool, AdaptiveJournal, allowed_provider
from qualify_priority import free_ids,run
import time
class CatalogTests(unittest.TestCase):
    def test_defaults_unchanged(self):
        self.assertEqual(set(DEFAULT['author']),{'qwen'});self.assertEqual(set(DEFAULT['judge']),{'oss120'})
    def test_registry(self):
        self.assertEqual(len(MODELS),21);self.assertTrue(MODELS['router-deepseek-r1'].model.endswith(':free'));self.assertEqual(MODELS['nim-deepseek-pro'].provider,'nvidia')
    def test_free_catalog(self):
        self.assertEqual(free_ids([{'id':'a:free','pricing':{'prompt':'0','completion':'0'}},{'id':'b:free','pricing':{'prompt':'0','completion':'1'}},{'id':'c','pricing':{'prompt':'0','completion':'0'}},{'id':'d:free','pricing':{'prompt':'0'}}]),{'a:free'})
    def test_missing_flags(self):
        with patch.dict(os.environ,{},clear=True):self.assertFalse(allowed_provider(MODELS['nim-deepseek-pro']))
    def test_budget_and_router_unavailable(self):
        plan=[('router-deepseek-r1','judge','calcul','fr'),('oss20','author','concepts','fr'),('oss120','judge','calcul','fr')];calls=[]
        def q(*args):calls.append(args);return {'status':'CHECKS_OK_REVIEW_REQUIRED'}
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'EQUIZ_FREE_ONLY_GROQ':'1','EQUIZ_GROQ_API_KEY':'fake','EQUIZ_FREE_ONLY_ROUTER':'1','EQUIZ_OPENROUTER_API_KEY':'fake'},clear=True):
            r=run(plan,1,1,Path(d)/'r.json',q,lambda:set());self.assertEqual(len(calls),1);self.assertEqual(r[0]['status'],'SKIPPED_FREE_CATALOG_UNCONFIRMED');self.assertEqual(r[-1]['status'],'SKIPPED_BUDGET')
    def test_quota_blocks_provider(self):
        plan=[('oss20','author','concepts','fr'),('oss120','judge','calcul','fr')]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'EQUIZ_FREE_ONLY_GROQ':'1','EQUIZ_GROQ_API_KEY':'fake'},clear=True):
            r=run(plan,2,2,Path(d)/'r.json',lambda *a:{'status':'API_ERROR','http':429},lambda:set());self.assertEqual(r[1]['status'],'SKIPPED_PROVIDER_BLOCKED')
if __name__=='__main__':unittest.main()
