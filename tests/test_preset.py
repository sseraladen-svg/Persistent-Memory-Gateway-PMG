"""E14 preset: the "accuracy" setting loads the best matches plus two raw turns on each side."""
import os
import unittest

from pmg.store import Memory

from helpers import IsolatedTestCase

TURNS = [f"Ana: filler line number {i}" for i in range(10)]


class PresetTests(IsolatedTestCase):
    def store(self):
        m = Memory()
        for i, t in enumerate(TURNS):
            raw = m.log_raw(t if i != 5 else "Bo: the audit deadline moved to March 3", "chat1")
            if i == 5:
                m.add("fact", "Bo: the audit deadline moved to March 3", raw_id=raw)
        return m

    def test_default_is_unchanged(self):
        r = self.store().retrieve("audit deadline", log=False)
        self.assertEqual([c["why"] for c in r["chunks"]], ["match"])

    def test_accuracy_preset_takes_two_turns_each_side_and_a_bigger_budget(self):
        m = self.store(); m.apply_preset("accuracy")
        r = m.retrieve("audit deadline", log=False)
        self.assertEqual(sorted(c["raw_id"] for c in r["chunks"]), [4, 5, 6, 7, 8])
        self.assertEqual(r["budget"], 1700)
        m.apply_preset(None)
        self.assertEqual(len(m.retrieve("audit deadline", log=False)["chunks"]), 1)

    def test_environment_variable_switches_it_on(self):
        os.environ["PMG_PRESET"] = "accuracy"
        try:
            self.assertEqual(Memory().neighbour_radius, 2)
        finally:
            del os.environ["PMG_PRESET"]

    def test_unknown_preset_is_refused(self):
        with self.assertRaises(ValueError):
            Memory().apply_preset("nope")


if __name__ == "__main__":
    unittest.main()
