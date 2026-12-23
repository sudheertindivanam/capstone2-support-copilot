"""TokenOps: what does sending ONLY the relevant policy text save, compared with sending all of it?"""
import csv

from psycopg.rows import dict_row

from answer import SYSTEM_PROMPT, build_prompt, call_llm
from customer_context import GOLDEN, facts_for_prompt, get_customer_context
from db import PROJECT_ROOT, get_connection
from guardrails import apply_rules
from search import COLUMNS, search

CASES = ["G01", "G02", "G05", "G09", "G10"]
OUTPUT = PROJECT_ROOT / "data/eval/tokenops.csv"


def all_current_chunks():
    """The 'send everything' baseline: every CURRENT section chunk."""
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"SELECT {COLUMNS} FROM chunks WHERE strategy = 'section' AND status = 'CURRENT' ORDER BY chunk_id")
        return cur.fetchall()


def run(case, chunks):
    context = get_customer_context(case["account_id"], case["customer_id"] or None) if case["account_id"] else None
    facts = facts_for_prompt(context) if context else "No account selected."
    result, usage = call_llm(SYSTEM_PROMPT, build_prompt(case["user_question"], chunks, facts))
    decision, _ = apply_rules(result["decision"], case["user_question"], context)
    return decision, usage


if __name__ == "__main__":
    with open(GOLDEN, encoding="utf-8") as f:
        cases = {c["case_id"]: c for c in csv.DictReader(f)}
    everything = all_current_chunks()
    print(f"Full context = {len(everything)} chunks, minimised = top 5 chunks")
    print("Loading the model (warm-up call)...")
    run(cases[CASES[0]], everything[:1])

    rows = []
    for case_id in CASES:
        case = cases[case_id]
        expected = case["expected_decision"].replace("HUMAN_APPROVAL", "HUMAN_REVIEW")
        for mode, chunks in (("full", everything), ("top5", search(case["user_question"], k=5))):
            decision, usage = run(case, chunks)
            rows.append({"case": case_id, "mode": mode, "decision": decision, "expected": expected, **usage})
            print(f"  {case_id}  {mode:<5} prompt {usage['prompt_tokens']:>6}  output {usage['output_tokens']:>4}"
                  f"  {usage['seconds']:>5}s  {decision} (expected {expected})")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print("\nAverage per question:")
    averages = {}
    for mode in ("full", "top5"):
        picked = [r for r in rows if r["mode"] == mode]
        averages[mode] = sum(r["prompt_tokens"] for r in picked) / len(picked)
        seconds = sum(r["seconds"] for r in picked) / len(picked)
        right = sum(r["decision"] == r["expected"] for r in picked)
        print(f"  {mode:<5} {averages[mode]:>6.0f} prompt tokens  {seconds:>5.1f}s  decisions right: {right}/{len(picked)}")
    print(f"\nPrompt tokens saved by minimising: {1 - averages['top5'] / averages['full']:.0%}")
