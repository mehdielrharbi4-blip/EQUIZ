import unittest,tempfile,copy,threading
from pathlib import Path
from simple import run,CORE,FACT,SOLVE,DRAFT,AUDIT,visible
from engine import Journal,WorkerFailure
from contract3 import convert,ContractError

def body(n=12,selected=None):
    selected=selected or ['concepts']; items=[dict(item_id=str(i),page=i+1,chapitre_id='c',texte_source=f'La propriété P{i} correspond à la valeur {100+i}. Ceci est une source de test synthétique.',notion=f'Propriété P{i}',orientations=selected) for i in range(n)]
    return dict(kb=dict(provenance='equiz-course-knowledge',module_id='m',documents=[dict(doc_id='d',module_id='m',allowed_orientations=selected,items=items)]),selected=selected,language='fr',seed=1)
class Fake:
    def __init__(self,mode='good'):
        self.mode=mode;self.calls=[];self.lock=threading.Lock();self.attempts={}
    def ask(self,task,inst,data,fields,temp):
        with self.lock:self.calls.append((task,data.copy()))
        name=data.get('notion','');val=str(100+int(name.split('P')[-1]))
        if task=='blind_audit':
            self.assert_blind(data)
            with self.lock:
                n=self.attempts.get(name,0);self.attempts[name]=n+1
            if self.mode=='dead':raise WorkerFailure('timeout')
            if self.mode=='bad' or self.mode=='repair' and n==0:return dict(analyse_options='Contrôle synthétique A/B/C.',reponses_correctes=[],explication='synthetic rejection')
            k=next(k for k,v in data['options'].items() if v==val)
            return dict(analyse_options='Contrôle synthétique A/B/C.',reponses_correctes=[k],explication=f'Le cours donne {val}.')
        draft=dict(question=f'Quelle est la valeur de {name} ?',contexte='')
        if task=='question_first':return draft
        obj=dict(draft,bonne_reponse=val,d1=str(int(val)+1),d2=str(int(val)+2),explication='La propriété indique la valeur.',execution_kind='none',execution='NA')
        if task=='repair':
            obj.update(d1=str(int(val)+3),d2=str(int(val)+4))
        return {k:obj[k] for k in fields}
    def assert_blind(self,d):
        assert not {'bonne_reponse','explication','index_bonne_reponse','execution','previous'}&set(d)
class Tests(unittest.TestCase):
    def execute(self,b,mode='good'):
        a,z=Fake(),Fake(mode)
        with tempfile.TemporaryDirectory() as p:r=run(b,a,z,Journal(p),simulation=True)
        return r,a,z
    def test_ten_and_exact_references(self):
        b=body();r,a,z=self.execute(b);self.assertTrue(r['complete']);self.assertEqual(len(r['questions']),10)
        # Unit test of wire shape only; simulations can never cross the real boundary.
        with self.assertRaises(ContractError):convert(r,b['kb'],b['selected'],'fr')
        self.assertEqual(len(convert(dict(r,simulation=False),b['kb'],b['selected'],'fr')),10)
        self.assertTrue(all(len(q['propositions'])==3 for q in r['questions']));self.assertEqual(r['option_count'],3);self.assertEqual(len(z.calls),10);self.assertEqual(len(a.calls),10)
    def test_single_correction_and_second_audit(self):
        r,a,z=self.execute(body(),'repair');self.assertTrue(r['complete']);self.assertEqual(r['stats']['repairs'],10);self.assertEqual(len(z.calls),20)
        self.assertEqual(sum(t=='repair' for t,_ in a.calls),10)
    def test_all_reject_no_infinite_loop(self):
        r,a,z=self.execute(body(4),'bad');self.assertFalse(r['complete']);self.assertEqual(r['stats']['repairs'],4);self.assertEqual(r['stats']['abandoned'],4);self.assertEqual(len(z.calls),8)
    def test_worker_timeout(self):
        r,a,z=self.execute(body(),'dead');self.assertFalse(r['complete']);self.assertIn('timeout',r['stats']['stop'])
    def test_mixed_quota_and_question_first(self):
        r,a,z=self.execute(body(20,['concepts','analyse']));self.assertTrue(r['complete']);self.assertEqual(r['stats']['counts'],{'concepts':5,'analyse':5});self.assertEqual(sum(t=='solve' for t,_ in a.calls),5)
        for t,d in a.calls:
            if t=='solve':self.assertNotIn('bonne_reponse',d)
    def test_history(self):
        b=body(24);r,_,_=self.execute(b);b['history']=r['questions'];r2,_,_=self.execute(b);self.assertTrue(r2['complete']);self.assertFalse({q['source_key'] for q in r['questions']}&{q['source_key'] for q in r2['questions']})
    def test_unsupported(self):
        b=body();b['selected']=['algo']
        with self.assertRaises(ValueError):self.execute(b)
    def test_real_export_if_supplied(self):
        import os
        from benchmark import load_export
        p=os.environ.get('EQUIZ_TEST_EXPORT')
        if not p:self.skipTest('real export not supplied')
        kb,s=load_export(p,['concepts']);self.assertEqual(sum(len(d['items']) for d in kb['documents']),591);self.assertEqual(s,['concepts'])
if __name__=='__main__':unittest.main()
