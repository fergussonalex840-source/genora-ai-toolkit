"""Pure, deterministic helpers for AI prompt fixtures, response checks and cost estimates."""
from __future__ import annotations

import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from string import Template
from typing import Any, Iterable


class InputError(ValueError):
    """Invalid or inconsistent fixture data."""


def parse_json(text: str) -> Any:
    def reject_constant(value: str) -> Any:
        raise InputError(f"Non-standard JSON constant: {value}")

    def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                raise InputError(f"Duplicate JSON key: {key}")
            obj[key] = value
        return obj

    def finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise InputError("Number outside supported floating-point range")
        return number

    return json.loads(text, parse_constant=reject_constant, parse_float=finite_float,
                      object_pairs_hook=unique_keys)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = parse_json(line)
                if not isinstance(row, dict):
                    raise InputError("Expected a JSON object")
                rows.append(row)
            except ValueError as exc:
                raise InputError(f"{path}:{line_no}: {exc}") from exc
    return rows


def indexed(rows: Iterable[dict[str, Any]], kind: str) -> dict[str, dict[str, Any]]:
    result = {}
    for row in rows:
        key = row.get("id")
        if not isinstance(key, str) or not key.strip():
            raise InputError(f"{kind}: each row requires a non-empty string id")
        if key in result:
            raise InputError(f"{kind}: duplicate id {key!r}")
        result[key] = row
    if not result:
        raise InputError(f"{kind}: no rows")
    return result


def render_prompts(template: str, cases: Iterable[dict[str, Any]]) -> list[dict[str, str]]:
    result = []
    for key, row in indexed(cases, "cases").items():
        values = row.get("variables", {})
        if not isinstance(values, dict) or not all(isinstance(v, str) for v in values.values()):
            raise InputError(f"{key}: variables must be a mapping of strings")
        try:
            rendered = Template(template).substitute(values)
        except (KeyError, ValueError) as exc:
            raise InputError(f"{key}: invalid or missing template variable: {exc}") from exc
        result.append({"id": key, "prompt": rendered})
    return result


def pointer_tokens(pointer: str) -> list[str]:
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise InputError(f"Invalid JSON pointer: {pointer!r}")
    tokens = []
    for raw_token in pointer[1:].split("/"):
        token = raw_token.replace("~1", "/").replace("~0", "~")
        # A tilde must be followed by exactly one valid escape symbol.
        i = 0
        while i < len(raw_token):
            if raw_token[i] == "~":
                if i + 1 >= len(raw_token) or raw_token[i + 1] not in "01":
                    raise InputError(f"Invalid JSON pointer escape: {pointer!r}")
                i += 2
            else:
                i += 1
        tokens.append(token)
    return tokens


def json_pointer(value: Any, pointer: str) -> Any:
    """Resolve RFC 6901 JSON pointers without executing expressions."""
    for token in pointer_tokens(pointer):
        if isinstance(value, dict):
            value = value[token]
        elif isinstance(value, list):
            if not token.isascii() or not token.isdigit() or (len(token) > 1 and token[0] == "0"):
                raise KeyError(token)
            try:
                value = value[int(token)]
            except (IndexError, ValueError) as exc:
                raise KeyError(token) from exc
        else:
            raise KeyError(token)
    return value


_TYPES = {
    "string": lambda x: isinstance(x, str),
    "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
    "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
    "boolean": lambda x: isinstance(x, bool),
    "null": lambda x: x is None,
    "object": lambda x: isinstance(x, dict),
    "array": lambda x: isinstance(x, list),
}


def json_equal(a: Any, b: Any) -> bool:
    """Compare JSON values without treating true as 1."""
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(json_equal(a[k], b[k]) for k in a)
    return a == b


