import sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'backend/equiz_logic_api'),str(Path(__file__).resolve().parents[1]/'backend')]
import unittest,json
import httpx
from simple_quiz import execute,request_body,parse_rows
from academics.reserve_simple import select,unseen,signatures
KB={'documents':[{'doc_id':'d','items':[{'item_id':'i','page':1,'texte_source':'Une mesure est positive.'}]}]}
ENV={'EQUIZ_FREE_ONLY_FREELLMAPI':'1','EQUIZ_LOGIC_API_ALLOW_COURSE':'1','EQUIZ_FREELLMAPI_KEY':'dummy','EQUIZ_FAST_GATEWAY_URL':'http://127.0.0.1:31415/v1'}
BODY={'kb':KB,'difficulty':'easy','format':'single','count':5,'seed':1}
def raw(stem='Q',correct=None):return {'stem':stem,'choices':['a','b','c','d'],'correct':correct or ['A'],'explanation':'Justification','document':'d','item':'i'}
class Tests(unittest.TestCase):
 def test_native_auto(self):
  def handler(req):
   data=json.loads(req.content);self.assertEqual(data['model'],'auto');self.assertIn('5 QCM',data['messages'][0]['content']);return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'questions':[raw(str(i)) for i in range(5)]})}}]})
  with httpx.Client(transport=httpx.MockTransport(handler)) as c:r=execute(BODY,c,ENV)
  self.assertEqual(len(r['questions']),5)
 def test_quota502(self):
  with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(502,text='quota exhausted',headers={'Retry-After':'180'}))) as c:r=execute(BODY,c,ENV)
  self.assertEqual((r['status'],r['retry_after']),('quota',180))
 def test_http_invalid(self):
  with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'choices':[]}))) as c:r=execute(BODY,c,ENV)
  self.assertEqual(r['status'],'invalid_json')
 def test_multiple(self):
  with self.assertRaises(ValueError): request_body(KB,'hard','multiple',5,1)
  _,src=request_body(KB,'hard','single',5,1);r=parse_rows(json.dumps({'questions':[raw(correct=['A','D']),raw(correct=['A'])]}),src,'hard','single');self.assertEqual(len(r),1);self.assertEqual(r[0]['correct'],['A'])
 def test_reference(self):
  _,src=request_body(KB,'easy','single',5,1);q=raw();q['item']='invented';self.assertEqual(parse_rows(json.dumps({'questions':[q]}),src,'easy','single'),[])
 def test_reserve_reuse(self):
  _,src=request_body(KB,'easy','single',5,1);rows=parse_rows(json.dumps({'questions':[raw(str(i)) for i in range(7)]}),src,'easy','single');first=select(rows,[],5,1);second=select(rows,[q['stem'] for q in first],5,2);self.assertEqual(len(second),5);self.assertNotEqual(signatures(first),signatures(second));self.assertEqual(len(signatures(first)&signatures(second)),3);self.assertEqual(unseen(rows,[q['stem'] for q in first]),2);self.assertEqual(unseen(rows,[]),7);self.assertEqual(len(rows),7)
 def test_duplicate_within(self):
  _,src=request_body(KB,'easy','single',5,1);rows=parse_rows(json.dumps({'questions':[raw()]*5}),src,'easy','single');self.assertEqual(len(rows),5);self.assertEqual(select(rows,[],5,1),[])
 def test_shuffle_correct(self):
  _,src=request_body(KB,'easy','single',5,1);rows=parse_rows(json.dumps({'questions':[raw(correct=['A','D'])]}),src,'easy','multiple');r=select(rows,[],1,5)[0];self.assertEqual({r['choices']['ABCD'.index(k)] for k in r['correct']},{'a','d'})
 def test_label_permutation_preserves_answer_positions(self):
  _,src=request_body(KB,'easy','single',5,1);q=raw(correct=['B']);q['choices']=['D : Quatre','B. Deux','A : Un','C. Trois'];rows=parse_rows(json.dumps([q]),src,'easy','single');self.assertEqual(rows[0]['choices'],['Quatre','Deux','Un','Trois']);self.assertEqual(rows[0]['correct'],['B'])
 def test_prefixed_duplicates_rejected(self):
  _,src=request_body(KB,'easy','single',5,1);q=raw();q['choices']=['A. Oui','B. Oui','C. Non','D. Jamais'];self.assertEqual(parse_rows(json.dumps([q]),src,'easy','single'),[])
if __name__=='__main__':unittest.main()
