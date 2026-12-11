"""Controller / parser regressions. Fake verdicts are NOT a scientific model benchmark."""
import json,unittest,tempfile,os,zipfile
from copy import deepcopy
from pathlib import Path
from simple import FACT,CORE,SOLVE,AUDIT,audit_defect,run,check_draft,Rejected
from engine import Journal,Invalid
from context_quality import notation_problem,source_priority
from gpu import parse_output,token_limit
from test_simple import Fake,body


def verdict(key='B'):
    return dict(analyse_options='Contrôle synthétique.',reponses_correctes=[key],explication='La propriété est donnée dans le cours.')

class OptimizeTests(unittest.TestCase):
    def test_no_author_explanation(self):
        for fields in (FACT,CORE,SOLVE):self.assertNotIn('explication',fields)
        self.assertIn('explication',AUDIT)
    def test_unique(self):self.assertIsNone(audit_defect(verdict(),'B'))
    def test_two_correct(self):
        r=verdict();r['reponses_correctes']=['A','B'];self.assertIsNotNone(audit_defect(r,'B'))
    def test_unknown_distractor(self):
        r=verdict();r['reponses_correctes']=[];self.assertIsNotNone(audit_defect(r,'B'))
    def test_none_correct(self):
        r=verdict();r['reponses_correctes']=[];self.assertIsNotNone(audit_defect(r,'B'))
    def test_key_disagreement(self):self.assertIsNotNone(audit_defect(verdict(),'A'))
    def test_no_redundant_checks(self):
        self.assertEqual(set(AUDIT),{'analyse_options','reponses_correctes','explication'})
        self.assertIsNone(audit_defect(dict(reponses_correctes=['B'],explication='Deux plus trois vaut cinq.'),'B'))
    def test_old_schema_not_accepted(self):
        with self.assertRaises(Invalid):parse_output(json.dumps(dict(correct='B',status='valid',reason='OK',explication='Yes')),AUDIT)
    def test_corrupt_latex_from_json(self):
        for raw in (r'{"question":"F^{\bot\bot}"}',r'{"question":"\frac{x}{y}"}',r'{"question":"\text{supp}"}',r'{"question":"\nabla f"}',r'{"question":"\boldsymbol R"}'):
            self.assertEqual(parse_output(raw,{'question':None})['question'],raw.split('"')[3])
    def test_valid_math_and_whitespace(self):
        for s in (r'F^{\bot\bot}',r'\frac{x}{y}',r'\overline{F}','F⊥⊥','x² ≥ 0','Première ligne\nDeuxième ligne','if x:\n\tprint(x)'):
            self.assertFalse(notation_problem(s));self.assertEqual(parse_output(json.dumps({'question':s}),{'question':None})['question'],s)
    def test_control_before_strip(self):
        with self.assertRaises(Invalid):parse_output(json.dumps({'question':'\x0bQuestion'}),{'question':None})
    def test_audit_explanation_controls(self):
        r=verdict();r['explication']='Résultat F^{\x08ot}'
        with self.assertRaises(Invalid):parse_output(json.dumps(r).replace(r'\b',r'\u0008'),AUDIT)
    def test_empty_explanation_never_published(self):
        class NoExplanation(Fake):
            def ask(self,task,inst,data,fields,temp):
                r=super().ask(task,inst,data,fields,temp)
                if task=='blind_audit':r['explication']='OK'
                return r
        with tempfile.TemporaryDirectory() as p:
            r=run(body(3),Fake(),NoExplanation(),Journal(p),simulation=True)
        self.assertFalse(r['complete']);self.assertEqual(len(r['questions']),0)
    def test_equivalent_distractor_rejected(self):
        c=dict(draft=dict(question='Quelle expression ?',contexte='',bonne_reponse='2*x',d1='x+x',d2='x+1',execution_kind='none',execution='NA'),item={},orientation='concepts',language='fr')
        with self.assertRaisesRegex(Rejected,'equivalent'):check_draft(c)
    def test_token_caps(self):
        self.assertEqual(token_limit('answer_first',FACT,{'orientation':'concepts'}),600)
        self.assertGreater(token_limit('answer_first',FACT,{'orientation':'comprehension'}),600)
        self.assertEqual(token_limit('blind_audit',AUDIT),500)
    def test_soft_source_rank(self):
        good=dict(notion='Définition',texte_source='Une phrase complète et suffisamment longue pour expliquer la propriété.')
        bad=dict(notion='Table des matières',texte_source=good['texte_source'])
        cut=dict(notion='Définition',texte_source=good['texte_source'][:-1])
        self.assertLess(source_priority(good),source_priority(bad));self.assertLess(source_priority(good),source_priority(cut))
    def test_truncated_author_output_skips_repair(self):
        class Truncated(Fake):
            def __init__(self):super().__init__();self.first=True
            def ask(self,*a):
                if self.first:self.first=False;raise Invalid('truncated model JSON')
                return super().ask(*a)
        with tempfile.TemporaryDirectory() as p:
            a=Truncated();r=run(body(12),a,Fake(),Journal(p),simulation=True)
        self.assertTrue(r['complete']);self.assertEqual(r['stats']['candidates'],11);self.assertEqual(r['stats']['abandoned'],1);self.assertEqual(r['stats'].get('repairs',0),0)
    def test_unescaped_commands_and_preserved_literals(self):
        self.assertEqual(parse_output(r'{"question":"\mu + \frac{x}{y}"}',{'question':None})['question'],r'\mu + \frac{x}{y}')
        self.assertEqual(parse_output(r'{"question":"\u03bc"}',{'question':None})['question'],'μ')
        self.assertEqual(parse_output(r'{"question":"Première ligne\nDeuxième ligne"}',{'question':None})['question'],'Première ligne\nDeuxième ligne')

if __name__=='__main__':unittest.main()
