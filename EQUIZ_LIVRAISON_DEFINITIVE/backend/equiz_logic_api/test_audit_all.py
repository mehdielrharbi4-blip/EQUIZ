import json,unittest,tempfile
from simple import AUDIT,audit_defect,run
from gpu import schema,parse_output
from engine import Invalid,Journal
from test_simple import Fake,body

class AllAnswers(unittest.TestCase):
    def test_schema_array(self):
        s=schema(AUDIT);self.assertEqual(s['properties']['reponses_correctes']['type'],'array')
        self.assertEqual(s['properties']['reponses_correctes']['items']['enum'],['A','B','C'])
        self.assertEqual(list(s['properties']),['analyse_options','reponses_correctes','explication'])
    def test_empty_list_valid_format_but_rejected(self):
        r=parse_output(json.dumps({'analyse_options':'Contrôle synthétique.','explication':'Énoncé incomplet.','reponses_correctes':[]}),AUDIT)
        self.assertIsNotNone(audit_defect(r,'A'))
    def test_all_valid_keys_order_independent(self):
        for keys in (['B','A'],['A','B'],['A','B','C']):
            r=parse_output(json.dumps({'analyse_options':'Contrôle synthétique.','explication':'Plusieurs réponses vraies.','reponses_correctes':keys}),AUDIT)
            self.assertIn('multiple',audit_defect(r,'A'))
    def test_invalid_array(self):
        for keys in ('A',['A','A'],['D'],[1],[{}],None):
            with self.subTest(keys=keys),self.assertRaises(Invalid):
                parse_output(json.dumps({'analyse_options':'Contrôle synthétique.','explication':'Explication.','reponses_correctes':keys}),AUDIT)
    def test_legacy_single_letter_rejected(self):
        with self.assertRaises(Invalid):parse_output('{"answer":"B","explication":"Correct."}',AUDIT)
    def test_single_matching_key(self):
        for key in 'ABC':
            r=parse_output(json.dumps({'analyse_options':'Contrôle synthétique.','explication':'Explication.','reponses_correctes':[key]}),AUDIT)
            self.assertIsNone(audit_defect(r,key))
    def test_integrability_replay(self):
        # Expected corrected list based on human audit of SIMPLE 3 candidate 5.
        # NOT a new inference from Gemma. Its historical single-letter output was wrong.
        r={'explication':'Les conditions B et C sont mathématiquement équivalentes.', 'reponses_correctes':['B','C']}
        self.assertIn('multiple',audit_defect(r,'B'))
    def test_one_repair_for_multiple_and_new_candidate(self):
        class TwoFirst(Fake):
            def ask(self,task,inst,data,fields,temp):
                result=super().ask(task,inst,data,fields,temp)
                if task=='blind_audit' and data['notion']=='Propriété P0':
                    result['reponses_correctes']=['A','B']
                return result
        # force P0 to be the first selected source, using a history count on the others
        b=body(11)
        b['history']=[dict(source_key='d::'+str(i),question='Historique '+str(i),contexte='',orientation='concepts') for i in range(1,11)]
        with tempfile.TemporaryDirectory() as p:
            r=run(b,Fake(),TwoFirst(),Journal(p),simulation=True)
        self.assertTrue(r['complete']);self.assertEqual(r['stats']['repairs'],1);self.assertEqual(r['stats']['abandoned'],1)
        self.assertEqual(r['stats']['candidates'],11)
        self.assertNotIn('d::0',{q['source_key'] for q in r['questions']})
if __name__=='__main__':unittest.main()