def check_response(text: str, assertions: Any) -> list[dict[str, Any]]:
    """Evaluate explicit assertions; no code execution or network access."""
    if not isinstance(assertions, list) or not assertions:
        raise InputError("Each case requires at least one assertion")
    checks = []
    parsed = None
    parse_failed = False
    parsed_once = False
    for assertion in assertions:
        if not isinstance(assertion, dict):
            raise InputError("An assertion must be an object")
        op = assertion.get("op")
        if not isinstance(op, str):
            raise InputError("Assertion op must be a string")
        allowed = {
            "contains": {"op", "value"},
            "not_contains": {"op", "value"},
            "equals": {"op", "value"},
            "json_valid": {"op"},
            "json_exists": {"op", "path"},
            "json_type": {"op", "path", "value"},
            "json_equals": {"op", "path", "value"},
        }
        if op not in allowed or set(assertion) != allowed[op]:
            raise InputError(f"Invalid assertion shape: {op}")
        val = assertion.get("value")
        if op in {"contains", "not_contains", "equals"}:
            if not isinstance(val, str) or (op != "equals" and not val):
                raise InputError(f"{op}: expected a string value (non-empty for contains)")
            passed = val in text if op == "contains" else val not in text if op == "not_contains" else text == val
        else:
            if not parsed_once:
                parsed_once = True
                try:
                    parsed = parse_json(text)
                except (ValueError, RecursionError):
                    parse_failed = True
            if op == "json_valid":
                passed = not parse_failed
            else:
                path = assertion["path"]
                if not isinstance(path, str):
                    raise InputError(f"{op}: path must be a JSON pointer string")
                pointer_tokens(path)  # validate all segments, even for malformed responses
                if op == "json_type" and (not isinstance(val, str) or val not in _TYPES):
                    raise InputError(f"Unsupported JSON type: {val!r}")
                try:
                    if parse_failed:
                        raise KeyError(path)
                    actual = json_pointer(parsed, path)
                    passed = True if op == "json_exists" else _TYPES[val](actual) if op == "json_type" else json_equal(actual, val)
                except KeyError:
                    passed = False
        checks.append({"op": op, "path": assertion.get("path"), "passed": passed})
    return checks


def evaluate(cases: Iterable[dict[str, Any]], responses: Iterable[dict[str, Any]]) -> dict[str, Any]:
    cases_by_id = indexed(cases, "cases")
    # Empty response files intentionally yield all-missing failures.
    response_rows = list(responses)
    responses_by_id = indexed(response_rows, "responses") if response_rows else {}
    extras = sorted(responses_by_id.keys() - cases_by_id.keys())
    if extras:
        raise InputError(f"Unexpected response ids: {', '.join(extras)}")
    rows = []
    for key, case in cases_by_id.items():
        assertions = case.get("assertions")
        if key not in responses_by_id:
            check_response("", assertions)  # validate fixture even when a response is missing
            rows.append({"id": key, "passed": False, "reason": "missing_response", "checks": []})
            continue
        text = responses_by_id[key].get("text")
        if not isinstance(text, str):
            raise InputError(f"{key}: response text must be a string")
        checks = check_response(text, assertions)
        rows.append({"id": key, "passed": all(item["passed"] for item in checks), "checks": checks})
    passed = sum(row["passed"] for row in rows)
    return {"passed": passed, "failed": len(rows) - passed, "total": len(rows), "cases": rows}


def _price(value: Any) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise InputError("Prices must be finite non-negative decimals")
    try:
        price = Decimal(str(value))
    except InvalidOperation as exc:
        raise InputError("Invalid unit price") from exc
    if not price.is_finite() or price < 0:
        raise InputError("Prices must be finite non-negative decimals")
    return price


def estimate_cost(usage: Iterable[dict[str, Any]], rates: Any) -> dict[str, Any]:
    """Estimate text token costs. All rates are user-supplied per million tokens."""
    if not isinstance(rates, dict) or not rates:
        raise InputError("Rates must be a non-empty model-to-price mapping")
    buckets = {}
    for model, rate in rates.items():
        if not isinstance(rate, dict) or set(rate) != {"input", "output"}:
            raise InputError(f"{model}: expected input and output prices")
        buckets[model] = (_price(rate["input"]), _price(rate["output"]))
    counts: dict[str, dict[str, int]] = {}
    for row in usage:
        model = row.get("model")
        if not isinstance(model, str) or model not in buckets:
            raise InputError(f"Unknown model: {model!r}")
        for field in ("input_tokens", "output_tokens"):
            if type(row.get(field)) is not int or row[field] < 0:
                raise InputError(f"{model}: {field} must be a non-negative integer")
        count = counts.setdefault(model, {"input_tokens": 0, "output_tokens": 0})
        for field in count:
            count[field] += row[field]
    models = []
    total = Decimal(0)
    for model, count in sorted(counts.items()):
        pin, pout = buckets[model]
        cost = (count["input_tokens"] * pin + count["output_tokens"] * pout) / Decimal(1_000_000)
        models.append({"model": model, **count, "estimated_cost": format(cost, "f")})
        total += cost
    return {"estimated_total": format(total, "f"), "models": models}
