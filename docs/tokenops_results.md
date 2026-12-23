# TokenOps: send everything vs. send only what is relevant

Measured 22 Dec 2026 with `python src/tokenops.py` (qwen3.6:27b on a local RTX 3090 Ti, 5 golden questions: G01, G02, G05, G09, G10).

| Context sent to the LLM | Avg prompt tokens | Avg seconds | Decisions right |
|---|---|---|---|
| All 98 current policy chunks | 8,832 | 33.8 | 5/5 |
| Top 5 retrieved chunks (copilot default) | 1,127 | 5.8 | 5/5 |

- Retrieval cuts prompt tokens by **87%** and answer time by about **83%**, with the same decisions on these questions.
- At larger document volumes, sending everything would not fit in the model's context window at all.

Limits: 5 questions only, and only the decision state was compared, not the quality of the answer text. Time depends on this hardware.
