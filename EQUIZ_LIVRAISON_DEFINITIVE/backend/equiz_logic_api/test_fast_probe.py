import unittest
import httpx
from fast_probe import probe


class ProbeTests(unittest.TestCase):
    def check(self, mode, infer=True):
        calls=[]
        def handler(request):
            calls.append(request.url.path)
            if request.url.path.endswith('/models'):
                return httpx.Response(200,json={'data':[{'id':'a'},{'id':'b'}]})
            if mode=='quota':return httpx.Response(429,headers={'Retry-After':'120'})
            route='provider/model-a' if len(calls)==2 or mode=='same' else 'provider/model-b'
            return httpx.Response(200,headers={'x-routed-via':route},json={'choices':[{'message':{'content':'4'}}]})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            return probe(client,'http://127.0.0.1:31415/v1',['a','b'],infer),calls

    def test_catalog_only(self):
        result,calls=self.check('ok',False)
        self.assertTrue(result['ok']);self.assertEqual(len(calls),1)

    def test_distinct_models(self):
        result,calls=self.check('ok')
        self.assertTrue(result['ok']);self.assertEqual(len(calls),3)

    def test_same_model_rejected(self):
        result,_=self.check('same');self.assertFalse(result['ok'])

    def test_quota_stops_probe(self):
        result,calls=self.check('quota')
        self.assertFalse(result['ok']);self.assertEqual(len(calls),2)
