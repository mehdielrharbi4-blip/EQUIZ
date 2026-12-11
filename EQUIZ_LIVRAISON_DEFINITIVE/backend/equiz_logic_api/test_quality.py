import json,os,unittest
from pathlib import Path
from copy import deepcopy
from context_quality import attach_pages,enrich_pools,language_problem,AUTHOR_RULES,AUDIT_RULES
from simple import data,check_draft,Rejected
from test_simple import body
from engine import plan
from benchmark import load_export

class Quality(unittest.TestCase):
    def test_context_is_document_and_page_scoped(self):
        b=body(12);d=b['kb']['documents'][0];d['items'][1]['page']=1
        d2=deepcopy(d);d2['doc_id']='other';d2['items'][0]['texte_source']='OTHER DOCUMENT CONTENT'
        b['kb']['documents'].append(d2)
        _,p,_=plan(b['kb'],b['selected'],b['selected'],10,1);enrich_pools(b['kb'],p)
        i=next(x for x in p['concepts'] if x['key']=='d::0')
        self.assertIn(d['items'][1]['texte_source'],i['course_context']);self.assertNotIn('OTHER DOCUMENT CONTENT',i['course_context'])
    def test_wrong_page_context_never_used(self):
        b=body();d=b['kb']['documents'][0];d['page_contexts']={'1':'unrelated text'}
        _,p,_=plan(b['kb'],b['selected'],b['selected'],10,1);enrich_pools(b['kb'],p)
        i=next(x for x in p['concepts'] if x['key']=='d::0');self.assertEqual(i['course_context'],i['texte_source'])
    def test_language_regressions(self):
        self.assertTrue(language_problem('Which of the following is true?', 'fr',True))
        self.assertTrue(language_problem('这是一个解释。','fr'))
        self.assertFalse(language_problem('Quelle est la condition sur p ?', 'fr',True))
        self.assertFalse(language_problem('ما الشرط اللازم؟', 'ar',True))
        self.assertFalse(language_problem('Quelle est la valeur de π ?', 'fr',True))
    def test_hypotheses_and_autonomy_explicit(self):
        self.assertIn('necessary hypotheses',AUTHOR_RULES);self.assertIn('missing essential assumptions',AUDIT_RULES);self.assertIn('each of the three choices',AUDIT_RULES)
    def test_real_previous_failures_context(self):
        f=os.environ.get('EQUIZ_TEST_EXPORT')
        if not f:self.skipTest('real export not supplied')
        kb,s=load_export(f,['concepts']);_,p,_=plan(kb,s,s,10,1);enrich_pools(kb,p)
        # Known failing source IDs are regression fixtures ONLY, never generation rules.
        raw=json.loads(Path(f).read_text());pages=raw['extracted_pages']
        ids=['e75e81ccac98e9ac7540e213','dff475683beb26483fc38e67','b7b53a363e18431f14a5af2f','ad908d2772fb5b6d211f59a3']
        for id in ids:
            i=next(x for x in p['concepts'] if x['item_id']==id)
            self.assertEqual(i['course_context'],pages[i['page']-1]);self.assertIn(i['texte_source'],i['course_context']);self.assertGreater(len(i['course_context']),len(i['texte_source']))
            self.assertEqual(data(dict(item=i,orientation='concepts'),'fr')['source'],i['texte_source'])
    def test_export_identity(self):
        f=os.environ.get('EQUIZ_TEST_EXPORT')
        if not f:self.skipTest('real export not supplied')
        raw=json.loads(Path(f).read_text());kb,_=load_export(f,['concepts']);raw['fingerprint']='not-the-original'
        with self.assertRaises(ValueError):attach_pages(kb,raw)
    def test_non_french_draft_rejected(self):
        d=dict(question='Which of the following is true?',contexte='',bonne_reponse='A',d1='B',d2='C',explication='Explication.',execution_kind='none',execution='NA')
        with self.assertRaisesRegex(Rejected,'wrong language'):check_draft(dict(draft=d,item={},orientation='concepts',language='fr'))
    def test_english_question_french_explanation_not_claimed_valid(self):
        # Language heuristic only catches high-confidence cases, not all translations.
        self.assertTrue(language_problem('Quelle est la condition ?', 'en',True))

if __name__=='__main__':unittest.main()
