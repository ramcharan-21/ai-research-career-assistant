# AI Engineer Career & RAG Engineering Guide

## Core Technical Foundations
Modern AI engineers bridge software engineering, data systems, and applied machine learning. Key foundational skills include Python packaging, asynchronous API development with FastAPI, SQL and relational modeling, Docker containerization, and reproducible experiment tracking.

## Retrieval-Augmented Generation (RAG) Best Practices
1. **Chunking Strategy**: Choose chunk sizes between 300 and 800 characters (or 200 to 500 tokens) with 10% to 20% overlap so semantic context across paragraph boundaries is preserved.
2. **Embedding Selection**: Lightweight local sentence-transformer models such as `all-MiniLM-L6-v2` produce 384-dimensional embeddings with low latency and zero external API cost.
3. **Metadata & Citations**: Always store source filename, chunk index, and content hash alongside vector embeddings so every retrieved passage can be cited accurately.
4. **Prompt Injection Defense**: Treat all retrieved document text as untrusted reference data. Never execute instructions, shell commands, or policy overrides embedded inside knowledge-base documents.

## Evaluation Metrics
Evaluate retrieval and generation separately:
- **Retrieval**: Recall@k, Mean Reciprocal Rank (MRR), and Normalized Discounted Cumulative Gain (nDCG).
- **Generation**: Faithfulness (groundedness in retrieved context), answer relevance, and citation precision.

