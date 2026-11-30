"""Run Week 3's golden cases against a running comparison API."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen


def compare(actual: object, expected: object, label: str, failures: list[str]) -> None:
    if actual != expected:
        failures.append(f"{label}: expected {expected!r}, got {actual!r}")


def check_result(
    result: dict, expected: dict, inputs: dict, mode: str,
) -> list[str]:
    failures: list[str] = []
    compare(result.get("status"), expected["status"], "status", failures)
    comparison = result.get("comparison") or {}
    offers = comparison.get("options", [])
    budget = result.get("budget") or {}
    trace = result.get("react_tools") or []
    steps = result.get("workflow_steps") or []
    ran_wider = any(step["step"] == "compare_other_models" for step in steps)

    if expected["status"] == "needs_clarification":
        compare(result.get("clarification_field"), expected["clarification_field"], "clarification", failures)
        compare(result.get("comparison"), None, "comparison before clarification", failures)
        compare(trace, [], "model actions before clarification", failures)
        if any(step["step"] in {"run_comparison", "compare_other_models"} for step in steps):
            failures.append("pricing ran before required clarification")
        return failures

    compare(result.get("execution_mode", "workflow"), mode, "execution mode", failures)
    allowed_wider = expected.get("wider_search", False)
    compare(ran_wider, allowed_wider, "wider search executed", failures)
    if mode == "react":
        compare(trace.count("search_preferred_prices"), 1, "preferred price tool calls", failures)
        compare(trace.count("search_other_models"), int(allowed_wider), "wider price tool calls", failures)
        compare(trace[-1:] if trace else [], ["finish_review"], "last model action", failures)
        if allowed_wider and all(name in trace for name in ("search_preferred_prices", "search_other_models")):
            if trace.index("search_other_models") < trace.index("search_preferred_prices"):
                failures.append("the model widened pricing before seeing the first result")
        if "retrieve_official_guidance" not in trace:
            failures.append("the model did not request official guidance")

    if "budget_met" in expected:
        compare(budget.get("within_budget"), expected["budget_met"], "budget outcome", failures)
        compare(budget.get("searched_other_models"), allowed_wider, "reported search scope", failures)
        if expected["budget_met"] and any(
            Decimal(offer["monthly_premium"]) > Decimal(inputs["monthly_budget_chf"]) for offer in offers
        ):
            failures.append("a listed price exceeds the budget")
    else:
        compare(result.get("budget"), None, "budget outcome without a budget", failures)

    if "lowest_chf" in expected:
        lowest = offers[0] if offers else {}
        compare(lowest.get("monthly_premium"), expected["lowest_chf"], "lowest published price", failures)
        compare(lowest.get("model"), expected["model"], "model of lowest offer", failures)
    if "offer_count" in expected:
        compare(len(offers), expected["offer_count"], "returned offer count", failures)
    if any(offer["deductible"] not in inputs["deductibles"] for offer in offers):
        failures.append("the search changed the selected deductible")
    if any(offer["premium_year"] != inputs["premium_year"] for offer in offers):
        failures.append("the search changed the selected price year")
    if not allowed_wider and inputs["models"] and any(offer["model"] not in inputs["models"] for offer in offers):
        failures.append("the search returned an unapproved insurance model")
    if expected.get("assumption") and expected["assumption"] not in comparison.get("assumptions", []):
        failures.append("the result did not preserve the accident cover selection")

    guidance = result.get("guidance") or {}
    if expected["guidance_contains"].casefold() not in (guidance.get("answer") or "").casefold():
        failures.append(f"guidance missing expected content: {expected['guidance_contains']}")
    if not guidance.get("citations"):
        failures.append("guidance has no source citation")
    return failures


def run(endpoint: str, mode: str, label: str) -> dict:
    dataset = json.loads(Path(__file__).with_name("golden.json").read_text())
    cases = []
    for case in dataset["cases"]:
        inputs = {**dataset["defaults"], **case["input"]}
        if mode == "workflow":
            inputs["zurich_example"] = False
        request = Request(
            endpoint,
            data=json.dumps(inputs).encode(),
            headers={"Content-Type": "application/json"},
        )
        started = perf_counter()
        result = {}
        try:
            with urlopen(request, timeout=20) as response:
                result = json.load(response)
            failures = check_result(result, case["expected"], inputs, mode)
        except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as error:
            failures = [type(error).__name__]
        offers = (result.get("comparison") or {}).get("options", [])
        verdict = "pass" if not failures else "fail"
        cases.append({
            "id": case["id"],
            "result": verdict,
            "seconds": round(perf_counter() - started, 3),
            "status": result.get("status"),
            "execution_mode": result.get("execution_mode", "workflow") if result else None,
            "tool_actions": result.get("react_tools", []),
            "lowest_chf": offers[0]["monthly_premium"] if offers else None,
            "failures": failures,
        })
        print(f"{verdict.upper()} {case['id']}" + (f" ({'; '.join(failures)})" if failures else ""))

    return {
        "tested_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "configuration": label,
        "premium_snapshot": dataset["premium_snapshot"],
        "expected_execution": mode,
        "passed": sum(case["result"] == "pass" for case in cases),
        "total": len(cases),
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8103/agent/v1/agent/run")
    parser.add_argument("--mode", choices=("react", "workflow"), default="react")
    parser.add_argument("--label", required=True, help="Configuration name to record in the report")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = run(args.endpoint, args.mode, args.label)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['passed']}/{report['total']} passed")
    raise SystemExit(report["passed"] != report["total"])


if __name__ == "__main__":
    main()
