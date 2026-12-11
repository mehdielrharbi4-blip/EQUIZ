import json
import tempfile
import unittest
from pathlib import Path
import httpx
from test_simple import KB, ENV, BODY, raw
from simple_quiz import execute, parse_rows, request_body

class MissingSourceTests(unittest.TestCase):
    def test_ten_questions_without_source_field(self):
        refs=[13,3,7,5,16,11,16,7,9,8]
        sources=[{'ref':i,'document':'d','item':str(i),'page':i,'text':f'Passage test {i}'} for i in range(1,19)]
        questions=[]
        for i,ref in enumerate(refs):
            q=raw(f'Question {i}');q.pop('document');q.pop('item')
            q['explanation']=f'Le passage {ref} donne la justification.'
            questions.append(q)
        diag={}
        rows=parse_rows(json.dumps({'questions':questions}),sources,'medium','single',diag)
        self.assertEqual(len(rows),10)
        self.assertEqual([r['source']['item_id'] for r in rows],[str(i) for i in refs])
        self.assertEqual(diag['source_recovered_from_text'],10)
        self.assertEqual(diag['rejected'],{})
    def test_missing_ambiguous_or_invalid_source(self):
        _,sources=request_body(KB,'easy','single',5,1)
        questions=[]
        for text in ('Justification', 'passage 1 et passage 2','passage 999'):
            q=raw();q.pop('document');q.pop('item');q['explanation']=text;questions.append(q)
        diag={}
        self.assertEqual(parse_rows(json.dumps(questions),sources,'easy','single',diag),[])
        self.assertEqual(diag['rejected'],{'source_missing_or_ambiguous':2,'source_invalid':1})
    def test_explicit_source_takes_priority_and_invalid_not_repaired(self):
        _,sources=request_body(KB,'easy','single',5,1)
        q=raw();q.pop('document');q.pop('item');q['explanation']='passage 1';q['source']=999
        self.assertEqual(parse_rows(json.dumps([q]),sources,'easy','single'),[])
    def test_capture_and_native_json(self):
        q=raw();q.pop('document');q.pop('item');q['explanation']='Le passage 1 donne la justification.'
        content=json.dumps({'questions':[q]})
        def handler(req):
            body=json.loads(req.content);self.assertEqual(body['response_format'],{'type':'json_object'});self.assertEqual(body['model'],'auto')
            return httpx.Response(200,json={'choices':[{'message':{'content':content},'finish_reason':'stop'}]})
        with tempfile.TemporaryDirectory() as tmp:
            capture=Path(tmp)/'local.private'
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                result=execute(BODY,client,ENV,private_capture=capture)
            self.assertEqual(len(result['questions']),1)
            self.assertEqual((capture/'reponse_brute.private.txt').read_text(),content)
            self.assertEqual(json.loads((capture/'sources.private.json').read_text())[0]['ref'],1)
            self.assertNotIn('dummy',(capture/'sources.private.json').read_text())
    def test_diagnostics_on_wrong_shape(self):
        _,sources=request_body(KB,'easy','single',5,1);diag={}
        self.assertEqual(parse_rows(json.dumps([{}]),sources,'easy','single',diag),[])
        self.assertEqual(diag['rejected'],{'missing_question_field':1})
if __name__=='__main__':unittest.main()
