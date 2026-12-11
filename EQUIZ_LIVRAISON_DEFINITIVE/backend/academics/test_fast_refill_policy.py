import unittest
from .fast_refill_policy import refill_targets


class RefillPolicyTests(unittest.TestCase):
    def test_no_refill_if_ten_unseen_remain(self):
        self.assertEqual(refill_targets({'a':60},10),{})

    def test_initial_baseline(self):
        self.assertEqual(refill_targets({'a':0},0),{'a':60})

    def test_after_selection_anticipation(self):
        self.assertEqual(refill_targets({'a':60},4),{'a':66})

    def test_exhaustion_above_old_cap(self):
        self.assertEqual(refill_targets({'a':200},0),{'a':210})

    def test_multisource(self):
        self.assertEqual(refill_targets({'a':65,'b':90},3),{'a':69,'b':94})

    def test_coalescing_same_demand(self):
        old=60
        for _ in range(20):
            old=max(old,refill_targets({'a':60},0)['a'])
        self.assertEqual(old,70)
