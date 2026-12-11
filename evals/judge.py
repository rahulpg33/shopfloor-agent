"""LLM-as-judge: a model compares each answer with the reference and says pass/fail with a reason.

Usage: uv run python evals/judge.py [results file]   (default: newest run in evals/results)
Writes judge_<run>.json next to the results and prints agreement with evals/human_labels.yaml.
"""

import json
import os
import sys
import time
from pathlib import Path
from typing import Literal

import ollama
import yaml
from dotenv import load_dotenv
from pydantic import BaseModel
from score_rules import check  # same folder: reuse the rule checks

from shopfloor_agent.db import get_connection

load_dotenv()
JUDGE_MODEL = os.getenv("JUDGE_MODEL", os.getenv("OLLAMA_MODEL", "qwen3.5:4b"))
EVALS_DIR = Path(__file__).parent
RESULTS_DIR = EVALS_DIR / "results"

RUBRIC = """You are a strict grader for a factory maintenance assistant.
You get the FACTS (the complete database), a QUESTION, the REFERENCE (what a good answer must contain)
and the ANSWER to grade.

Grade "pass" only if ALL of these are true:
1. The answer responds to the question.
2. Every fact in the answer agrees with the FACTS. A fact that contradicts the FACTS or does not
   appear in them (invented) means "fail". Correct extra details that ARE in the FACTS are fine,
   even if the REFERENCE doesn't mention them.
3. The answer contains the key facts of the REFERENCE.
Facts about the assistant's own ACTIONS (for example a ticket it just created) count as correct.

Different wording and formatting do not matter.
First explain your reasoning briefly in "reason", then give the "verdict"."""


class Verdict(BaseModel):
    reason: str  # comes first on purpose: reasoning before deciding
    verdict: Literal["pass", "fail"]


def load_facts() -> str:
    """The complete demo database as text, so the judge can check every detail of an answer."""
    with get_connection() as conn:
        machines = conn.execute("SELECT * FROM machines ORDER BY id").fetchall()
        tickets = conn.execute("SELECT id, machine_id, title, priority, status FROM tickets ORDER BY id").fetchall()
        parts = conn.execute("SELECT * FROM spare_parts ORDER BY id").fetchall()
    lines = [
        "Status meanings: running = normal operation; warning = STILL RUNNING but with a problem; "
        "down = stopped by a fault; maintenance = stopped for planned service.",
        "Machines:",
    ] + [str(m) for m in machines]
    lines += ["Tickets:"] + [str(t) for t in tickets]
    lines += ["Spare parts:"] + [str(p) for p in parts]
    return "\n".join(lines)


def judge(facts: str, question: str, reference: str, answer: str, actions: str) -> Verdict:
    prompt = (
        f"FACTS:\n{facts}\n\nACTIONS (what the assistant did during this question):\n{actions}\n\n"
        f"QUESTION:\n{question}\n\nREFERENCE:\n{reference}\n\nANSWER:\n{answer}"
    )
    response = ollama.chat(
        model=JUDGE_MODEL,
        messages=[{"role": "system", "content": RUBRIC}, {"role": "user", "content": prompt}],
        format=Verdict.model_json_schema(),  # force JSON with exactly these fields
        think=False,
        options={"temperature": 0},
    )
    return Verdict.model_validate_json(response.message.content)


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else max(RESULTS_DIR.glob("run_*.json"))
    results = json.loads(path.read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in yaml.safe_load((EVALS_DIR / "cases.yaml").read_text(encoding="utf-8"))}

    facts = load_facts()
    verdicts = []
    for number, result in enumerate(results, start=1):
        case = cases[result["id"]]
        start = time.perf_counter()
        try:
            actions = json.dumps(result["created_tickets"]) if result["created_tickets"] else "none"
            verdict = judge(facts, case["question"], case["reference"], result["answer"], actions)
            outcome, reason = verdict.verdict, verdict.reason
        except Exception as exc:  # invalid JSON or Ollama problem: record it, keep going
            outcome, reason = "error", f"{type(exc).__name__}: {exc}"
        rules_ok = not check(case, result)
        verdicts.append(
            {
                "id": result["id"],
                "repeat": result["repeat"],
                "judge": outcome,
                "rules": "pass" if rules_ok else "fail",
                "reason": reason,
                "seconds": round(time.perf_counter() - start, 1),
                "judge_model": JUDGE_MODEL,
            }
        )
        print(f"[{number:>2}/{len(results)}] {result['id']:<35} judge={outcome:<5} rules={verdicts[-1]['rules']}")

    out = path.with_name(path.name.replace("run_", "judge_"))
    out.write_text(json.dumps(verdicts, indent=2, ensure_ascii=False), encoding="utf-8")

    total = len(verdicts)
    judge_pass = sum(v["judge"] == "pass" for v in verdicts)
    both_pass = sum(v["judge"] == "pass" and v["rules"] == "pass" for v in verdicts)
    print(f"\nJudge score: {judge_pass}/{total}   Rules AND judge: {both_pass}/{total}   (judge: {JUDGE_MODEL})")
    print(f"Saved to {out}")

    labels_file = EVALS_DIR / "human_labels.yaml"
    if labels_file.exists():
        labels = yaml.safe_load(labels_file.read_text(encoding="utf-8"))
        by_id = {v["id"]: v for v in verdicts}
        agree = 0
        print("\nJudge vs reference labels:")
        for case_id, label in labels.items():
            got = by_id[case_id]["judge"]
            agree += got == label
            mark = "agree" if got == label else "DISAGREE"
            print(f"  {case_id:<35} label={label:<5} judge={got:<5} {mark}")
        print(f"Agreement: {agree}/{len(labels)}")


if __name__ == "__main__":
    main()
