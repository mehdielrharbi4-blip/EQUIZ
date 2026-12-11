import unittest
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
from .course_analyzer import analyze_pages, spans, validate_items, schema, AnalysisError, WIDTH, ask_chunk, ask_anchored_chunk, source_segments


def item(evidence, kind='definition', title='Notion'):
    return {'items': [{'kind': kind, 'title': title, 'evidence': evidence}]}


class CourseAnalyzerTests(unittest.TestCase):
    def test_original_evidence_and_offsets(self):
        pages = ['', 'Texte. U = R I. Condition : conducteur ohmique.']
        result = analyze_pages(pages, lambda _: item('U = R I. Condition : conducteur ohmique.', 'formula'))
        x = result['items'][0]
        self.assertEqual(x['page'], 2)
        self.assertEqual(pages[1][x['start']:x['end']], x['evidence'])
        self.assertEqual(result['empty_pages'], [1])

    def test_fake_evidence(self):
        with self.assertRaisesRegex(AnalysisError, 'INVALID_EVIDENCE'):
            analyze_pages(['U = R I'], lambda _: item('U = R / I'))

    def test_wrong_type(self):
        with self.assertRaises(AnalysisError):
            analyze_pages(['abc'], lambda _: item(1))

    def test_unknown_kind(self):
        with self.assertRaises(AnalysisError):
            analyze_pages(['abc'], lambda _: item('abc', 'question'))

    def test_empty(self):
        with self.assertRaisesRegex(AnalysisError, 'SOURCE_WITHOUT_TEXT'):
            analyze_pages([' ', ''], lambda _: self.fail('must not call'))

    def test_no_knowledge(self):
        with self.assertRaisesRegex(AnalysisError, 'NO_KNOWLEDGE_FOUND'):
            analyze_pages(['page'], lambda _: {'items': []})

    def test_full_coverage(self):
        source = 'a' * (WIDTH * 3 + 1)
        parts = list(spans([source]))
        self.assertEqual(parts[0][1], 0)
        self.assertEqual(parts[-1][1] + len(parts[-1][2]), len(source))
        self.assertTrue(all(a[1] + len(a[2]) >= b[1] for a, b in zip(parts, parts[1:])))

    def test_no_duplicate_in_overlap(self):
        s = 'a' * 2800 + 'FORMULE' + 'b' * 3000
        result = analyze_pages([s], lambda t: item('FORMULE', 'formula') if 'FORMULE' in t else {'items': []})
        self.assertEqual(len(result['items']), 1)

    def test_fail_whole_if_later_chunk_invalid(self):
        with self.assertRaises(AnalysisError):
            analyze_pages(['abc', 'xyz'], lambda t: item('abc'))

    def test_reject_extra_fields(self):
        with self.assertRaises(AnalysisError):
            list(validate_items({'items': [], 'questions': []}, 1, 0, 'abc'))

    def test_strict_schema(self):
        self.assertTrue(schema()['json_schema']['strict'])

    def test_invalid_pages(self):
        with self.assertRaises(AnalysisError):
            list(spans([None]))

    def test_preserve_arabic_and_symbols(self):
        source = 'الضغط: P = F/S، بوحدة Pa'
        result = analyze_pages([source], lambda t: item(t, 'formula'))
        self.assertEqual(result['items'][0]['evidence'], source)

    def test_provider_payload(self):
        transport = Mock(return_value={'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(item('abc'))}}]})
        with patch.dict(sys.modules, {'academics.rag_provider': SimpleNamespace(MODEL='model', cloud_request=transport)}):
            self.assertEqual(ask_chunk('abc'), item('abc'))
        payload = transport.call_args.args[0]
        self.assertEqual(json.loads(payload['messages'][1]['content']), {'course_text': 'abc'})
        self.assertTrue(payload['response_format']['json_schema']['strict'])
        self.assertNotIn('tools', payload)

    def test_truncated_provider(self):
        transport = Mock(return_value={'choices': [{'finish_reason': 'length'}]})
        with patch.dict(sys.modules, {'academics.rag_provider': SimpleNamespace(MODEL='model', cloud_request=transport)}):
            with self.assertRaisesRegex(AnalysisError, 'INCOMPLETE'):
                ask_chunk('abc')

    def test_malformed_provider(self):
        transport = Mock(return_value={'choices': [{'finish_reason': 'stop', 'message': {'content': 'not json'}}]})
        with patch.dict(sys.modules, {'academics.rag_provider': SimpleNamespace(MODEL='model', cloud_request=transport)}):
            with self.assertRaisesRegex(AnalysisError, 'INVALID_OUTPUT'):
                ask_chunk('abc')


class CourseFallbackTests(unittest.TestCase):
    class GenerationError(Exception):
        def __init__(self, code, upstream_status):
            self.code, self.upstream_status = code, upstream_status
            super().__init__(code)

    def run_with(self, responses, text='abc'):
        transport = Mock(side_effect=responses)
        provider = SimpleNamespace(MODEL='model', cloud_request=transport,
                                   GenerationError=self.GenerationError)
        with patch.dict(sys.modules, {'academics.rag_provider': provider}):
            return analyze_pages([text], provider=ask_chunk), transport

    @staticmethod
    def response(obj):
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(obj)}}]}

    def test_fallback_after_400(self):
        result, transport = self.run_with([
            self.GenerationError('GENERATOR_PROVIDER_REJECTED', 400),
            self.response(item('abc'))])
        self.assertEqual(len(result['items']), 1)
        self.assertEqual(transport.call_count, 2)
        a, b = [call.args[0] for call in transport.call_args_list]
        self.assertEqual(a['response_format']['type'], 'json_schema')
        self.assertEqual(b['response_format'], {'type': 'json_object'})
        self.assertEqual(a['messages'][1], b['messages'][1])
        self.assertIn('exactly kind, title and evidence', b['messages'][0]['content'])

    def test_fallback_after_422(self):
        result, transport = self.run_with([
            self.GenerationError('GENERATOR_PROVIDER_REJECTED', 422),
            self.response(item('abc'))])
        self.assertEqual(transport.call_count, 2)
        self.assertEqual(result['items'][0]['evidence'], 'abc')

    def test_fallback_rejects_fabricated_evidence(self):
        with self.assertRaisesRegex(AnalysisError, 'INVALID_EVIDENCE'):
            self.run_with([self.GenerationError('GENERATOR_PROVIDER_REJECTED', 400),
                           self.response(item('fake'))])

    def test_fallback_rejects_extra_fields(self):
        with self.assertRaisesRegex(AnalysisError, 'INVALID_OUTPUT'):
            self.run_with([self.GenerationError('GENERATOR_PROVIDER_REJECTED', 400),
                           self.response({'items': [], 'questions': []})])

    def test_fallback_rejects_truncation(self):
        with self.assertRaisesRegex(AnalysisError, 'INCOMPLETE'):
            self.run_with([self.GenerationError('GENERATOR_PROVIDER_REJECTED', 400),
                           {'choices': [{'finish_reason': 'length'}]}])

    def test_no_retry_for_auth_quota_network(self):
        for code, status in [('GENERATOR_UNCONFIGURED', 401),
                             ('GENERATOR_RATE_LIMITED', 429),
                             ('GENERATOR_UNAVAILABLE', 503)]:
            with self.subTest(code=code):
                error = self.GenerationError(code, status)
                transport = Mock(side_effect=error)
                provider = SimpleNamespace(MODEL='model', cloud_request=transport,
                                           GenerationError=self.GenerationError)
                with patch.dict(sys.modules, {'academics.rag_provider': provider}):
                    with self.assertRaises(self.GenerationError) as ctx:
                        ask_chunk('abc')
                    self.assertIs(ctx.exception, error)
                    self.assertEqual(transport.call_count, 1)

    def test_fallback_is_bounded(self):
        error = self.GenerationError('GENERATOR_PROVIDER_REJECTED', 400)
        transport = Mock(side_effect=error)
        provider = SimpleNamespace(MODEL='model', cloud_request=transport,
                                   GenerationError=self.GenerationError)
        with patch.dict(sys.modules, {'academics.rag_provider': provider}):
            with self.assertRaises(self.GenerationError):
                ask_chunk('abc')
            self.assertEqual(transport.call_count, 2)


