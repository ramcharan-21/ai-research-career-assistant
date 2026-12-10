# Cloud Deployment Comparison

## Application Resource Footprint

Because this application runs **FastAPI + Google ADK + embedded ChromaDB + `sentence-transformers` (`all-MiniLM-L6-v2` on CPU PyTorch)** in the backend container alongside **PostgreSQL 16** and **Nginx**, container memory and persistent block storage are the primary hosting constraints:
- Measured idle Docker RAM: Backend ~`404–426 MiB` (after HuggingFace model load and requests), PostgreSQL ~`22–29 MiB`, Nginx ~`11 MiB` (~`465 MiB` total idle; spikes above `700–1000 MiB` during PDF/DOCX + first embedding + Chroma indexing).
- Required RAM for reliable operation: **Minimum 1.5–2 GB RAM** for the backend alone, or **2–4 GB RAM** total on a single VM/container host.
- Requires **persistent volume storage** for uploaded files and ChromaDB collections, plus **unbuffered HTTP responses / long timeouts** for SSE streaming (`/api/conversations/{id}/messages/stream`).

## Provider Comparison (Verified Official Tiers & Pricing)

| Provider | Free Tier & Limitations | Recommended Working Plan | RAM / CPU | Persistent Storage | PostgreSQL | SSE Streaming | Est. Monthly Cost | Complexity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Railway** | 30-day $5 trial; Free plan ($1 credit/mo, 0.5 GB RAM, sleeps after 5–10 min, 0.5 GB volume max — insufficient for Sentence Transformers) | **Hobby Plan** ($5/mo base credit) + metered RAM/CPU/volume | Scales dynamically (~$10/GB-mo RAM, ~$20/vCPU-mo, ~$0.15/GB-mo volume) | Up to 5 GB volume on Hobby | Managed container + Volume (~$2.50–$5/mo RAM) | Native HTTP/1.1 streaming supported | **~$12–$22 / mo** (2 GB backend + Postgres + 2 GB volume) | Low |
| **Render** | Free Web Service = **512 MB RAM**, spins down after 15 min, **no persistent disk**; Free Postgres = 256 MB, **deleted after 30 days** | **Standard Web Service (2 GB)** + **Basic/Standard Postgres** + **Disk** | Standard: 2 GB RAM, 1 CPU ($25/mo) | Persistent Disk ($0.25/GB/mo); disables horizontal autoscaling | Basic 256 MB ($6/mo) or Standard 1 GB ($19/mo) | Supported on HTTP services | **~$32–$45 / mo** ($25 Standard + $6+ DB + disk) | Low |
| **Fly.io** | $5/mo credit w/ credit card (covers ~1 small app or $4 Dev Postgres, up to 3 Machines) | **shared-cpu-8x (2 GB)** + **Dev Managed Postgres** + **fly volume** | 2 GB RAM (~$17.55/mo) | `$0.15/GB/mo` NVMe `fly volumes` | Managed Dev Postgres from $4/mo | Native HTTP streaming | **~$18–$23 / mo** (net ~$13–$18 after $5 credit if eligible) | Medium |
| **Oracle Cloud (OCI Always Free)** | **VM.Standard.A1.Flex** Always Free tier: **2 Ampere ARM OCPUs, 12 GB RAM, 200 GB block storage** (2026 allowance; regional capacity often limited with `"Out of host capacity"` unless upgraded to PAYG while staying inside free limits) | `VM.Standard.A1.Flex` Ubuntu 22.04/24.04 (`linux/arm64`) + Docker Compose | 2 OCPUs, 12 GB RAM | 200 GB block volume (host for Docker named volumes) | Dockerized PostgreSQL 16 on VM | Native behind Caddy/Nginx reverse proxy with HTTPS | **$0 / mo** (Always Free capacity permitting) | Medium-High (Linux VM, UFW, OCI security lists, ARM64 Docker build, TLS proxy) |
| **Koyeb** | Free service = **512 MB RAM**, 0.1 vCPU, sleeps after 1h; free Postgres capped at ~5 active hours/mo; **no persistent volume** on Free | Pro plan ($29+/mo) + NVMe Volume + Postgres | Paid tiers needed for 2 GB RAM | Paid plan required (`$29+/mo` for volumes) | Managed Postgres | HTTP streaming supported | **$30+ / mo** | Low |
| **Hugging Face Spaces** | **16 GB RAM, 2 vCPUs** free CPU Docker Space, **50 GB ephemeral disk** (resets on restart/sleep); **no built-in PostgreSQL** | Requires refactoring to external Postgres (Neon/Supabase) + external vector store | 2 vCPU, 16 GB RAM | Ephemeral only on free tier (ChromaDB data lost on restart) | External DB required | FastAPI SSE supported (requires port `7860` / single container refactor) | **$0 / mo** (with architectural refactor + external DB limits) | Medium-High (architecture refactor needed) |
| **Google Cloud Run + Cloud SQL** | Always-Free compute tier: 180k vCPU-sec + 360k GiB-sec/mo; **stateless** (no local persistent disk for ChromaDB); Cloud SQL has **no free tier** | Cloud Run (2 GiB RAM) + Cloud SQL Postgres + GCS / pgvector refactor | Configurable 1–4 GiB RAM | Requires externalizing ChromaDB (e.g., Qdrant/pgvector) or GCS FUSE (not ideal for SQLite-backed Chroma) | Cloud SQL (~$0.17–$0.34/GiB-mo SSD + fixed 24/7 instance cost) | Supported up to 60 min timeout; request-based billing charges open streams | **~$25–$50+ / mo** (Cloud SQL dominates cost) | High (requires refactoring embedded ChromaDB) |

