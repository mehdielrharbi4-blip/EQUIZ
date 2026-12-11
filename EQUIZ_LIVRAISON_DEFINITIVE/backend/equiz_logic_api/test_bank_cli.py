import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import httpx
from bank_cli import PrivateGateway,Client,execute
from combined_engine import Gateway,GatewayFailure,Slot
from adaptive import AdaptiveJournal

class ReviewClient:
    def __init__(self, verdict=None, route='second/model-b'):
        self.last_route='first/model-a';self.route=route;self.reviews={};self.tasks=[]
        self.verdict=verdict or dict(slot=0,true_options=[1],supported=True,explanation_correct=True)
    def review(self,tasks):
        self.tasks.append(tasks);self.last_route=self.route
        return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'verdicts':[self.verdict]})}}]})

class Tests(unittest.TestCase):
    def setup_gateway(self,**kwargs):
        shuffle=patch('bank_cli.secrets.randbelow',return_value=1)
        shuffle.start();self.addCleanup(shuffle.stop)
        client=ReviewClient(**kwargs)
        row=dict(slot=0,question='Quelle propriété ?',contexte='',bonne_reponse='vrai',d1='faux A',d2='faux B',explication='Explication secrète de l’auteur')
        slot=SimpleNamespace(number=0,item={'texte_source':'Passage original exact.'})
        return client,PrivateGateway(client,AdaptiveJournal()),row,slot

    def test_blind_resolution_precedes_explanation_check(self):
        client,gateway,row,slot=self.setup_gateway()
        with patch.object(Gateway,'ask',return_value=({0:row},'')):
            result,_=gateway.ask([slot],'fr',[])
        self.assertEqual(result,{0:row})
        self.assertNotIn('explanation',client.tasks[0][0])
        self.assertNotIn('bonne_reponse',client.tasks[0][0])
        self.assertIn('explanation',client.tasks[1][0])
        self.assertTrue(client.reviews[0]['approved'])

    def test_same_model_on_another_provider_is_not_independent(self):
        client,gateway,row,slot=self.setup_gateway(route='other-provider/model-a')
        with patch.object(Gateway,'ask',return_value=({0:row},'')):
            result,_=gateway.ask([slot],'fr',[])
        self.assertFalse(result)

    def test_multiple_true_options_or_unsupported_answer_are_rejected(self):
        for changes in ({'true_options':[0,1]},{'supported':False},{'explanation_correct':False}):
            verdict=dict(slot=0,true_options=[1],supported=True,explanation_correct=True,**{})
            verdict.update(changes)
            client,gateway,row,slot=self.setup_gateway(verdict=verdict)
            with patch.object(Gateway,'ask',return_value=({0:row},'')):
                result,_=gateway.ask([slot],'fr',[])
            self.assertFalse(result)

    def test_server_resolves_evidence_id_without_rewriting_source(self):
        original='Une source originale : \\int et hypothèses exactes.'
        client=Mock()
        client.post.return_value=httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'questions':[{'slot':2,'evidence':'2'}]})},'finish_reason':'stop'}]})
        slot=Slot(2,0,item={'texte_source':original},limit=len(original))
        rows,_=Gateway(client,AdaptiveJournal()).ask([slot],'fr',[])
        self.assertEqual(rows[2]['evidence'],original)
        request=client.post.call_args.kwargs['json']
        self.assertEqual(json.loads(request['messages'][1]['content'])['tasks'][0]['evidence_id'],'2')

    def test_private_course_cannot_be_sent_to_arbitrary_host(self):
        with patch.dict('os.environ',{'EQUIZ_FAST_GATEWAY_URL':'https://unapproved.example/v1'}):
            with self.assertRaisesRegex(GatewayFailure,'private_gateway_required'):Client()

    def test_french_only_before_any_inference(self):
        with patch('bank_cli.validate_context'),patch('bank_cli.Client') as client:
            with self.assertRaisesRegex(GatewayFailure,'french_only'):execute({'language':'en'})
            client.assert_not_called()

    def test_size_failure_preserves_request_reduction_without_review(self):
        client,gateway,row,slot=self.setup_gateway()
        with patch.object(Gateway,'ask',return_value=({},'reduce_request')):
            rows,reason=gateway.ask([slot],'fr',[])
        self.assertEqual(rows,{})
        self.assertEqual(reason,'reduce_request')
        self.assertEqual(client.tasks,[])

if __name__=='__main__':unittest.main()
