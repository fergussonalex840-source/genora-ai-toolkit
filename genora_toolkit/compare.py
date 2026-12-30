"""Compare two recorded runs of the same suite, without exposing responses."""
from __future__ import annotations

from typing import Any, Iterable

from .core import evaluate


def compare_runs(
    cases: Iterable[dict[str, Any]],
    baseline: Iterable[dict[str, Any]],
    candidate: Iterable[dict[str, Any]],
) -> dict[str, Any]:
    """Report transitions in case pass/fail results.

    A regression is a formerly passing case that now fails. A missing
    candidate response is a failure, even when the baseline already failed.
    Both runs are evaluated against exactly the same materialized fixtures.
    """
    fixtures = list(cases)
    old = evaluate(fixtures, baseline)
    new = evaluate(fixtures, candidate)
    transitions = {"unchanged_pass": 0, "unchanged_fail": 0,
                   "regression": 0, "improvement": 0}
    details = []
    for before, after in zip(old["cases"], new["cases"]):
        if before["passed"]:
            status = "unchanged_pass" if after["passed"] else "regression"
        else:
            status = "improvement" if after["passed"] else "unchanged_fail"
        transitions[status] += 1
        details.append({
            "id": before["id"],
            "status": status,
            "baseline_passed": before["passed"],
            "candidate_passed": after["passed"],
            "baseline_missing": before.get("reason") == "missing_response",
            "candidate_missing": after.get("reason") == "missing_response",
            "candidate_failed_checks": [
                {"index": i, "op": check["op"], "path": check["path"]}
                for i, check in enumerate(after["checks"]) if not check["passed"]
            ],
        })
    return {
        "total": old["total"],
        "baseline_passed": old["passed"],
        "candidate_passed": new["passed"],
        "candidate_failed": new["failed"],
        **transitions,
        "cases": details,
    }
