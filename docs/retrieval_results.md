# Retrieval evaluation (Steps 5 and 5b)

20 golden questions, top 5 results. Run: `python src/evaluate_retrieval.py`
Rerank = vector search for 20 candidates, then a cross-encoder (`BAAI/bge-reranker-v2-m3`) keeps the best 5.

| Chunks | Method | Model | Doc Hit@5 | Doc MRR | Section Hit@5 | Section Hit@3 |
|---|---|---|---|---|---|---|
| fixed | keyword | - | 95% | 0.83 | 30% | 10% |
| fixed | vector | nomic | 100% | 0.92 | 45% | 25% |
| fixed | vector | qwen | 100% | 0.97 | 55% | 30% |
| fixed | hybrid | nomic | 100% | 0.97 | 30% | 30% |
| fixed | hybrid | qwen | 100% | 0.97 | 35% | 30% |
| fixed | rerank | nomic | 100% | 0.94 | 40% | 30% |
| fixed | rerank | qwen | 100% | 0.94 | 40% | 35% |
| section | keyword | - | 95% | 0.71 | 55% | 35% |
| section | vector | nomic | 100% | 0.89 | 80% | 65% |
| **section** | **vector** | **qwen** | **100%** | **0.91** | **95%** | **80%** |
| section | hybrid | nomic | 100% | 0.86 | 60% | 50% |
| section | hybrid | qwen | 100% | 0.88 | 80% | 50% |
| section | rerank | nomic | 100% | 0.94 | 85% | 75% |
| section | rerank | qwen | 100% | 0.94 | 95% | 75% |

**Decision:** section-aware chunks + vector search + qwen3-embedding:4b, top 5, no reranker.

- Every setup finds the right document; Section Hit (citing the exact section) is what separates them.
- Section-aware chunking beats fixed-size by a wide margin (95% vs 55% at best).
- The larger embedding model adds 15 points over nomic.
- Hybrid search scored lower: generic keywords pulled in wrong sections.
- The reranker lifts nomic by 5–10 points (close to qwen), but adds nothing measurable on top of qwen, so it is left out of the answer path (it would cost a 2.3 GB model and GPU memory).
- Top 3 instead of top 5 would drop Section Hit from 95% to 80%, so the copilot keeps 5 chunks.
- Caveat: 20 questions, so each question is 5 points.
