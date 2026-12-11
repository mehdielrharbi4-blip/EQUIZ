import copy
import unittest
from unittest.mock import Mock
from .course_analyzer import analyze_pages, AnalysisError, WIDTH
from .course_retry import request_with_retry


def item(text):
    return {'items': [{'kind': 'concept', 'title': 'Notion', 'evidence': text}]}


class ResumeTests(unittest.TestCase):
    def test_185_pages_and_interrupt_resume(self):
        pages = ['Notion page %d' % n for n in range(185)]
        saved = []
        first = Mock(side_effect=lambda t: item(t) if t != pages[120] else (_ for _ in ()).throw(KeyboardInterrupt()))
        with self.assertRaises(KeyboardInterrupt):
            analyze_pages(pages, first, on_checkpoint=lambda block, total: saved.append(copy.deepcopy(block)))
        self.assertEqual(len(saved), 120)
        self.assertEqual(first.call_count, 121)
        second = Mock(side_effect=item)
        result = analyze_pages(pages, second, completed=saved, on_checkpoint=lambda b, t: saved.append(copy.deepcopy(b)))
        self.assertEqual(second.call_count, 65)
        self.assertEqual(second.call_args_list[0].args, (pages[120],))
        self.assertEqual(len(saved), 185)
        self.assertEqual(result, analyze_pages(pages, item))

    def test_fully_saved_needs_no_calls(self):
        saved = []
        result = analyze_pages(['a','b'], item, on_checkpoint=lambda b,t: saved.append(b))
        self.assertEqual(result, analyze_pages(['a','b'], Mock(side_effect=AssertionError), completed=saved))

    def test_changed_source_rejected(self):
        saved = []
        analyze_pages(['a'], item, on_checkpoint=lambda b,t: saved.append(b))
        with self.assertRaisesRegex(AnalysisError, 'INVALID_CHECKPOINT'):
            analyze_pages(['b'], Mock(side_effect=AssertionError), completed=saved)

    def test_invalid_evidence_rejected(self):
        saved = []
        analyze_pages(['a'], item, on_checkpoint=lambda b,t: saved.append(b))
        saved[0]['items'][0]['evidence'] = 'b'
        with self.assertRaises(AnalysisError):
            analyze_pages(['a'], Mock(side_effect=AssertionError), completed=saved)

    def test_out_of_order_rejected(self):
        saved = []
        analyze_pages(['a','b'], item, on_checkpoint=lambda b,t: saved.append(b))
        with self.assertRaisesRegex(AnalysisError, 'INVALID_CHECKPOINT'):
            analyze_pages(['a','b'], item, completed=saved[::-1])

    def test_invalid_block_not_saved(self):
        saved = []
        with self.assertRaises(AnalysisError):
            analyze_pages(['a','b'], lambda t: item('a'), on_checkpoint=lambda b,t: saved.append(b))
        self.assertEqual(len(saved), 1)

    def test_persistence_failure_stops_next_request(self):
        provider = Mock(side_effect=item)
        with self.assertRaises(OSError):
            analyze_pages(['a','b'], provider, on_checkpoint=Mock(side_effect=OSError))
        self.assertEqual(provider.call_count, 1)

    def test_overlap_and_blank_pages_preserved(self):
        saved=[]
        text='a'*2800+'FORMULE'+'b'*3000
        def provider(t):
            return item('FORMULE') if 'FORMULE' in t else {'items': []}
        expected=analyze_pages(['',text], provider, on_checkpoint=lambda b,t:saved.append(b))
        self.assertEqual(expected, analyze_pages(['',text], provider, completed=saved))
        self.assertEqual(len(expected['items']), 1)
        self.assertEqual(expected['empty_pages'], [1])


class FakeError(Exception):
    def __init__(self, code, detail=None, hint=None, status=None):
        self.code, self.upstream_detail, self.retry_after, self.upstream_status = code, detail, hint, status


class RetryTests(unittest.TestCase):
    def test_renewable_quota_beyond_90_seconds(self):
        err=FakeError('GENERATOR_RATE_LIMITED','QUOTA_DAILY_TOKENS',180,429)
        provider=Mock(side_effect=[err]*8+['ok'])
        sleeper=Mock()
        self.assertEqual(request_with_retry(provider,'x',error_type=FakeError,sleep=sleeper),'ok')
        self.assertEqual(provider.call_count,9)
        self.assertEqual(sum(c.args[0] for c in sleeper.call_args_list),1440)

    def test_missing_daily_hint(self):
        provider=Mock(side_effect=[FakeError('GENERATOR_RATE_LIMITED','QUOTA_DAILY_REQUESTS'), 'ok'])
        sleeper=Mock()
        request_with_retry(provider,'x',error_type=FakeError,sleep=sleeper)
        self.assertEqual(sum(c.args[0] for c in sleeper.call_args_list),3600)

    def test_permanent_errors_not_retried(self):
        for error in [FakeError('GENERATOR_UNCONFIGURED'), FakeError('GENERATOR_PROVIDER_REJECTED'), FakeError('GENERATOR_RATE_LIMITED','QUOTA_REQUEST_TOO_LARGE')]:
            provider=Mock(side_effect=error); sleeper=Mock()
            with self.assertRaises(FakeError):
                request_with_retry(provider,'x',error_type=FakeError,sleep=sleeper)
            self.assertEqual(provider.call_count,1); sleeper.assert_not_called()

    def test_transport_retry_bounded(self):
        provider=Mock(side_effect=FakeError('GENERATOR_UNAVAILABLE',status=503)); sleeper=Mock()
        with self.assertRaises(FakeError):
            request_with_retry(provider,'x',error_type=FakeError,sleep=sleeper)
        self.assertEqual(provider.call_count,4)

    def test_lost_session_stops_before_request(self):
        provider=Mock(); check=Mock(side_effect=RuntimeError)
        with self.assertRaises(RuntimeError):
            request_with_retry(provider,'x',error_type=FakeError,sleep=Mock(),check_session=check)
        provider.assert_not_called()
