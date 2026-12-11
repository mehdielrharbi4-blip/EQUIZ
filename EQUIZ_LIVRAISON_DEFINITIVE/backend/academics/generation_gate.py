"""Bounded admission for the single-process academic prototype."""
import threading


class GenerationGate:
    def __init__(self, capacity=3):
        if capacity < 1:
            raise ValueError("capacity")
        self.capacity = capacity
        self._lock = threading.Lock()
        self._students = set()

    def enter(self, student):
        with self._lock:
            if student in self._students:
                return "GENERATOR_BUSY"
            if len(self._students) >= self.capacity:
                return "GENERATOR_CAPACITY"
            self._students.add(student)
            return None

    def leave(self, student):
        with self._lock:
            self._students.discard(student)