class AnchorTests(unittest.TestCase):
    def run_anchored(self, text, rows, finish='stop'):
        transport = Mock(return_value={'choices': [{'finish_reason': finish,
            'message': {'content': json.dumps({'items': rows})}}]})
        with patch.dict(sys.modules, {'academics.rag_provider': SimpleNamespace(MODEL='model', cloud_request=transport)}):
            result = analyze_pages([text])
        return result, transport

    @staticmethod
    def row(first='S001', last='S001', title='Notion', kind='formula'):
        return dict(first=first, last=last, title=title, kind=kind)

    def test_partition_exact(self):
        text = ('α − β = 2\n   Résistance Ω\tالضغط ' * 80) + 'fin'
        seg = source_segments(text)
        self.assertEqual(''.join(text[a:b] for _, a, b in seg), text)
        self.assertTrue(all(a < b and b-a <= 360 for _, a, b in seg))
        self.assertEqual(len({sid for sid, _, _ in seg}), len(seg))

    def test_exact_original_and_single_request(self):
        text = 'E = ½ m v²\n   ΔP = 5 Pa\tالضغط'
        result, transport = self.run_anchored(text, [self.row()])
        self.assertEqual(result['items'][0]['evidence'], text)
        self.assertEqual(transport.call_count, 1)
        payload = transport.call_args.args[0]
        self.assertEqual(payload['response_format'], {'type':'json_object'})
        self.assertEqual(json.loads(payload['messages'][1]['content'])['segments'][0]['text'], text)

    def test_contiguous_range_and_offset(self):
        text = 'a'*360 + 'b'*360 + 'c'*120
        result, _ = self.run_anchored(text, [self.row('S002','S003')])
        x = result['items'][0]
        self.assertEqual((x['start'], x['end'], x['evidence']), (360,840,text[360:840]))

    def test_repeated_segments_correct_position(self):
        text = 'x'*720
        result, _ = self.run_anchored(text, [self.row('S002','S002')])
        self.assertEqual(result['items'][0]['start'],360)

    def test_invented_id_rejected(self):
        with self.assertRaisesRegex(AnalysisError,'INVALID_REFERENCE'):
            self.run_anchored('abc',[self.row('S999','S999')])

    def test_reverse_range_rejected(self):
        with self.assertRaisesRegex(AnalysisError,'INVALID_REFERENCE'):
            self.run_anchored('x'*720,[self.row('S002','S001')])

    def test_injected_evidence_rejected(self):
        with self.assertRaisesRegex(AnalysisError,'INVALID_OUTPUT'):
            self.run_anchored('abc',[dict(self.row(), evidence='fake')])

    def test_empty_category_rejected(self):
        with self.assertRaisesRegex(AnalysisError,'INVALID_OUTPUT:KIND'):
            self.run_anchored('abc',[self.row(kind=' ')])

    def test_truncation_rejected(self):
        with self.assertRaisesRegex(AnalysisError,'INCOMPLETE'):
            self.run_anchored('abc',[self.row()],finish='length')

    def test_distinct_titles_same_range_retained(self):
        result,_ = self.run_anchored('U = R I; P = U I',[self.row(title='Ohm'),self.row(title='Puissance'),self.row(title='Ohm')])
        self.assertEqual(len(result['items']),2)

    def test_source_offset_not_accepted_from_legacy_provider(self):
        with self.assertRaisesRegex(AnalysisError,'INVALID_OUTPUT'):
            analyze_pages(['abc'],lambda _: {'items':[dict(item('abc')['items'][0],_source_start=0)]})


