# CareerPilot AI — Retrieval & Explanation Evaluation Report

- **Generated at:** 2026-12-03T05:48:50.705896+00:00
- **Dataset:** 126 demo jobs, 9 labelled benchmark queries
- **Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2`

## Retrieval Comparison

| Method | P@5 | P@10 | R@5 | R@10 | NDCG@5 | NDCG@10 | MRR |
|---|---:|---:|---:|---:|---:|---:|---:|
| keyword | 0.5556 | 0.5333 | 0.3265 | 0.6235 | 0.7018 | 0.7241 | 0.8519 |
| semantic | 0.6000 | 0.5000 | 0.3553 | 0.5884 | 0.6932 | 0.7186 | 0.8556 |
| hybrid | 0.6000 | 0.5000 | 0.3581 | 0.5856 | 0.7242 | 0.7274 | 0.8556 |

## Explanation Quality (Deterministic Grounding Checks)

- **Explanations Evaluated:** 18
- **Groundedness Rate:** 100.00%
- **Correctness Rate:** 100.00%
- **Completeness Rate:** 100.00%
- **Unsupported Claim Rate:** 0.00%

> Offline benchmark evaluated on labelled demo queries and demo jobs. Metrics are computed deterministically from actual retrieval outputs.