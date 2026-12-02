import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paper_epoch import permits


class PaperEpochTests(unittest.TestCase):
    def test_requires_both_a_new_session_and_a_prospective_signal(self):
        reset = {"first_decision_session": "2026-12-02", "created_at": "2026-12-02T20:35:00+00:00"}
        self.assertTrue(permits(None, None, None))
        self.assertFalse(permits(reset, "2026-12-01", "2026-12-02T21:15:00+00:00"))
        self.assertFalse(permits(reset, "2026-12-02", "2026-12-02T20:34:59+00:00"))
        self.assertFalse(permits(reset, "2026-12-02", None))
        self.assertTrue(permits(reset, "2026-12-02", "2026-12-02T21:15:00+00:00"))


if __name__ == "__main__":
    unittest.main()
