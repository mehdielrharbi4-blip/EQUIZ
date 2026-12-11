"""Pure reserve tests, also runnable without Django or PostgreSQL."""
import unittest
from copy import deepcopy
from .hybrid_core import record,compose,finalize
from .v42_contract import ContractError

def fixture(n=20):
    item=dict(item_id='i',page=1,chapitre_id='c',texte_source='Le cours contient la relation.',notion='Relation',orientations=['concepts','analyse'])
    kb=dict(module_id='m',documents=[dict(doc_id='d',fingerprint='f',items=[item],page_contexts={'1':item['texte_source']})])
    qs=[]
    for i in range(n):
        q=dict(question=f'Question {i}',contexte='',explication='Justification',bonne_reponse='Réponse',orientation='concepts' if i%2==0 else 'analyse',langue='fr',source_key='d::i',references=[dict(document_id='d',item_id='i',page=1,chapitre_id='c',extrait=item['texte_source'])],verification='v42_independent_resolution_and_audit',propositions=['Faux','Réponse','Autre'],index_bonne_reponse=1,validation=dict(policy='hybrid-v3.0',author=['a'],judge=['b']))
        qs.append(record(q,kb,['concepts','analyse'],'fr'))
    return kb,qs

class ReserveTests(unittest.TestCase):
    def test_partial_resume_and_balanced(self):
        kb,r=fixture()
        picked,missing,quota=compose(r[:8],kb,['concepts','analyse'],'fr')
        self.assertEqual(len(picked),8);self.assertEqual(sum(missing.values()),2)
        picked,missing,_=compose(r[:10],kb,['concepts','analyse'],'fr',quota=quota)
        self.assertEqual(sum(missing.values()),0)
        rows=finalize(picked,kb,['concepts','analyse'],'fr',[])
        self.assertEqual(len(rows),10);self.assertTrue(all('reserve_id' in q['source'] for q in rows))
    def test_successive_no_repetition(self):
        kb,r=fixture()
        p,_,_=compose(r,kb,['concepts','analyse'],'fr',seed=1)
        previous=[q['question']['question'] for q in p]
        p2,missing,_=compose(r,kb,['concepts','analyse'],'fr',previous,seed=2)
        self.assertEqual(sum(missing.values()),0)
        self.assertFalse(set(x['id'] for x in p)&set(x['id'] for x in p2))
    def test_stale_page_and_identity(self):
        kb,r=fixture()
        altered=deepcopy(kb);altered['documents'][0]['page_contexts']['1']+=' updated'
        self.assertEqual(len(compose(r,altered,['concepts','analyse'],'fr')[0]),0)
        q=deepcopy(r[0]['question']);q['validation']['judge']=['a']
        with self.assertRaises(ContractError):record(q,kb,['concepts','analyse'],'fr')
    def test_wrong_language_or_module(self):
        kb,r=fixture();self.assertEqual(len(compose(r,kb,['concepts','analyse'],'ar')[0]),0)
        other=deepcopy(kb);other['module_id']='other'
        self.assertEqual(len(compose(r,other,['concepts','analyse'],'fr')[0]),0)
    def test_tampered_reference(self):
        kb,r=fixture();q=deepcopy(r[0]['question']);q['references'][0]['extrait']='fabricated'
        with self.assertRaises(ContractError):record(q,kb,['concepts','analyse'],'fr')
    def test_incomplete_never_issued(self):
        kb,r=fixture()
        with self.assertRaises(ContractError):finalize(r[:8],kb,['concepts','analyse'],'fr',[])
