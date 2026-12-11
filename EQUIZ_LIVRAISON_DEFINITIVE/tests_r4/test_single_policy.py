import unittest
from test_simple import KB, ENV, BODY
from simple_quiz import request_body
from academics.reserve_simple import GROUPS,groups,active_urgent,group_retries,URGENT_KEY,RETRY_KEY
from academics.catalog import catalog_data
class SinglePolicy(unittest.TestCase):
    def test_all_active_groups_single(self):
        self.assertEqual(len(GROUPS),24)
        self.assertTrue(all(':single:' in k for k in GROUPS))
        self.assertEqual([r['id'] for r in catalog_data()['response_formats']],['single'])
    def test_legacy_pending_not_scheduled(self):
        old='easy:multiple:analysis';new='easy:single:analysis'
        requests={k:{'until':100,'minimum':10,'failures':2} for k in (old,new)}
        self.assertEqual(set(active_urgent({URGENT_KEY:requests},0)),{new})
        self.assertEqual(set(group_retries({RETRY_KEY:requests})),{new})
    def test_refuses_multiple_in_live_generation(self):
        with self.assertRaises(ValueError):groups({'response_format':'multiple','difficulty':'medium','count':5},['analysis'])
        with self.assertRaises(ValueError):request_body(KB,'medium','multiple',5,0)
