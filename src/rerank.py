"""Rerank search results with a cross-encoder: read the question and each chunk together, keep the best few."""
import sys
import time
from functools import lru_cache

import torch
from sentence_transformers import CrossEncoder

from search import search, show, vector_search

RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
CANDIDATES = 20   # how many search results the reranker re-sorts


@lru_cache(maxsize=1)
def get_reranker():
    """Load the reranker once and reuse it (loading takes seconds; scoring takes milliseconds)."""
    device = "cuda" if torch.cuda.is_available() else "cpu"
    reranker = CrossEncoder(RERANK_MODEL, max_length=512, device=device)
    if device == "cuda":   # half precision: about half the GPU memory, practically the same accuracy
        reranker.half() if isinstance(reranker, torch.nn.Module) else reranker.model.half()
    return reranker


def rerank(question, chunks, top_n=5):
    """Score every (question, chunk) pair together; return the top_n best, highest score first."""
    if not chunks:
        return []
    scores = get_reranker().predict([(question, chunk["text"]) for chunk in chunks])
    ranked = sorted(zip(chunks, scores), key=lambda pair: pair[1], reverse=True)[:top_n]
    return [{**chunk, "score": float(score)} for chunk, score in ranked]


def search_reranked(question, model="qwen", strategy="section", top_n=5, candidates=CANDIDATES, include_archived=False):
    """Fast, wide search for `candidates` chunks, then the reranker picks the best `top_n`."""
    return rerank(question, vector_search(question, model, strategy, candidates, include_archived), top_n)


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "I want to cancel this account and get a refund. What am I entitled to?"
    print(f"Question: {question}")
    show("Search only (top 5)", search(question))

    started = time.time()
    search_reranked(question)
    print(f"\nFirst reranked search (includes loading the reranker): {time.time() - started:.1f} s")

    started = time.time()
    results = search_reranked(question)
    print(f"Second reranked search (model already loaded): {time.time() - started:.2f} s")
    show("Search top 20 -> reranker -> top 5", results)
