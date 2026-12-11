import unittest
from unittest.mock import Mock
from .course_worker import run_worker
from .course_status import document_status


class DBError(Exception):
    pass


class WorkerTests(unittest.TestCase):
    def run_loop(self, acquire, process, sleep, **kw):
        report = Mock()
        release = Mock()
        close = Mock()
        options = dict(acquire=acquire, process=process, release=release,
                       close=close, db_errors=(DBError,), report=report,
                       watch=True, sleep=sleep, clock=lambda: 0)
        options.update(kw)
        self.release, self.close, self.report = release, close, report
        return run_worker(**options)

    def test_idle_fresh_session_detects_later_deposit(self):
        acquire = Mock(return_value=True)
        process = Mock(side_effect=[None, ('doc', 'READY', 4), None])
        with self.assertRaises(KeyboardInterrupt):
            self.run_loop(acquire, process, Mock(side_effect=[None, KeyboardInterrupt()]))
        self.assertEqual(acquire.call_count, 2)
        self.assertEqual(self.release.call_count, 2)
        self.assertEqual(self.close.call_count, 2)
        self.report.assert_any_call('doc | READY | 4')

    def test_no_lock_no_analysis(self):
        process = Mock()
        with self.assertRaises(KeyboardInterrupt):
            self.run_loop(Mock(return_value=False), process, Mock(side_effect=KeyboardInterrupt))
        process.assert_not_called()
        self.release.assert_not_called()
        self.close.assert_called_once()
        self.report.assert_any_call('WORKER_LOCK_BUSY')

    def test_disconnect_reacquires_before_resume(self):
        events = []
        acquire = Mock(side_effect=lambda: events.append('lock') or True)
        process = Mock(side_effect=[DBError('connection closed'), ('doc','READY',4), None])
        sleeper = Mock(side_effect=[None, KeyboardInterrupt()])
        close = Mock(side_effect=lambda: events.append('close'))
        release = Mock(side_effect=lambda: events.append('release'))
        with self.assertRaises(KeyboardInterrupt):
            self.run_loop(acquire, process, sleeper, close=close, release=release)
        self.assertEqual(events, ['lock','close','lock','release','close'])
        self.assertEqual(sleeper.call_args_list[0].args, (5,))
        self.report.assert_any_call('doc | READY | 4')

    def test_lost_lock_reconnects(self):
        process = Mock(side_effect=[RuntimeError('COURSE_WORKER_SESSION_LOST'), None])
        with self.assertRaises(KeyboardInterrupt):
            self.run_loop(Mock(return_value=True), process, Mock(side_effect=[None, KeyboardInterrupt()]))
        self.assertEqual(self.release.call_count, 1)
        self.assertEqual(self.close.call_count, 2)

    def test_backoff_and_permanent_failure(self):
        sleeper = Mock()
        acquire = Mock(side_effect=[DBError('timeout'), DBError('timeout'), DBError('password authentication failed')])
        with self.assertRaisesRegex(DBError,'password'):
            self.run_loop(acquire, Mock(), sleeper)
        self.assertEqual([x.args[0] for x in sleeper.call_args_list], [5,10])
        self.assertEqual(self.close.call_count, 3)

    def test_release_failure_not_fatal(self):
        release = Mock(side_effect=DBError('closed'))
        with self.assertRaises(KeyboardInterrupt):
            self.run_loop(Mock(return_value=True), Mock(return_value=None), Mock(side_effect=KeyboardInterrupt), release=release)
        self.close.assert_called_once()
        self.report.assert_any_call('WORKER_RELEASE_CONNECTION_LOST')

    def test_one_shot_preserves_result(self):
        result=('doc','FAILED','reason')
        self.assertEqual(self.run_loop(Mock(return_value=True), Mock(return_value=result), Mock(), watch=False), result)
        self.release.assert_called_once()
        self.close.assert_called_once()

    def test_unexpected_failure_is_not_hidden(self):
        with self.assertRaisesRegex(ValueError, 'bug'):
            self.run_loop(Mock(return_value=True), Mock(side_effect=ValueError('bug')), Mock())
        self.release.assert_called_once()
        self.close.assert_called_once()

    def test_interrupt_releases_healthy_lock(self):
        with self.assertRaises(KeyboardInterrupt):
            self.run_loop(Mock(return_value=True), Mock(side_effect=KeyboardInterrupt), Mock())
        self.release.assert_called_once()
        self.close.assert_called_once()


class StatusTests(unittest.TestCase):
    def test_pending(self):
        self.assertEqual(document_status('PRET'), {'state':'PENDING','saved_passages':0})

    def test_ineligible_never_ready(self):
        for state in ('SCAN','PARTIEL'):
            self.assertEqual(document_status(state,'READY',8), {'state':'BLOCKED','saved_passages':0})

    def test_partial_with_text_can_be_ready(self):
        self.assertEqual(document_status("PARTIEL","READY",0,True)["state"],"READY")
        self.assertEqual(document_status("PARTIEL",None,0,True)["state"],"PENDING")

    def test_saved_passages(self):
        self.assertEqual(document_status('PRET','ANALYZING',120), {'state':'ANALYZING','saved_passages':120})

    def test_ready_and_failed(self):
        self.assertEqual(document_status('PRET','READY',0)['state'], 'READY')
        self.assertEqual(document_status('PRET','FAILED',4)['saved_passages'], 4)

    def test_status_query_only_authorized_page_ids(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch, MagicMock
        from .course_status import attach_teacher_status
        conn = MagicMock(vendor='postgresql')
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchall.return_value = [('id-a','ANALYZING',7)]
        rows = [{'id':'id-a','extraction':'PRET'}, {'id':'id-b','extraction':'SCAN'}]
        with patch.dict(sys.modules, {'django.db': SimpleNamespace(connection=conn)}):
            attach_teacher_status(rows)
        query, params = cur.execute.call_args.args
        self.assertEqual(params[1], ['id-a'])
        self.assertIn('k.fingerprint=d.empreinte', query)
        self.assertEqual(rows[0]['analysis'], {'state':'ANALYZING','saved_passages':7})
        self.assertEqual(rows[1]['analysis']['state'], 'BLOCKED')
        self.assertNotIn('payload', query)

    def test_status_no_query_for_scans(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch, MagicMock
        from .course_status import attach_teacher_status
        conn = MagicMock(vendor='postgresql')
        rows = [{'id':'id-s','extraction':'SCAN'}]
        with patch.dict(sys.modules, {'django.db': SimpleNamespace(connection=conn)}):
            attach_teacher_status(rows)
        conn.cursor.assert_not_called()
        self.assertEqual(rows[0]['analysis']['state'],'BLOCKED')
