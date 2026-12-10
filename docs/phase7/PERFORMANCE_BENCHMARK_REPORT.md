# Phase 7.4 — Performance Benchmark Report

Machine-readable measurements: [`performance_benchmarks.json`](performance_benchmarks.json)

> **Scope Note:** All measurements were recorded locally on Windows (single-node PostgreSQL 16 + local CPU `all-MiniLM-L6-v2`) and do not represent multi-user production-scale capacity.

## Measured Latencies & Bundle Sizes

| Operation | Mode / Runs | Min | Median | p95 | Max |
|---|---|---:|---:|---:|---:|
| Cold embedding model init (`all-MiniLM-L6-v2`) | Cold (1 run) | — | 492.43 ms | — | 492.43 ms |
| Warm single-query embedding | Warm (15 runs) | 7.08 ms | 10.75 ms | 28.76 ms | 28.76 ms |
| Resume parse & job match (DOCX) | Warm (15 runs) | 12.50 ms | 15.28 ms | 58.76 ms | 58.76 ms |
| Knowledge base indexing (4 sample docs, 13 chunks) | Warm model (5 runs) | 495.14 ms | 570.51 ms | 698.77 ms | 698.77 ms |
| Hybrid semantic search (`top_k=4`) | Warm (20 runs) | 19.99 ms | 21.53 ms | 25.38 ms | 25.38 ms |
| Live FastAPI + PostgreSQL `GET /api/health` | 15 runs | 5.09 ms | 5.71 ms | 406.38 ms | 406.38 ms |
| Live FastAPI + PostgreSQL `GET /api/dashboard/summary` | 15 runs | 28.01 ms | 36.02 ms | 294.54 ms | 294.54 ms |
| Live FastAPI + PostgreSQL `GET /api/conversations` | 15 runs | 5.41 ms | 7.32 ms | 309.05 ms | 309.05 ms |

*Note:* The elevated single-sample `p95`/`max` on HTTP calls reflects the first connection pool warmup request on localhost; warm medians stay under `37 ms`.

### Frontend Production Build (`vite build`)

- `index-BDRXkLRw.css`: `20.97 KB` (`21,475` bytes; `4.39 KB` gzip)
- `index-s7mc9xwq.js`: `425.14 KB` (`435,345` bytes; `128.67 KB` gzip)

