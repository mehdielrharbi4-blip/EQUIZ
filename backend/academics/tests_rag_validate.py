# backend/academics/tests_rag_validate.py
"""Tests unitaires de rag/validate.py (à activer quand le module existe)."""
from __future__ import annotations
import unittest
try:
    from academics.rag.validate import validate_draft  # type: ignore[import-not-found]
    _VALIDATE_AVAILABLE = True
except Exception:
    _VALIDATE_AVAILABLE = False

@unittest.skipUnless(_VALIDATE_AVAILABLE, "academics.rag.validate indisponible")
class ValidateDraftTests(unittest.TestCase):
    def _valid_raw(self) -> dict:
        return {
            "stem": "Combien font 2 + 2 ?",
            "choices": ["3", "4", "5", "6"],
            "correct": "B",
            "explanations": ["Non", "Oui", "Non", "Non"],
            "evidence": "2 + 2 = 4.",
        }
    def test_valid_draft_accepted(self) -> None:
        result = validate_draft(self._valid_raw(), chunk_text="2 + 2 = 4.", existing_fingerprints=set())
        self.assertTrue(result["ok"])
        self.assertIsNotNone(result["draft"])
    def test_invalid_correct_rejected(self) -> None:
        raw = self._valid_raw()
        raw["correct"] = "Z"
        result = validate_draft(raw, chunk_text="x", existing_fingerprints=set())
        self.assertFalse(result["ok"])
    def test_duplicate_choices_rejected(self) -> None:
        raw = self._valid_raw()
        raw["choices"] = ["3", "3", "5", "6"]
        result = validate_draft(raw, chunk_text="x", existing_fingerprints=set())
        self.assertFalse(result["ok"])
    def test_near_duplicate_flag(self) -> None:
        from academics.rag.validate import _fingerprint
        stem = self._valid_raw()["stem"]
        fp = _fingerprint(stem)
        result = validate_draft(self._valid_raw(), chunk_text="2 + 2 = 4", existing_fingerprints={fp})
        self.assertIn("NEAR_DUPLICATE", result["flags"])
    def test_low_support_flag(self) -> None:
        result = validate_draft(self._valid_raw(), chunk_text="La photosynthèse des plantes vertes.", existing_fingerprints=set())
        self.assertIn("LOW_SUPPORT", result["flags"])

if __name__ == "__main__":
    unittest.main()
