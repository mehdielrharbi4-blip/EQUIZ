import json
import unittest
import httpx
from test_simple import KB, ENV, BODY, raw
from simple_quiz import execute, request_body, parse_rows

class WireTests(unittest.TestCase):
    def response(self, message, finish='stop'):
        with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200,json={'choices':[{'message':message,'finish_reason':finish}]}))) as client:
            return execute(BODY,client,ENV)
    def data(self):
        q=raw();q.pop('document');q.pop('item');q['source']=1
        return q
    def test_number_reference(self):
        result=self.response({'content':json.dumps({'questions':[self.data()]})})
        self.assertEqual(result['status'],'partial_output')
        self.assertEqual(result['questions'][0]['source']['item_id'],'i')
    def test_fence_with_preamble(self):
        result=self.response({'content':'Voici le résultat.\n```json\n'+json.dumps([self.data()])+'\n```'})
        self.assertEqual(len(result['questions']),1)
    def test_think_and_array(self):
        result=self.response({'content':'<think>private</think>'+json.dumps([self.data()])})
        self.assertEqual(len(result['questions']),1)
    def test_content_blocks(self):
        result=self.response({'content':[{'type':'text','text':json.dumps([self.data()])}]})
        self.assertEqual(len(result['questions']),1)
    def test_truncated(self):
        result=self.response({'content':'{"questions":[','reasoning_content':'private'},'length')
        self.assertEqual(result['status'],'truncated_output')
        self.assertEqual(result['diagnostics']['error'],'json_syntax')
        self.assertTrue(result['diagnostics']['reasoning_present'])
        self.assertNotIn('private',json.dumps(result))
    def test_empty_content(self):
        result=self.response({'content':None,'reasoning_content':'private'})
        self.assertEqual(result['diagnostics']['error'],'empty_content')
        self.assertNotIn('private',json.dumps(result))
    def test_invalid_source(self):
        q=self.data();q['source']=999
        self.assertEqual(self.response({'content':json.dumps([q])})['status'],'invalid_output')
    def test_no_malformed_repair(self):
        result=self.response({'content':'{"questions": [not json]}'})
        self.assertEqual(result['status'],'invalid_json')
        self.assertFalse(result['questions'])
    def test_prompt_is_compact(self):
        body,sources=request_body(KB,'medium','single',10,1)
        self.assertEqual(body['model'],'auto')
        self.assertIn('"correct":["A"]',body['messages'][0]['content'])
        self.assertEqual(set(json.loads(body['messages'][1]['content'])[0]),{'ref','text'})

if __name__=='__main__': unittest.main()
