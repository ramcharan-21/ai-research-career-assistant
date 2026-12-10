"""Phase 7.4 repeatable local performance benchmark suite (cold vs warm, median & p95)."""

from __future__ import annotations

import json
import statistics
import tempfile
import time
from pathlib import Path

from chromadb.api.client import SharedSystemClient
from docx import Document

from career_assistant.career_report import generate_career_report
from career_assistant.rag_store import (
    DEFAULT_KNOWLEDGE_BASE_DIR,
    generate_embeddings,
    get_embedding_model,
    index_knowledge_directory,
    search_knowledge_base,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT_DIR / "docs" / "phase7" / "performance_benchmarks.json"


def _stats_ms(samples: list[float]) -> dict:
    ordered = sorted(samples)
    p95_idx = min(len(ordered) - 1, int(0.95 * len(ordered)))
    return {
        "runs": len(ordered),
        "min_ms": round(ordered[0], 2),
        "median_ms": round(statistics.median(ordered), 2),
        "p95_ms": round(ordered[p95_idx], 2),
        "max_ms": round(ordered[-1], 2),
    }


def main() -> None:
    # 1. Embedding model cold init vs warm encode
    t0 = time.perf_counter()
    get_embedding_model()
    cold_embed_init_ms = round((time.perf_counter() - t0) * 1000, 2)

    warm_encode_samples = []
    for _ in range(15):
        ts = time.perf_counter()
        generate_embeddings(["Compare RAG evaluation metrics and FastAPI scalability."])
        warm_encode_samples.append((time.perf_counter() - ts) * 1000)

    # 2. Resume parsing + matching latency
    resume_samples = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        docx_path = tmp / "bench_resume.docx"
        doc = Document()
        for line in [
            "Benchmark Candidate",
            "bench@example.com",
            "Skills",
            "Python, FastAPI, PostgreSQL, Docker, Scikit-learn, Pandas, Git",
            "Projects",
            "Vector Search Service",
            "- Built semantic retrieval pipeline using Python, FastAPI, and ChromaDB.",
        ]:
            doc.add_paragraph(line)
        doc.save(docx_path)

        jd = "AI Engineer requiring Python, FastAPI, PostgreSQL, Docker, ChromaDB, Machine Learning."
        for _ in range(15):
            ts = time.perf_counter()
            res = generate_career_report(str(docx_path), jd)
            assert res["success"]
            resume_samples.append((time.perf_counter() - ts) * 1000)

        # 3. Document indexing latency (4 sample documents)
        index_samples = []
        for idx in range(5):
            store_dir = tmp / f"store_{idx}"
            ts = time.perf_counter()
            idx_res = index_knowledge_directory(
                knowledge_base_dir=DEFAULT_KNOWLEDGE_BASE_DIR,
                vector_store_dir=store_dir,
            )
            assert idx_res["success"]
            index_samples.append((time.perf_counter() - ts) * 1000)

        # 4. Warm hybrid search latency
        search_store = tmp / "store_0"
        queries = [
            "What embedding model is recommended for RAG?",
            "Explain HNSW vector search trade-offs",
            "How to check for data leakage in ML papers?",
            "Quantify p95 latency and Recall@5 on resumes",
            "What chunk size and overlap should be used?",
        ]
        search_samples = []
        for i in range(20):
            q = queries[i % len(queries)]
            ts = time.perf_counter()
            s_res = search_knowledge_base(
                query=q,
                top_k=4,
                min_similarity=0.15,
                vector_store_dir=search_store,
                auto_index=False,
                hybrid=True,
            )
            assert s_res["success"]
            search_samples.append((time.perf_counter() - ts) * 1000)

        SharedSystemClient.clear_system_cache()

    # 5. Live PostgreSQL FastAPI endpoint latency (if backend is running on 8000)
    api_timings = {}
    try:
        import httpx

        client = httpx.Client(timeout=10.0)
        health_samples = []
        for _ in range(15):
            ts = time.perf_counter()
            r = client.get("http://127.0.0.1:8000/api/health")
            assert r.status_code == 200
            health_samples.append((time.perf_counter() - ts) * 1000)
        api_timings["get_health_postgres"] = _stats_ms(health_samples)

        login_resp = client.post(
            "http://127.0.0.1:8000/api/auth/login",
            json={"email": "alice.verify@example.com", "password": "VerifyPass#2026!"},
        )
        if login_resp.status_code == 200:
            hdr = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}
            dash_samples = []
            conv_samples = []
            for _ in range(15):
                ts = time.perf_counter()
                dr = client.get("http://127.0.0.1:8000/api/dashboard/summary", headers=hdr)
                assert dr.status_code == 200
                dash_samples.append((time.perf_counter() - ts) * 1000)

                ts = time.perf_counter()
                cr = client.get("http://127.0.0.1:8000/api/conversations", headers=hdr)
                assert cr.status_code == 200
                conv_samples.append((time.perf_counter() - ts) * 1000)

            api_timings["get_dashboard_summary_postgres"] = _stats_ms(dash_samples)
            api_timings["get_conversations_postgres"] = _stats_ms(conv_samples)
    except Exception as exc:
        api_timings["error"] = str(exc)

    # 6. Frontend production bundle sizes
    dist_assets = ROOT_DIR / "frontend" / "dist" / "assets"
    bundle_sizes = {}
    if dist_assets.exists():
        for asset in sorted(dist_assets.iterdir()):
            if asset.is_file():
                bundle_sizes[asset.name] = {
                    "bytes": asset.stat().st_size,
                    "kb": round(asset.stat().st_size / 1024, 2),
                }

    payload = {
        "environment_note": "Local Windows single-node benchmarks; not production-scale capacity claims.",
        "cold_embedding_model_init_ms": cold_embed_init_ms,
        "warm_single_query_embedding": _stats_ms(warm_encode_samples),
        "resume_parse_and_match_docx": _stats_ms(resume_samples),
        "knowledge_base_index_4_docs": _stats_ms(index_samples),
        "hybrid_semantic_search_warm": _stats_ms(search_samples),
        "live_fastapi_postgresql": api_timings,
        "frontend_production_bundle": bundle_sizes,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()

