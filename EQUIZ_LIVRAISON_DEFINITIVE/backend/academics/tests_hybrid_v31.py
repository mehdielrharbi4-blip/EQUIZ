"""Pure tests runnable without API credentials or Django settings."""
import threading,time,unittest
from collections import Counter
from copy import deepcopy
from .hybrid_scheduler import Priority,Rotation,LIMIT,bank_config
from .hybrid_core import compose,finalize,shuffle_answers,open_sources
from .tests_hybrid_core import fixture

class SchedulingTests(unittest.TestCase):
    def test_round_robin_and_new_document(self):
        r=Rotation();r.update([('d','c','fr'),('d','a','fr')]);a=r.next(0);b=r.next(0)
        self.assertNotEqual(a,b);self.assertEqual(a,r.next(0));r.update([a,b,('e','a','fr')]);self.assertIn(('e','a','fr'),[r.next(0) for _ in range(3)])
    def test_failure_backs_off_and_other_scope_continues(self):
        r=Rotation();r.update(['a','b']);r.outcome('a',False,0)
        self.assertEqual([r.next(1) for _ in range(3)],['b']*3);self.assertEqual(r.next(30),'a')
        r.outcome('a',False,30);self.assertGreater(r.delays['a'],60)
        r.outcome('a',True,90);self.assertNotIn('a',r.delays)
    def test_remove_archived_scope(self):
        r=Rotation();r.update(['a','b']);r.outcome('a',False,0);r.update(['b']);self.assertEqual(list(r.queue),['b']);self.assertNotIn('a',r.delays)
    def test_priority_while_bank_running(self):
        p=Priority();entered=threading.Event();done=threading.Event()
        def student():
            with p.student():entered.set();done.wait(2)
        with p.bank() as ok:
            self.assertTrue(ok);t=threading.Thread(target=student);t.start()
            end=time.monotonic()+1
            while not p.urgent() and time.monotonic()<end:time.sleep(.001)
            self.assertTrue(p.urgent());self.assertFalse(entered.is_set())
        self.assertTrue(entered.wait(1))
        with p.bank() as ok:self.assertFalse(ok)
        done.set();t.join(1)
        with p.bank() as ok:self.assertTrue(ok)
    def test_exception_releases_slot(self):
        p=Priority()
        with self.assertRaises(RuntimeError):
            with p.student():raise RuntimeError()
        with p.bank() as ok:self.assertTrue(ok)
    def test_keep_groq_for_students_and_analysis(self):
        cfg={'author':{'qwen':{},'gemma26':{},'router-nano':{}},'judge':{'oss120':{},'nemotron':{}}}
        self.assertEqual(set(bank_config(cfg)['author']),{'gemma26','router-nano'});self.assertEqual(set(bank_config(cfg)['judge']),{'nemotron'});self.assertIn('qwen',cfg['author'])

class SuccessiveTests(unittest.TestCase):
    def test_six_quizzes_then_repeat(self):
        kb,rows=fixture(60);seen=[]
        for n in range(6):
            chosen,missing,_=compose(rows,kb,['concepts','analyse'],'fr',seen,n)
            self.assertEqual(sum(missing.values()),0)
            self.assertFalse(set(seen)&{r['question']['question'] for r in chosen})
            seen=[r['question']['question'] for r in chosen]+seen
        self.assertEqual(len(set(seen)),60)
        chosen,missing,_=compose(rows,kb,['concepts','analyse'],'fr',seen,6,reuse=True)
        self.assertEqual(sum(missing.values()),0);self.assertEqual({r['question']['question'] for r in chosen},set(seen[-10:]))
    def test_partial_novel_preferred_to_old(self):
        kb,rows=fixture(14);previous=[r['question']['question'] for r in rows[:10]]
        chosen,missing,_=compose(rows,kb,['concepts','analyse'],'fr',previous,reuse=True)
        self.assertEqual(sum(missing.values()),0);self.assertTrue(set(r['id'] for r in rows[10:])<=set(r['id'] for r in chosen))
    def test_repeated_choices_remain_correct(self):
        kb,rows=fixture(10);converted=finalize(rows,kb,['concepts','analyse'],'fr',[]);original=deepcopy(converted)
        positions=set()
        for seed in range(10):
            shuffled=shuffle_answers(converted,seed)
            for row in shuffled:
                i='ABC'.index(row['correct'][0]);positions.add(i);self.assertEqual(row['choices'][i],'Réponse');self.assertEqual(row['explanations'][i],'Justification');self.assertTrue(all(x=='-' for j,x in enumerate(row['explanations']) if j!=i))
        self.assertEqual(positions,{0,1,2});self.assertEqual(converted,original)
    def test_full_orientation_excluded_from_inference(self):
        kb,_=fixture();filtered,orient=open_sources(kb,['concepts','analyse'],{('d','concepts'):LIMIT})
        self.assertEqual(orient,['analyse']);self.assertEqual(filtered['documents'][0]['items'][0]['orientations'],['analyse']);self.assertEqual(kb['documents'][0]['items'][0]['orientations'],['concepts','analyse'])
    def test_all_full_no_calls_required(self):
        kb,_=fixture();filtered,orient=open_sources(kb,['concepts','analyse'],{('d','concepts'):60,('d','analyse'):60});self.assertEqual(filtered['documents'],[]);self.assertEqual(orient,[])
    def test_duplicate_stem_not_reissued_inside_quiz(self):
        kb,rows=fixture(10);chosen,missing,_=compose(rows+rows,kb,['concepts','analyse'],'fr',reuse=True)
        self.assertEqual(len({r['question']['question'] for r in chosen}),10);self.assertEqual(sum(missing.values()),0)


