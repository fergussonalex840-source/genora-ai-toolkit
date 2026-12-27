import tempfile
import unittest
from pathlib import Path
from genora_toolkit.core import (
    InputError, check_response, estimate_cost, evaluate, json_pointer,
    read_jsonl, render_prompts,
)


class RenderTests(unittest.TestCase):
    def test_literal_dollar_and_named_variables(self):
        rows = [{"id": "a", "variables": {"name": "$anything"}}]
        self.assertEqual(render_prompts("Hello $name, $$5", rows),
                         [{"id": "a", "prompt": "Hello $anything, $5"}])

    def test_missing_variable(self):
        with self.assertRaises(InputError):
            render_prompts("$name", [{"id": "a"}])

    def test_duplicate_ids(self):
        with self.assertRaises(InputError):
            render_prompts("x", [{"id": "a"}, {"id": "a"}])

    def test_invalid_variables(self):
        with self.assertRaises(InputError):
            render_prompts("$n", [{"id": "a", "variables": {"n": 123}}])

    def test_no_cases(self):
        with self.assertRaises(InputError):
            render_prompts("x", [])


class PointerTests(unittest.TestCase):
    def test_nested_and_escaped(self):
        self.assertIsNone(json_pointer({"a/b": {"~": [1, None]}}, "/a~1b/~0/1"))

    def test_root(self):
        self.assertEqual(json_pointer([1], ""), [1])

    def test_bad_escape(self):
        with self.assertRaises(InputError):
            json_pointer({}, "/missing/x~9")

    def test_bad_index(self):
        for pointer in ("/-1", "/01", "/3", "/-", "/١"):
            with self.subTest(pointer=pointer), self.assertRaises(KeyError):
                json_pointer([1], pointer)


class CheckTests(unittest.TestCase):
    def test_text_operations(self):
        results = check_response("hello", [
            {"op": "contains", "value": "ell"},
            {"op": "not_contains", "value": "HELLO"},
            {"op": "equals", "value": "hello"},
            {"op": "equals", "value": "bye"},
        ])
        self.assertEqual([x["passed"] for x in results], [True, True, True, False])

    def test_json_assertions(self):
        results = check_response('{"item":{"count":2,"flag":true,"other":null}}', [
            {"op": "json_valid"},
            {"op": "json_exists", "path": "/item/other"},
            {"op": "json_exists", "path": "/item/nope"},
            {"op": "json_type", "path": "/item/count", "value": "integer"},
            {"op": "json_type", "path": "/item/flag", "value": "number"},
            {"op": "json_equals", "path": "/item/flag", "value": 1},
            {"op": "json_equals", "path": "/item", "value": {"count": 2, "flag": True, "other": None}},
        ])
        self.assertEqual([x["passed"] for x in results], [True, True, False, True, False, False, True])

    def test_rejects_nonstandard_json(self):
        for value in ("NaN", "Infinity", "1e999", '{"a":1,"a":2}', 'not json'):
            with self.subTest(value=value):
                self.assertFalse(check_response(value, [{"op": "json_valid"}])[0]["passed"])

    def test_invalid_pointer_even_with_invalid_json(self):
        with self.assertRaises(InputError):
            check_response("oops", [{"op": "json_exists", "path": "/x/~2"}])

    def test_invalid_assertion_shape(self):
        with self.assertRaises(InputError):
            check_response("x", [{"op": "contains"}])

    def test_unknown_type(self):
        with self.assertRaises(InputError):
            check_response("1", [{"op": "json_type", "path": "", "value": "float"}])

    def test_required_assertions(self):
        with self.assertRaises(InputError):
            check_response("ok", [])

    def test_recursive_equality(self):
        self.assertFalse(check_response("[true]", [{"op": "json_equals", "path": "", "value": [1]}])[0]["passed"])


class EvaluateTests(unittest.TestCase):
    def setUp(self):
        self.cases = [{"id": key, "assertions": [{"op": "contains", "value": "ok"}]} for key in ["a", "b"]]

    def test_order_and_missing(self):
        result = evaluate(self.cases, [{"id": "b", "text": "ok"}])
        self.assertEqual((result["passed"], result["failed"]), (1, 1))
        self.assertEqual(result["cases"][0]["reason"], "missing_response")

    def test_missing_all(self):
        self.assertEqual(evaluate(self.cases, [])["failed"], 2)

    def test_extra_ids(self):
        with self.assertRaises(InputError):
            evaluate(self.cases, [{"id": "c", "text": "ok"}])

    def test_bad_response_text(self):
        with self.assertRaises(InputError):
            evaluate(self.cases, [{"id": "a", "text": {}}])


class CostTests(unittest.TestCase):
    def test_decimal_and_aggregate(self):
        rates = {"m": {"input": "2.00", "output": "8.00"}}
        rows = [{"model": "m", "input_tokens": 1000, "output_tokens": 250}] * 2
        report = estimate_cost(rows, rates)
        self.assertEqual(report["estimated_total"], "0.008")
        self.assertEqual(report["models"][0]["input_tokens"], 2000)

    def test_multiple_models(self):
        rates = {m: {"input": 1, "output": 2} for m in ["a", "b"]}
        usage = [{"model": m, "input_tokens": 1000000, "output_tokens": 1000000} for m in ["b", "a"]]
        self.assertEqual(estimate_cost(usage, rates)["estimated_total"], "6")

    def test_bad_prices(self):
        for invalid in ("NaN", "Infinity", "-1", True, None):
            with self.subTest(value=invalid), self.assertRaises(InputError):
                estimate_cost([], {"m": {"input": invalid, "output": 1}})

    def test_bad_token_counts(self):
        for invalid in (-1, True, 1.5, "1"):
            with self.subTest(value=invalid), self.assertRaises(InputError):
                estimate_cost([{"model": "m", "input_tokens": invalid, "output_tokens": 0}],
                              {"m": {"input": 1, "output": 1}})

    def test_unknown_model(self):
        with self.assertRaises(InputError):
            estimate_cost([{"model": "other", "input_tokens": 1, "output_tokens": 1}],
                          {"m": {"input": 1, "output": 1}})


class InputTests(unittest.TestCase):
    def test_jsonl_line_context(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "data.jsonl"
            path.write_text('{"id":"a"}\nnope\n', encoding="utf-8")
            with self.assertRaisesRegex(InputError, "data.jsonl:2"):
                read_jsonl(path)

    def test_jsonl_blank_lines(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "data.jsonl"
            path.write_text('\n{"a":1}\n \n', encoding="utf-8")
            self.assertEqual(read_jsonl(path), [{"a": 1}])


if __name__ == "__main__":
    unittest.main()
