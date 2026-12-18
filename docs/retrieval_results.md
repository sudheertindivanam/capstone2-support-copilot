# Retrieval evaluation (Step 5)

20 golden questions, top 5 results. Run: `python src/evaluate_retrieval.py`

| Chunks | Method | Model | Doc Hit@5 | Doc MRR | Section Hit@5 |
|---|---|---|---|---|---|
| fixed | keyword | - | 95% | 0.83 | 30% |
| fixed | vector | nomic | 100% | 0.92 | 45% |
| fixed | vector | qwen | 100% | 0.97 | 55% |
| fixed | hybrid | nomic | 100% | 0.97 | 30% |
| fixed | hybrid | qwen | 100% | 0.97 | 35% |
| section | keyword | - | 95% | 0.71 | 55% |
| section | vector | nomic | 100% | 0.89 | 80% |
| **section** | **vector** | **qwen** | **100%** | **0.91** | **95%** |
| section | hybrid | nomic | 100% | 0.86 | 60% |
| section | hybrid | qwen | 100% | 0.88 | 80% |

**Decision:** section-aware chunks + vector search + qwen3-embedding:4b is the default.

- Every setup finds the right document; Section Hit@5 (citing the exact section) is what separates them.
- Section-aware chunking beats fixed-size by a wide margin (95% vs 55% at best).
- The larger embedding model adds 15 points over nomic (3 more questions).
- Hybrid search scored lower: generic keywords pulled in wrong sections.
- Caveat: 20 questions, so each question is 5 points.
