"""Score every search setup against the golden questions: does the right source come back?"""
import csv
import re

from db import PROJECT_ROOT
from rerank import search_reranked
from search import hybrid_search, keyword_search, vector_search

GOLDEN = PROJECT_ROOT / "docs/course_brief/Capstone2_Customer_Knowledge_Support_Dataset_v2/developer_aid/golden_questions_responses.csv"
OUTPUT = PROJECT_ROOT / "data/eval/retrieval_details.csv"
K = 5
SOURCE = re.compile(r"(DOC-\d{3})(?:\s+(\d+(?:\.\d+)*))?")
SETUPS = [("keyword", None), ("vector", "nomic"), ("vector", "qwen"), ("hybrid", "nomic"), ("hybrid", "qwen"),
          ("rerank", "nomic"), ("rerank", "qwen")]


def expected_sources(text):
    """'DOC-002 2.3; DOC-004 3; structured ...' -> [('DOC-002', '2.3'), ('DOC-004', '3')]"""
    return SOURCE.findall(text)


def run(method, model, question, strategy):
    if method == "keyword":
        return keyword_search(question, strategy, K)
    if method == "vector":
        return vector_search(question, model, strategy, K)
    if method == "rerank":
        return search_reranked(question, model, strategy, top_n=K)
    return hybrid_search(question, model, strategy, K)


def section_matches(found, expected):
    """Section 3 matches 3, 3.1, 3.2 ...; no expected section matches anything."""
    return not expected or found == expected or found.startswith(expected + ".")


def section_hit(hits, expected):
    return any(h["document_id"] == doc and section_matches(h["section"], sec) for h in hits for doc, sec in expected)


def main():
    with open(GOLDEN, encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    scored = [c for c in cases if expected_sources(c["expected_sources"])]
    skipped = [c["case_id"] for c in cases if c not in scored]
    print(f"{len(scored)} questions scored. Skipped (no document expected): {', '.join(skipped) or 'none'}\n")
    print(f"{'Chunks':<8} {'Method':<8} {'Model':<6} {'Doc Hit@5':>10} {'Doc MRR':>8} {'Section Hit@5':>14} {'Section Hit@3':>14}")

    details = []
    for strategy in ("fixed", "section"):
        for method, model in SETUPS:
            doc_hits = hits5 = hits3 = rr_total = 0
            for case in scored:
                expected = expected_sources(case["expected_sources"])
                expected_docs = {doc for doc, _ in expected}
                hits = run(method, model, case["user_question"], strategy)
                first = next((rank for rank, h in enumerate(hits, start=1) if h["document_id"] in expected_docs), None)
                hit5, hit3 = section_hit(hits, expected), section_hit(hits[:3], expected)
                doc_hits += first is not None
                rr_total += 1 / first if first else 0
                hits5 += hit5
                hits3 += hit3
                details.append({
                    "case_id": case["case_id"], "chunks": strategy, "method": method, "model": model or "-",
                    "expected": case["expected_sources"], "first_correct_rank": first or "",
                    "section_hit5": hit5, "section_hit3": hit3,
                    "found": "; ".join(f"{h['document_id']} {h['section']}" for h in hits),
                })
            n = len(scored)
            print(f"{strategy:<8} {method:<8} {model or '-':<6} {doc_hits / n:>10.0%} {rr_total / n:>8.2f} "
                  f"{hits5 / n:>14.0%} {hits3 / n:>14.0%}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=details[0].keys())
        writer.writeheader()
        writer.writerows(details)
    print(f"\nPer-question details saved to {OUTPUT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
