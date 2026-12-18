"""Search the policy chunks: by meaning (vector), by exact words (keyword), or both (hybrid)."""
import re
import sys

from psycopg.rows import dict_row

from db import get_connection
from embeddings import embed

VECTOR_COLUMNS = {"nomic": "embedding_nomic", "qwen": "embedding_qwen"}
RRF_K = 60        # standard constant for Reciprocal Rank Fusion
CANDIDATES = 20   # results taken from each method before merging
COLUMNS = "chunk_id, document_id, title, version, status, section, text"


def _filters(include_archived):
    """Always filter by chunking strategy; skip archived documents unless asked."""
    return "strategy = %(strategy)s" + ("" if include_archived else " AND status = 'CURRENT'")


def _run(sql, params):
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def vector_search(question, model="nomic", strategy="section", k=5, include_archived=False):
    """Nearest chunks by meaning (cosine similarity)."""
    column = VECTOR_COLUMNS[model]
    vector = "[" + ",".join(str(v) for v in embed([question], model, kind="query")[0]) + "]"
    sql = f"""SELECT {COLUMNS}, 1 - ({column} <=> %(vec)s::vector) AS score
              FROM chunks WHERE {_filters(include_archived)}
              ORDER BY {column} <=> %(vec)s::vector LIMIT %(k)s"""
    return _run(sql, {"vec": vector, "strategy": strategy, "k": k})


def keyword_search(question, strategy="section", k=5, include_archived=False):
    """Chunks containing the question's words, best matches first."""
    words = re.findall(r"[A-Za-z0-9]+", question)
    if not words:
        return []
    sql = f"""SELECT {COLUMNS}, ts_rank_cd(text_search, q) AS score
              FROM chunks, to_tsquery('english', %(terms)s) AS q
              WHERE text_search @@ q AND {_filters(include_archived)}
              ORDER BY score DESC LIMIT %(k)s"""
    return _run(sql, {"terms": " | ".join(words), "strategy": strategy, "k": k})


def hybrid_search(question, model="nomic", strategy="section", k=5, include_archived=False):
    """Merge vector and keyword results with Reciprocal Rank Fusion."""
    scores, chunks = {}, {}
    for hits in (vector_search(question, model, strategy, CANDIDATES, include_archived),
                 keyword_search(question, strategy, CANDIDATES, include_archived)):
        for rank, hit in enumerate(hits, start=1):
            scores[hit["chunk_id"]] = scores.get(hit["chunk_id"], 0) + 1 / (RRF_K + rank)
            chunks[hit["chunk_id"]] = hit
    best = sorted(scores, key=scores.get, reverse=True)[:k]
    return [{**chunks[chunk_id], "score": scores[chunk_id]} for chunk_id in best]


def search(question, k=5, include_archived=False):
    """The copilot's default search, chosen by measurement in Step 5."""
    return vector_search(question, model="qwen", strategy="section", k=k, include_archived=include_archived)

def show(label, hits):
    print(f"\n{label}")
    for hit in hits:
        print(f"  {float(hit['score']):.3f}  {hit['chunk_id']:<22} {hit['status']:<9} section {hit['section']}")


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "Can a customer get a refund 40 days after purchase?"
    print(f"Question: {question}")
    show("Vector (nomic)", vector_search(question, "nomic"))
    show("Vector (qwen)", vector_search(question, "qwen"))
    show("Keyword", keyword_search(question))
    show("Hybrid (nomic + keyword)", hybrid_search(question))
    show("Hybrid, archived INCLUDED (for comparison)", hybrid_search(question, include_archived=True))
