import unittest
from academics.generation_gate import GenerationGate
from academics.generation_jobs import GenerationJobs


class JobTests(unittest.TestCase):
    def setUp(self):
        self.pending = []
        self.now = 0
        self.jobs = GenerationJobs(GenerationGate(2), spawn=self.pending.append, clock=lambda: self.now, ttl=30)
        self.key = ('student', 'session', 'launch')
        self.config = {'count': 10}
        self.prepare = lambda: (200, None, ['private result'])

    def start(self, key=None):
        return self.jobs.start(key or self.key, self.config, self.prepare)

    def test_idempotent_start_and_poll(self):
        self.assertEqual(self.start(), (202, {'state':'running'}))
        self.assertEqual(self.start(), (202, {'state':'running'}))
        self.assertEqual(len(self.pending), 1)
        self.assertEqual(self.jobs.poll(self.key), (202, {'state':'running'}))
        self.pending.pop()()
        self.assertEqual(self.jobs.poll(self.key), (202, {'state':'ready'}))
        self.assertEqual(self.start(), (202, {'state':'ready'}))

    def test_access_is_session_and_owner_bound(self):
        self.start(); self.pending.pop()()
        for key in [('other','session','launch'),('student','other','launch')]:
            self.assertEqual(self.jobs.poll(key)[0], 404)
            self.assertEqual(self.jobs.claim(key, lambda *_: self.fail('unauthorized'))[0], 404)

    def test_one_shot_claim_and_no_lease_in_poll(self):
        self.start(); self.pending.pop()()
        calls=[]
        def issue(cfg, result):
            calls.append((cfg,result)); return 201, {'lease':'once'}
        self.assertEqual(self.jobs.claim(self.key, issue)[0],201)
        self.assertEqual(self.jobs.claim(self.key, issue)[0],409)
        self.assertEqual(self.jobs.poll(self.key)[0],409)
        self.assertEqual(len(calls),1)
        self.assertIsNone(self.jobs.jobs[self.key].result)

    def test_running_never_expires_and_busy_protected(self):
        self.start(); self.now=10000
        self.assertEqual(self.jobs.poll(self.key)[0],202)
        self.assertEqual(self.start(('student','other','new'))[1]['code'],'GENERATOR_BUSY')
        self.assertEqual(self.start(('other','session','new'))[0],202)
        self.assertEqual(self.start(('third','session','new'))[1]['code'],'GENERATOR_CAPACITY')

    def test_error_releases_gate(self):
        self.jobs.start(self.key,self.config,lambda:(429,{'code':'RATE_LIMITED'},None))
        self.pending.pop()()
        self.assertEqual(self.jobs.poll(self.key),(429,{'code':'RATE_LIMITED'}))
        self.assertEqual(self.start(('student','session','retry'))[0],202)

    def test_new_launch_supersedes_unclaimed_result(self):
        self.start();self.pending.pop()()
        self.start(('student','session','new'))
        self.assertEqual(self.jobs.claim(self.key,lambda *_: self.fail('old result'))[0],409)

    def test_unclaimed_results_expire_only_after_ready(self):
        self.start();self.now=100;self.pending.pop()();self.now=131
        self.assertEqual(self.jobs.poll(self.key)[0],404)

    def test_same_id_different_config_rejected(self):
        self.start()
        self.assertEqual(self.jobs.start(self.key,{'count':5},self.prepare)[0],409)

    def test_claim_serializes_with_new_launch(self):
        self.start();self.pending.pop()()
        def issue(*_):
            self.assertEqual(self.start(('student','session','new'))[0],503)
            self.assertEqual(self.jobs.claim(self.key,lambda *_:self.fail('duplicate'))[1]['state'],'claiming')
            return 201,{}
        self.assertEqual(self.jobs.claim(self.key,issue)[0],201)

    def test_cancel_running_retains_gate_until_exit(self):
        self.start()
        self.assertEqual(self.jobs.cancel(self.key), (202, {'state':'cancelling'}))
        self.now=10000
        self.assertEqual(self.jobs.poll(self.key), (202, {'state':'cancelling'}))
        self.assertEqual(self.start(('student','session','new'))[1]['code'],'GENERATOR_BUSY')
        self.pending.pop()()
        self.assertEqual(self.jobs.poll(self.key), (200, {'state':'cancelled'}))
        self.assertEqual(self.jobs.claim(self.key,lambda *_:self.fail('cancelled'))[0],200)
        self.assertEqual(self.start(('student','session','new'))[0],202)

    def test_cancel_ready_discards_and_is_idempotent(self):
        self.start();self.pending.pop()()
        self.assertEqual(self.jobs.cancel(self.key),(200,{'state':'cancelled'}))
        self.assertEqual(self.jobs.cancel(self.key),(200,{'state':'cancelled'}))
        self.assertIsNone(self.jobs.jobs[self.key].result)

    def test_cancel_is_owner_and_session_bound(self):
        self.start()
        for key in [('other','session','launch'),('student','other','launch')]:
            self.assertEqual(self.jobs.cancel(key)[0],404)
        self.assertEqual(self.jobs.poll(self.key)[1]['state'],'running')

    def test_cancel_during_claim_is_refused(self):
        self.start();self.pending.pop()()
        def issue(*_):
            self.assertEqual(self.jobs.cancel(self.key)[0],409)
            return 201,{}
        self.assertEqual(self.jobs.claim(self.key,issue)[0],201)

    def test_cancel_during_prepare_discards_success(self):
        from academics.generation_cancel import current_cancel
        def prepare():
            self.assertIsNotNone(current_cancel.get())
            self.jobs.cancel(self.key)
            return 200,None,['never issue']
        self.jobs.start(self.key,self.config,prepare);self.pending.pop()()
        self.assertEqual(self.jobs.poll(self.key),(200,{'state':'cancelled'}))
        self.assertIsNone(current_cancel.get())

    def test_real_child_cancellation(self):
        from academics.generation_cancel import run_worker, GenerationCancelled
        from threading import Event, Timer
        import sys,os,time
        cancel=Event();timer=Timer(0.4,cancel.set);timer.start()
        started=time.monotonic()
        try:
            with self.assertRaises(GenerationCancelled):
                run_worker([sys.executable,'-c','import time;time.sleep(30)'],raw=b'',cwd=os.getcwd(),env=os.environ.copy(),cancel=cancel)
            self.assertLess(time.monotonic()-started,5)
        finally:timer.cancel()

    def test_child_success_preserves_output(self):
        from academics.generation_cancel import run_worker
        from threading import Event
        import sys,os
        result=run_worker([sys.executable,'-c','import sys;sys.stdout.buffer.write(sys.stdin.buffer.read())'],raw=b'hello',cwd=os.getcwd(),env=os.environ.copy(),cancel=Event())
        self.assertEqual(result.stdout,b'hello')
        self.assertEqual(result.returncode,0)

if __name__=='__main__':unittest.main()
