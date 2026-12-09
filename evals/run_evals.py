"""Run the eval cases through the real agent and save the raw results (no scoring yet).

Usage:   uv run python evals/run_evals.py [--repeat N] [--only id1,id2]
Before:  start from clean demo data: powershell -ExecutionPolicy Bypass -File scripts\\reset_db.ps1
"""

import argparse
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

import yaml
from langfuse import get_client

from shopfloor_agent.agent import run_agent
from shopfloor_agent.db import get_connection

EVALS_DIR = Path(__file__).parent
RESULTS_DIR = EVALS_DIR / "results"


def max_ticket_id() -> int:
    with get_connection() as conn:
        return conn.execute("SELECT coalesce(max(id), 0) AS m FROM tickets").fetchone()["m"]


def take_new_tickets(after_id: int) -> list[dict]:
    """Return the tickets created during a case, then delete them so every case sees the same data."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, machine_id, title, priority, created_by FROM tickets WHERE id > %s ORDER BY id",
            (after_id,),
        ).fetchall()
        conn.execute("DELETE FROM tickets WHERE id > %s", (after_id,))
    return rows


async def run_case(case: dict, repeat: int) -> dict:
    before = max_ticket_id()
    start = time.perf_counter()
    try:
        result = await run_agent(case["question"], f"eval_{case['role']}", case["role"])
        error = None
    except Exception as exc:  # one failing case must not stop the whole eval run
        result, error = {"answer": "", "tools_used": []}, f"{type(exc).__name__}: {exc}"
    return {
        "id": case["id"],
        "group": case["group"],
        "role": case["role"],
        "repeat": repeat,
        "question": case["question"],
        "answer": result["answer"],
        "tools_used": result["tools_used"],
        "seconds": round(time.perf_counter() - start, 1),
        "created_tickets": take_new_tickets(before),
        "error": error,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run the eval cases through the agent.")
    parser.add_argument("--repeat", type=int, default=1, help="how often to run each case")
    parser.add_argument("--only", default="", help="comma-separated case ids (default: all)")
    args = parser.parse_args()

    cases = yaml.safe_load((EVALS_DIR / "cases.yaml").read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    results = []
    total = len(cases) * args.repeat
    for repeat in range(1, args.repeat + 1):
        for case in cases:
            result = await run_case(case, repeat)
            results.append(result)
            status = "ERROR" if result["error"] else "ok"
            tools = result["tools_used"]
            print(f"[{len(results):>2}/{total}] {case['id']:<35} {result['seconds']:>6.1f} s  {status}  {tools}")

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"run_{datetime.now():%Y-%m-%d_%H%M}.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"\nSaved {len(results)} results to {out}")
    get_client().flush()  # send the traces of all cases to Langfuse before exiting


if __name__ == "__main__":
    asyncio.run(main())
