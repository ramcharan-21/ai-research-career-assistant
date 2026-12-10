# Phase 7.2 — RAG Evaluation Report

## Retrieval Improvements Implemented (`career_assistant/rag_store.py`, `backend/app/services/rag_service.py`)

- **Hybrid Retrieval:** Combines local `all-MiniLM-L6-v2` cosine similarity (`0.80` weight) with stopword-filtered lexical overlap (`0.20` weight) over a `3 * top_k` candidate pool.
- **Similarity Thresholding & Deduplication:** Enforces `min_similarity=0.15` on semantic similarity and deduplicates normalized chunk excerpts.
- **Context Size Management:** Added `build_grounded_context(..., max_chars=3200)` wrapping every passage in `--- BEGIN UNTRUSTED EXCERPT ---` / `--- END UNTRUSTED EXCERPT ---` with `UNTRUSTED_CONTENT_POLICY`.
- **User Isolation:** Private user documents remain stored in per-user directories and isolated ChromaDB collections (`user_kb_<user_id>`), completely separate from the read-only shared sample library.

## Evaluation Dataset & Measured Comparison

- **Dataset:** [`rag_eval_dataset.json`](rag_eval_dataset.json) — **32 manually labeled queries** (`8` direct factual, `6` conceptual, `6` paraphrased, `4` multi-chunk, `3` ambiguous, `3` unanswerable, `2` adversarial).
- **Machine-Readable Results:** [`rag_evaluation_results.json`](rag_evaluation_results.json) and [`rag_evaluation_results.csv`](rag_evaluation_results.csv).

| Metric (`K=3`) | Baseline (`semantic`, `min_sim=0.0`) | Improved (`hybrid`, `min_sim=0.15`) | Change |
|---|---:|---:|---:|
| Precision@3 | 0.6786 | **0.7024** | +0.0238 |
| Recall@3 | 0.9583 | **0.9702** | +0.0119 |
| Mean Reciprocal Rank (MRR) | 0.9821 | **1.0000** | +0.0179 |
| Hit Rate@3 | 1.0000 | **1.0000** | 0.0000 |
| Unanswerable Rejection Rate | 0.7500 | 0.7500 | 0.0000 |
| Citation Integrity Rate | 1.0000 | **1.0000** | 0.0000 |
| Median Latency | 27.41 ms | 29.23 ms | +1.82 ms |
| p95 Latency | 31.78 ms | 33.86 ms | +2.08 ms |

*Conclusion:* Hybrid scoring + `min_similarity=0.15` improved Precision@3, Recall@3, and MRR (reaching `1.0000`) with under `2 ms` median latency overhead while preserving `all-MiniLM-L6-v2` locally.