class GatewayTests(unittest.TestCase):
    """DB and model transport simulated; no actual records or API calls."""
    @classmethod
    def setUpClass(cls):
        import importlib,sys,types
        from unittest.mock import MagicMock,patch
        try:import django.db
        except ModuleNotFoundError:
            # Standalone CPU environment; actual local project has Django installed.
            django=types.ModuleType('django');db=types.ModuleType('django.db')
            db.connection=MagicMock();db.transaction=MagicMock();db.close_old_connections=MagicMock()
            db.DatabaseError=type('DatabaseError',(Exception,),{});django.db=db
            sys.modules['django']=django;sys.modules['django.db']=db
            try:
                cls.gateway=importlib.import_module('academics.hybrid_gateway')
                importlib.import_module('academics.hybrid_bank')
            finally:
                sys.modules.pop('django.db',None);sys.modules.pop('django',None)
        else:cls.gateway=importlib.import_module('academics.hybrid_gateway')
    def test_partial_then_second_request_completes(self):
        from unittest.mock import patch,MagicMock
        from .rag_provider import GenerationError
        g=self.gateway;kb,rows=fixture(10);stored=[];requests=[]
        conn=MagicMock();conn.in_atomic_block=False;conn.get_autocommit.return_value=True
        def save(r,k):stored.append(r);return True
        def produce(body,accept):
            requests.append(sum(body['quota'].values()))
            for r in (rows[:8] if len(requests)==1 else rows[8:]):accept(r['question'])
            return 'UNAVAILABLE' if len(requests)==1 else 'COMPLETE'
        with patch.object(g,'connection',conn),patch.object(g,'configured',return_value=True),patch.object(g,'load',side_effect=lambda *a:list(stored)),patch.object(g,'save',side_effect=save):
            with self.assertRaises(GenerationError):g.generate(kb,['concepts','analyse'],{'language':'fr'},[],produce=produce)
            self.assertEqual(len(stored),8)
            out=g.generate(kb,['concepts','analyse'],{'language':'fr'},[],produce=produce)
        self.assertEqual(requests,[10,2]);self.assertEqual(len(out),10);self.assertEqual(len(stored),10)
    def test_full_bank_reuses_without_remote_calls(self):
        from unittest.mock import patch,MagicMock
        g=self.gateway;kb,rows=fixture(120);conn=MagicMock();conn.in_atomic_block=False;conn.get_autocommit.return_value=True
        previous=[r['question']['question'] for r in rows];producer=MagicMock(side_effect=AssertionError('unexpected inference'))
        with patch.object(g,'connection',conn),patch.object(g,'configured',return_value=True),patch.object(g,'load',return_value=rows):
            out=g.generate(kb,['concepts','analyse'],{'language':'fr'},previous,produce=producer)
        self.assertEqual(len(out),10);producer.assert_not_called()
    def test_complete_unseen_bank_no_remote_calls(self):
        from unittest.mock import patch,MagicMock
        g=self.gateway;kb,rows=fixture(30);conn=MagicMock();conn.in_atomic_block=False;conn.get_autocommit.return_value=True
        producer=MagicMock(side_effect=AssertionError('unexpected inference'))
        seen=[]
        with patch.object(g,'connection',conn),patch.object(g,'configured',return_value=True),patch.object(g,'load',return_value=rows):
            for _ in range(3):
                out=g.generate(kb,['concepts','analyse'],{'language':'fr'},seen,produce=producer)
                self.assertEqual(len(out),10);self.assertFalse(set(seen)&{q['stem'] for q in out});seen.extend(q['stem'] for q in out)
        producer.assert_not_called()
    def test_save_checks_cap_under_transaction(self):
        from unittest.mock import patch,MagicMock
        g=self.gateway;kb,rows=fixture(122);r=rows[-2];conn=MagicMock();cur=conn.cursor.return_value.__enter__.return_value
        cur.fetchone.return_value=('d',);cur.fetchall.return_value=[(x,) for x in rows[:120:2]]
        with patch.object(g,'connection',conn),patch.object(g,'transaction',MagicMock()):self.assertFalse(g.save(r,kb))
        sql=[str(x.args[0]) for x in cur.execute.call_args_list];self.assertTrue(any('pg_advisory_xact_lock' in x for x in sql));self.assertFalse(any('INSERT INTO' in x for x in sql))

if __name__=='__main__':unittest.main()
