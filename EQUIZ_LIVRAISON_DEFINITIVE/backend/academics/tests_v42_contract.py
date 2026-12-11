import copy
import unittest
from types import SimpleNamespace
from .v42_contract import snapshot, convert, ContractError, digest, has_ready_knowledge

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.text='A source relation taught in the course.'
        self.doc=SimpleNamespace(pk='d',pages=[self.text],chapitre_id='c',empreinte='hash')
        self.payload={'d':{'version':'course-knowledge-4','items':[{'id':'i','page':1,'start':0,'end':len(self.text),'title':'Relation','kind':'relation','evidence':self.text}]}}
        self.kb,self.selected=self.build()
        self.q={'question':'Question','contexte':'','explication':'Justification','bonne_reponse':'Answer','orientation':'concepts','langue':'fr','source_key':'d::i','references':[{'document_id':'d','item_id':'i','page':1,'chapitre_id':'c','extrait':self.text}],'verification':'v42_independent_resolution_and_audit','propositions':['Wrong A','Answer','Wrong B'],'index_bonne_reponse':1}
        self.result={'complete':True,'simulation':False,'status':'success','option_count':3,'questions':[dict(self.q,question=f'Question {n}') for n in range(10)]}
    def build(self): return snapshot([self.doc],self.payload,'m',['knowledge','analysis'],['knowledge'],'course-knowledge-4')
    def check(self): return convert(self.result,self.kb,self.selected,'fr')
    def test_valid_and_key(self):
        r=self.check();self.assertEqual(len(r),10);self.assertEqual(r[0]['correct'],['B']);self.assertEqual(r[0]['explanations'],['-','Justification','-']);self.assertEqual(r[0]['source']['excerpt'],self.text)
    def test_simulation_rejected(self):
        self.result['simulation']=True
        with self.assertRaises(ContractError): self.check()
    def test_incomplete_rejected(self):
        self.result['questions'].pop()
        with self.assertRaises(ContractError): self.check()
    def test_four_options_rejected(self):
        self.result['questions'][0]['propositions']=['Wrong A','Answer','Wrong B','Wrong C']
        with self.assertRaises(ContractError): self.check()
    def test_wrong_index(self):
        self.result['questions'][0]['index_bonne_reponse']=0
        with self.assertRaises(ContractError): self.check()
    def test_duplicates(self):
        self.result['questions'][0]['question']='Question 1'
        with self.assertRaises(ContractError): self.check()
    def test_history(self):
        with self.assertRaises(ContractError): convert(self.result,self.kb,self.selected,'fr',['Question 1'])
    def test_tampered_source(self):
        self.result['questions'][0]['references']=[dict(self.q['references'][0],extrait='fabricated')]
        with self.assertRaises(ContractError): self.check()
    def test_tampered_knowledge(self):
        self.payload['d']['items'][0]['evidence']='wrong'
        with self.assertRaises(ContractError): self.build()
    def test_not_ready(self):
        self.payload={}
        with self.assertRaises(ContractError): self.build()
    def test_unsupported_orientation(self):
        with self.assertRaises(ContractError): snapshot([self.doc],self.payload,'m',['grammar'],['grammar'],'course-knowledge-4')
    def test_source_digest(self):
        current=copy.deepcopy(self.kb);current['documents'][0]['fingerprint']='new'
        self.assertNotEqual(digest(current),digest(self.kb))
    def test_ready_payload_requires_items_and_version(self):
        self.assertTrue(has_ready_knowledge(self.payload['d'],'course-knowledge-4'))
        for payload in (None, {}, {'version':'course-knowledge-4','items':[]}, {'version':'old','items':[{}]}):
            self.assertFalse(has_ready_knowledge(payload,'course-knowledge-4'))
    def test_mixed_documents_cannot_skip_missing_payload(self):
        other=SimpleNamespace(pk='other',pages=[self.text],chapitre_id='c',empreinte='hash2')
        with self.assertRaises(ContractError):
            snapshot([self.doc,other],self.payload,'m',['knowledge'],['knowledge'],'course-knowledge-4')
    def test_context_visible(self):
        self.result['questions'][0]['contexte']='Visible excerpt'
        self.assertTrue(self.check()[0]['stem'].startswith('Visible excerpt\n\n'))

    def test_context_exact_and_hashed(self):
        self.assertEqual(self.kb['documents'][0]['page_contexts'], {'1':self.text})
        changed=copy.deepcopy(self.kb)
        changed['documents'][0]['page_contexts']['1']+=' changed'
        self.assertNotEqual(digest(changed),digest(self.kb))

    def test_index_d_rejected(self):
        self.result['questions'][0]['index_bonne_reponse']=3
        with self.assertRaises(ContractError): self.check()

    def test_duplicate_options_rejected(self):
        self.result['questions'][0]['propositions']=['Answer','Answer','Wrong B']
        with self.assertRaises(ContractError): self.check()

    def test_old_engine_result_rejected(self):
        self.result['option_count']=4
        with self.assertRaises(ContractError): self.check()
