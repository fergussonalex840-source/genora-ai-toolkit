import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from genora_toolkit.__main__ import main


class CliTests(unittest.TestCase):
    def invoke(self, arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main(arguments)
        return status, out.getvalue(), err.getvalue()

    def test_examples(self):
        status, out, _ = self.invoke(["render", "--template", "examples/template.txt", "--cases", "examples/cases.jsonl"])
        self.assertEqual(status, 0)
        self.assertEqual(len(out.strip().splitlines()), 2)
        status, out, _ = self.invoke(["check", "--cases", "examples/cases.jsonl", "--responses", "examples/responses.jsonl"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out)["passed"], 2)
        status, out, _ = self.invoke(["cost", "--usage", "examples/usage.jsonl", "--rates", "examples/rates.json"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out)["estimated_total"], "0.012")

    def test_failure_exit(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "responses.jsonl"
            path.write_text("", encoding="utf-8")
            status, out, _ = self.invoke(["check", "--cases", "examples/cases.jsonl", "--responses", str(path)])
            self.assertEqual(status, 1)
            self.assertEqual(json.loads(out)["failed"], 2)

    def test_bad_input_exit(self):
        status, _, error = self.invoke(["check", "--cases", "examples/cases.jsonl", "--responses", "not-a-file.jsonl"])
        self.assertEqual(status, 2)
        self.assertIn("genora:", error)
