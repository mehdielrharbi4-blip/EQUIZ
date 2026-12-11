from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.test import SimpleTestCase
from .generation_gate import GenerationGate


class GenerationGateTests(SimpleTestCase):
    def test_twenty_simultaneous_students(self):
        gate = GenerationGate(3)
        start = Barrier(20)
        admitted = Barrier(20)
        def run(student):
            start.wait(timeout=10)
            result = gate.enter(student)
            admitted.wait(timeout=10)
            if result is None:
                gate.leave(student)
            return result
        with ThreadPoolExecutor(max_workers=20) as pool:
            results = list(pool.map(run, range(20)))
        self.assertEqual(results.count(None), 3)
        self.assertEqual(results.count("GENERATOR_CAPACITY"), 17)
        self.assertIsNone(gate.enter(21))

    def test_same_student_then_next_quiz(self):
        gate = GenerationGate()
        self.assertIsNone(gate.enter("a"))
        self.assertEqual(gate.enter("a"), "GENERATOR_BUSY")
        self.assertIsNone(gate.enter("b"))
        gate.leave("a")
        self.assertIsNone(gate.enter("a"))

    def test_failure_does_not_reserve_slot(self):
        gate = GenerationGate(1)
        self.assertIsNone(gate.enter("a"))
        try:
            raise RuntimeError("simulated failure")
        except RuntimeError:
            pass
        finally:
            gate.leave("a")
        self.assertIsNone(gate.enter("a"))