## Recommendation Summary

1. **Best Genuinely Free 24/7 Option (`$0/mo`):** **Oracle Cloud Always Free (`VM.Standard.A1.Flex` — 2 OCPUs, 12 GB RAM, 200 GB block storage)** running our unmodified `docker-compose.yml` + PostgreSQL + ChromaDB + Sentence Transformers directly behind **Caddy** (automatic Let's Encrypt HTTPS). Note two practical realities verified in 2026: (a) ARM64 (`linux/arm64`) compatibility must be verified on the VM during `docker compose build` (official Python, Nginx, Postgres 16, Node, and CPU PyTorch support ARM64), and (b) free-tier capacity in popular home regions often throws `"Out of host capacity"` unless you upgrade the account to Pay-As-You-Go (staying strictly inside 2 OCPUs / 12 GB RAM / 200 GB limits keeps billing at `$0`).
2. **Best Low-Friction Managed PaaS Option (Paid, Zero VM Ops):** **Railway Hobby** (`~$12–$22/mo` metered) or **Fly.io** (`~$18–$23/mo` before any monthly credit), because both support attached x86 persistent volumes for `/app/data`, always-on 2 GB containers, managed/volume PostgreSQL, SSE streaming, and automatic HTTPS.
3. **Why Free PaaS Tiers Are Unsuitable Here:** Render Free (`512 MB RAM`, no persistent disk, 30-day DB expiry), Koyeb Free (`512 MB RAM`, no persistent volumes, 5 active DB hours/mo), and Railway Free (`512 MB RAM`, sleeps after inactivity, 0.5 GB volume cap) fail OOM or lose uploaded documents and ChromaDB indexes once CPU PyTorch + `all-MiniLM-L6-v2` + PDF parsing execute. Hugging Face Spaces gives 16 GB RAM free, but lacks persistent disk and built-in PostgreSQL without externalizing both.

## Cloud Deployment Prerequisites (Before Public Launch)

- Terminate **TLS/HTTPS** at a managed proxy (Railway/Render/Fly edge) or Caddy/Nginx reverse proxy on a custom domain.
- Set `CORS_ORIGINS` strictly to your HTTPS production domain(s).
- Enforce `WEB_CONCURRENCY=1` until ADK session memory, rate limiting, and ChromaDB access are moved to shared network services (Redis + client-server vector DB).
- Configure automated off-instance backups per [BACKUP_AND_RECOVERY_GUIDE.md](BACKUP_AND_RECOVERY_GUIDE.md).
- Set Gemini API billing alerts/quotas in Google AI Studio / Google Cloud Console.

