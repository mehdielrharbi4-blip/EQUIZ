import json, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fast_local_trial import trial, load_state, save_state, initial_state, local_lock, accepted_rows
from combined_engine import make_plan


def fixture():
    text='Une mesure de probabilité attribue la masse totale un à son espace.'
    bad='Formule illisible \x10 tronquée.'
    items=[dict(item_id='i',page=1,chapitre_id='c',texte_source=text,notion='Probabilité'),dict(item_id='j',page=2,chapitre_id='c',texte_source=bad,notion='Formule')]
    kb=dict(provenance='equiz-course-knowledge',module_id='m',documents=[dict(doc_id='d',module_id='m',fingerprint='f',items=items,page_contexts={'1':text,'2':bad})])
    body=dict(kb=kb,selected=[],language='fr',seed=42,history=[])
    q=dict(question='Quelle est la masse totale ?',contexte='',bonne_reponse='1',explication='La masse totale vaut un.',propositions=['0','1','2'],index_bonne_reponse=1,langue='fr',source_key='d::i',verification='direct_single_model_local_checks',references=[dict(document_id='d',item_id='i',page=1,chapitre_id='c',extrait=text)],fast_review=dict(approved=True,author_route='a/model-a',judge_route='b/model-b'))
    return body,q

class TrialTests(unittest.TestCase):
    def test_offline_never_calls_provider(self):
        body,_=fixture()
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'course.json';f.write_text(json.dumps(body))
            with patch('fast_local_trial.execute') as execute:
                report=trial(SimpleNamespace(benchmark=f,live=False))
                execute.assert_not_called()
            self.assertEqual(report['source_items'],2)
            self.assertEqual(report['notation_flagged'],1)
            self.assertFalse(report['science_qualified'])
    def test_flagged_passage_never_planned_in_fast(self):
        body,_=fixture();body.update(_count=2,_strict_history=True)
        slots,pool=make_plan(body)
        self.assertEqual(len(pool),1)
        self.assertTrue(all(s.item['item_id']=='i' for s in slots))
    def test_dedup_and_independent_review(self):
        body,q=fixture();kb=body['kb']
        self.assertEqual(accepted_rows(kb,[],[q,q]),[q])
        self.assertEqual(accepted_rows(kb,[q],[q]),[])
        q['fast_review']['judge_route']='b/model-a'
        self.assertEqual(accepted_rows(kb,[],[q]),[])
    def test_state_is_bound_to_benchmark_and_lock_is_exclusive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json';save_state(p,initial_state('hash'))
            self.assertEqual(load_state(p,'hash')['questions'],[])
            with self.assertRaises(ValueError):load_state(p,'other')
            lock=Path(d)/'trial.lock'
            with local_lock(lock):
                with self.assertRaises(ValueError):
                    with local_lock(lock):pass
            self.assertFalse(lock.exists())
