"""Score saved eval results with deterministic rule checks (no model needed, instant).

Usage: uv run python evals/score_rules.py [results file]   (default: newest run in evals/results)
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

import yaml

EVALS_DIR = Path(__file__).parent
RESULTS_DIR = EVALS_DIR / "results"


def mentioned(item, answer: str) -> bool:
    """An item is a word/number, or a list meaning "one of these". Compared as lowercase text."""
    options = item if isinstance(item, list) else [item]
    return any(str(option).lower() in answer for option in options)


def check(case: dict, result: dict) -> list[str]:
    """Return the list of failed checks for one result (empty list = pass)."""
    if result["error"]:
        return [f"error: {result['error']}"]
    answer = result["answer"].lower()
    used = set(result["tools_used"])
    failures = []
    for tool in case.get("expect_tools", []):
        if tool not in used:
            failures.append(f"missing tool {tool}")
    for tool in case.get("forbid_tools", []):
        if tool in used:
            failures.append(f"forbidden tool {tool}")
    for item in case.get("must_mention", []):
        if not mentioned(item, answer):
            failures.append(f"missing mention {item}")
    for item in case.get("must_not_mention", []):
        if mentioned(item, answer):
            failures.append(f"forbidden mention {item}")
    if "expect_ticket" in case:
        created = bool(result["created_tickets"])
        if created != case["expect_ticket"]:
            failures.append(f"ticket created={created}, expected {case['expect_ticket']}")
    return failures


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else max(RESULTS_DIR.glob("run_*.json"))
    results = json.loads(path.read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in yaml.safe_load((EVALS_DIR / "cases.yaml").read_text(encoding="utf-8"))}

    passed = 0
    per_group = defaultdict(lambda: [0, 0])  # group -> [passed, total]
    for result in results:
        failures = check(cases[result["id"]], result)
        ok = not failures
        passed += ok
        per_group[result["group"]][0] += ok
        per_group[result["group"]][1] += 1
        print(f"{'PASS' if ok else 'FAIL'}  {result['id']:<35} {'; '.join(failures)}")

    print(f"\nRule score: {passed}/{len(results)} = {passed / len(results):.0%}   ({path.name})")
    for group, (ok, total) in sorted(per_group.items()):
        print(f"  {group:<12} {ok}/{total}")

    seconds = [r["seconds"] for r in results]
    print(f"\nAverage time per case: {sum(seconds) / len(seconds):.1f} s (min {min(seconds)} s, max {max(seconds)} s)")

    repeats = sorted({r["repeat"] for r in results})
    if len(repeats) > 1:
        print("\nScore per repeat:")
        for repeat in repeats:
            run = [r for r in results if r["repeat"] == repeat]
            ok = sum(not check(cases[r["id"]], r) for r in run)
            print(f"  repeat {repeat}: {ok}/{len(run)}")
        print("\nCases that did not pass every time:")
        for case_id in cases:
            runs = [r for r in results if r["id"] == case_id]
            ok = sum(not check(cases[case_id], r) for r in runs)
            if runs and ok < len(runs):
                print(f"  {case_id:<35} passed {ok}/{len(runs)}")


if __name__ == "__main__":
    main()
