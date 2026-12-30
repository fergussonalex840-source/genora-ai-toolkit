import unittest

from genora_toolkit.compare import compare_runs
from genora_toolkit.core import InputError


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.cases = [
            {"id": key, "assertions": [{"op": "equals", "value": "ok"}]}
            for key in ("a", "b", "c", "d")
        ]

    def responses(self, *pairs):
        return [{"id": key, "text": value} for key, value in pairs]

    def test_all_transitions_and_case_order(self):
        baseline = self.responses(("a", "ok"), ("b", "ok"), ("c", "bad"), ("d", "bad"))
        candidate = self.responses(("d", "ok"), ("c", "bad"), ("b", "bad"), ("a", "ok"))
        report = compare_runs(iter(self.cases), baseline, candidate)
        for key in ("unchanged_pass", "unchanged_fail", "regression", "improvement"):
            self.assertEqual(report[key], 1)
        self.assertEqual(report["total"], 4)
        self.assertEqual(report["candidate_failed"], 2)
        self.assertEqual([x["status"] for x in report["cases"]],
                         ["unchanged_pass", "regression", "unchanged_fail", "improvement"])

    def test_missing_candidate_from_passing_baseline(self):
        report = compare_runs(self.cases, self.responses(("a", "ok")), [])
        self.assertEqual(report["regression"], 1)
        self.assertEqual(report["unchanged_fail"], 3)
        self.assertTrue(report["cases"][0]["candidate_missing"])
        self.assertFalse(report["cases"][0]["baseline_missing"])

    def test_missing_baseline_becomes_improvement(self):
        report = compare_runs(self.cases, [], self.responses(("a", "ok")))
        self.assertEqual(report["improvement"], 1)
        self.assertTrue(report["cases"][0]["baseline_missing"])

    def test_failed_checks_are_indexed_not_response_text(self):
        report = compare_runs(self.cases, self.responses(("a", "ok")),
                              self.responses(("a", "DO_NOT_LEAK")))
        checks = report["cases"][0]["candidate_failed_checks"]
        self.assertEqual(checks, [{"index": 0, "op": "equals", "path": None}])
        self.assertNotIn("DO_NOT_LEAK", str(report))

    def test_duplicate_and_extra_ids_are_errors(self):
        for bad in (self.responses(("a", "ok"), ("a", "bad")), self.responses(("x", "ok"))):
            with self.subTest(bad=bad), self.assertRaises(InputError):
                compare_runs(self.cases, bad, [])
            with self.subTest(bad=bad), self.assertRaises(InputError):
                compare_runs(self.cases, [], bad)

    def test_malformed_fixture_rejected_even_without_responses(self):
        with self.assertRaises(InputError):
            compare_runs([{"id": "a", "assertions": []}], [], [])


if __name__ == "__main__":
    unittest.main()