class DenseCourseTests(unittest.TestCase):
    def run_responses(self, responses, pages):
        transport = Mock(side_effect=responses)
        with patch.dict(sys.modules, {'academics.rag_provider': SimpleNamespace(MODEL='model', cloud_request=transport)}):
            result = analyze_pages(pages)
        return result, transport

    def response(self, rows):
        return CourseFallbackTests.response({'items': rows})

    def row(self, **kw):
        return AnchorTests.row(**kw)

    def test_repair_only_failed_block(self):
        first = self.response([self.row(title='Classes', kind='code')])
        bad = self.response([self.row(kind='')])
        corrected = self.response([self.row(title='Interfaces',kind='code'),self.row(title='Héritage',kind='concept')])
        result, transport = self.run_responses([first,bad,corrected], ['class X {}','interface Y {}'])
        self.assertEqual(transport.call_count,3)
        self.assertEqual([i['title'] for i in result['items']],['Classes','Interfaces','Héritage'])
        self.assertEqual([i['page'] for i in result['items']],[1,2,2])
        calls = [c.args[0] for c in transport.call_args_list]
        self.assertEqual(calls[1]['messages'][1],calls[2]['messages'][1])
        self.assertIn('KIND:1',calls[2]['messages'][0]['content'])

    def test_repair_extra_fields(self):
        bad = self.response([dict(self.row(), evidence='invented')])
        result, transport = self.run_responses([bad,self.response([self.row()])], ['abc'])
        self.assertEqual(result['items'][0]['evidence'],'abc')
        self.assertEqual(transport.call_count,2)

    def test_repair_bad_json(self):
        bad = {'choices':[{'finish_reason':'stop','message':{'content':'oops'}}]}
        result, transport = self.run_responses([bad,self.response([self.row()])], ['abc'])
        self.assertEqual(transport.call_count,2)
        self.assertEqual(result['items'][0]['evidence'],'abc')

    def test_retry_bounded_and_failure_specific(self):
        bad = self.response([self.row(kind='')])
        transport = Mock(side_effect=[bad,bad])
        with patch.dict(sys.modules, {'academics.rag_provider': SimpleNamespace(MODEL='model', cloud_request=transport)}):
            with self.assertRaisesRegex(AnalysisError,'INVALID_OUTPUT:KIND:1'):
                analyze_pages(['abc'])
        self.assertEqual(transport.call_count,2)

    def test_no_retry_on_transport_error(self):
        transport = Mock(side_effect=RuntimeError('quota'))
        with patch.dict(sys.modules, {'academics.rag_provider': SimpleNamespace(MODEL='model', cloud_request=transport)}):
            with self.assertRaisesRegex(RuntimeError,'quota'):
                analyze_pages(['abc'])
        self.assertEqual(transport.call_count,1)

    def test_dense_distinct_items_not_capped_at_small_count(self):
        rows = [self.row(title=f'Java rule {i}',kind='code') for i in range(45)]
        result, transport = self.run_responses([self.response(rows)], ['class X {}'])
        self.assertEqual(len(result['items']),45)
        self.assertEqual(transport.call_count,1)


class KindNormalizationTests(unittest.TestCase):
    run_anchored = AnchorTests.run_anchored
    row = staticmethod(AnchorTests.row)

    def test_aliases_and_case(self):
        kinds = [' CODE ', 'Définition', 'java_syntax', 'EXEMPLE', 'hypothèse', 'equation']
        result, transport = self.run_anchored('original Java source', [
            self.row(kind=k, title=str(i)) for i,k in enumerate(kinds)])
        self.assertEqual([x['kind'] for x in result['items']],
                         ['code','definition','code','example','condition','formula'])
        self.assertEqual(transport.call_count, 1)

    def test_unknown_categories_preserve_every_distinct_item(self):
        kinds = ['syntax','exception','operator','keyword','unknown-label']
        source = 'class A { int x; }'
        result, transport = self.run_anchored(source, [
            self.row(kind=k, title=k) for k in kinds])
        self.assertEqual(len(result['items']), len(kinds))
        self.assertTrue(all(x['kind']=='text' and x['evidence']==source for x in result['items']))
        self.assertEqual(transport.call_count, 1)

    def test_unknown_category_does_not_bypass_reference_check(self):
        with self.assertRaisesRegex(AnalysisError, 'INVALID_REFERENCE'):
            self.run_anchored('abc', [self.row(kind='exception',first='S999',last='S999')])

    def test_unknown_category_does_not_bypass_extra_fields_check(self):
        with self.assertRaisesRegex(AnalysisError, 'ROW_FIELDS'):
            self.run_anchored('abc', [dict(self.row(kind='exception'), evidence='invented')])

    def test_nonstring_category_still_rejected(self):
        with self.assertRaisesRegex(AnalysisError, 'ROW_TYPES'):
            self.run_anchored('abc', [self.row(kind=15)])

    def test_unfamiliar_category_does_not_bypass_title_check(self):
        with self.assertRaisesRegex(AnalysisError, 'TITLE'):
            self.run_anchored('abc', [self.row(kind='exception', title='')])

    def test_later_unknown_category_no_retry_or_loss(self):
        rows = [self.row(kind='concept', title=f'Rule {i}') for i in range(16)]
        rows[6]['kind'] = 'operator'
        rows[14]['kind'] = 'exception'
        result, transport = self.run_anchored('Java source', rows)
        self.assertEqual(len(result['items']), 16)
        self.assertEqual(result['items'][6]['kind'], 'text')
        self.assertEqual(result['items'][14]['kind'], 'text')
        self.assertEqual(transport.call_count, 1)
