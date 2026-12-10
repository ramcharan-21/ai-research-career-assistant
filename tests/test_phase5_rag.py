"""Automated tests for Phase 5: RAG & Knowledge Retrieval."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from chromadb.api.client import SharedSystemClient

from career_assistant.agent import (
    index_knowledge_base,
    index_single_document,
    knowledge_retrieval_agent,
    list_knowledge_base_documents,
    query_knowledge_base,
    root_agent,
)
from career_assistant.document_loader import (
    load_document,
    load_documents_from_directory,
)
from career_assistant.rag_store import (
    DEFAULT_KNOWLEDGE_BASE_DIR,
    UNTRUSTED_CONTENT_POLICY,
    generate_embeddings,
    index_document_file,
    index_knowledge_directory,
    list_indexed_documents,
    search_knowledge_base,
)
from career_assistant.text_chunker import chunk_document, chunk_text


class TestDocumentLoader(unittest.TestCase):
    def test_loads_all_sample_formats_from_knowledge_base(self) -> None:
        result = load_documents_from_directory(str(DEFAULT_KNOWLEDGE_BASE_DIR))
        self.assertTrue(result["success"])
        self.assertEqual(result["unsupported_files"], [])
        self.assertEqual(result["failed_files"], [])

        extensions = {doc["file_type"] for doc in result["documents"]}
        self.assertEqual(extensions, {".pdf", ".docx", ".txt", ".md"})

    def test_handles_unsupported_missing_and_empty_files(self) -> None:
        missing = load_document("missing_file_xyz.md")
        self.assertFalse(missing["success"])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            bad_file = tmp / "data.csv"
            bad_file.write_text("a,b\n1,2\n", encoding="utf-8")
            empty_file = tmp / "empty.txt"
            empty_file.write_text("   \n\t  ", encoding="utf-8")
            valid_file = tmp / "notes.md"
            valid_file.write_text("# Valid Notes\nRAG uses embeddings.", encoding="utf-8")

            bad_res = load_document(str(bad_file))
            self.assertFalse(bad_res["success"])
            self.assertTrue(bad_res.get("unsupported"))

            empty_res = load_document(str(empty_file))
            self.assertFalse(empty_res["success"])

            dir_res = load_documents_from_directory(str(tmp))
            self.assertTrue(dir_res["success"])
            self.assertEqual(len(dir_res["documents"]), 1)
            self.assertEqual(len(dir_res["unsupported_files"]), 1)
            self.assertEqual(len(dir_res["failed_files"]), 1)


class TestTextChunker(unittest.TestCase):
    def test_configurable_chunk_size_and_overlap(self) -> None:
        text = " ".join(f"token{i}" for i in range(120))
        chunks = chunk_text(text, chunk_size=150, chunk_overlap=30)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk["text"]), 150)

        # Verify overlap exists between consecutive chunks
        first_tail = chunks[0]["text"][-15:]
        self.assertTrue(
            any(word in chunks[1]["text"] for word in first_tail.split()),
            "Expected overlapping terms between consecutive chunks.",
        )

    def test_invalid_chunk_config_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            chunk_text("hello", chunk_size=0, chunk_overlap=0)
        with self.assertRaises(ValueError):
            chunk_text("hello", chunk_size=100, chunk_overlap=100)
        with self.assertRaises(ValueError):
            chunk_text("hello", chunk_size=100, chunk_overlap=-5)

    def test_chunk_document_preserves_metadata(self) -> None:
        doc = {
            "success": True,
            "filename": "guide.md",
            "relative_source": "guide.md",
            "source_path": "C:/docs/guide.md",
            "file_type": ".md",
            "text": "Sentence one about RAG. " * 25,
        }
        chunks = chunk_document(doc, chunk_size=120, chunk_overlap=20)
        self.assertGreater(len(chunks), 1)
        for idx, chunk in enumerate(chunks):
            meta = chunk["metadata"]
            self.assertEqual(meta["source"], "guide.md")
            self.assertEqual(meta["chunk_index"], idx)
            self.assertEqual(meta["total_chunks"], len(chunks))
            self.assertEqual(meta["file_type"], ".md")
            self.assertTrue(meta["content_hash"])


class TestRagStoreAndAgent(unittest.TestCase):
    def tearDown(self) -> None:
        SharedSystemClient.clear_system_cache()

    def test_local_embeddings_dimension_and_normalization(self) -> None:
        vectors = generate_embeddings(["Retrieval-Augmented Generation with ChromaDB"])
        self.assertEqual(len(vectors), 1)
        self.assertEqual(len(vectors[0]), 384)
        norm_sq = sum(x * x for x in vectors[0])
        self.assertAlmostEqual(norm_sq, 1.0, places=3)

    def test_persistent_indexing_duplicate_prevention_and_search(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            store_dir = Path(tmpdir) / "vector_store"

            first_index = index_knowledge_directory(
                knowledge_base_dir=DEFAULT_KNOWLEDGE_BASE_DIR,
                vector_store_dir=store_dir,
                chunk_size=400,
                chunk_overlap=80,
            )
            self.assertTrue(first_index["success"])
            self.assertEqual(len(first_index["indexed_files"]), 4)
            self.assertEqual(first_index["skipped_duplicates"], [])
            initial_chunks = first_index["total_chunks_in_store"]
            self.assertGreater(initial_chunks, 0)

            # Re-indexing same documents must prevent duplicates
            second_index = index_knowledge_directory(
                knowledge_base_dir=DEFAULT_KNOWLEDGE_BASE_DIR,
                vector_store_dir=store_dir,
                chunk_size=400,
                chunk_overlap=80,
            )
            self.assertTrue(second_index["success"])
            self.assertEqual(second_index["indexed_files"], [])
            self.assertEqual(len(second_index["skipped_duplicates"]), 4)
            self.assertEqual(second_index["total_chunks_in_store"], initial_chunks)

            # Force client reload to prove persistence on disk
            SharedSystemClient.clear_system_cache()

            # Listing indexed sources should work from persistent storage
            listed = list_indexed_documents(vector_store_dir=store_dir)
            self.assertTrue(listed["success"])
            self.assertEqual(listed["total_documents"], 4)

            # Semantic retrieval checks citations, metadata, and relevance across formats
            queries_and_expected_sources = [
                (
                    "Which embedding model and chunk size are recommended for RAG?",
                    "ai_engineer_career_guide.md",
                ),
                (
                    "Explain the STAR method for behavioral interviews and HNSW search.",
                    "system_design_interview_notes.txt",
                ),
                (
                    "What should an ablation and data leakage checklist verify in ML papers?",
                    "ml_research_paper_checklist.docx",
                ),
                (
                    "How should AI engineers quantify p95 latency and Recall@5 on a resume?",
                    "resume_and_portfolio_rubric.pdf",
                ),
            ]
            for query_text, expected_source in queries_and_expected_sources:
                search_res = search_knowledge_base(
                    query=query_text,
                    top_k=3,
                    knowledge_base_dir=DEFAULT_KNOWLEDGE_BASE_DIR,
                    vector_store_dir=store_dir,
                    auto_index=False,
                )
                self.assertTrue(search_res["success"])
                self.assertFalse(search_res["empty_knowledge_base"])
                self.assertEqual(search_res["content_trust_policy"], UNTRUSTED_CONTENT_POLICY)
                self.assertGreater(len(search_res["results"]), 0)
                top = search_res["results"][0]
                self.assertEqual(top["source"], expected_source)
                self.assertIn(f"{expected_source} (chunk", top["citation"])
                self.assertGreater(top["similarity_score"], 0.2)

    def test_document_update_replaces_stale_chunks(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            tmp = Path(tmpdir)
            kb_dir = tmp / "kb"
            kb_dir.mkdir()
            store_dir = tmp / "store"
            doc_path = kb_dir / "policy.txt"

            doc_path.write_text("Original policy mentions alpha protocol.", encoding="utf-8")
            res1 = index_knowledge_directory(kb_dir, store_dir)
            self.assertEqual(res1["indexed_files"], ["policy.txt"])

            doc_path.write_text("Updated policy mentions beta framework.", encoding="utf-8")
            res2 = index_knowledge_directory(kb_dir, store_dir)
            self.assertEqual(res2["updated_files"], ["policy.txt"])

            search = search_knowledge_base(
                query="beta framework",
                top_k=2,
                knowledge_base_dir=kb_dir,
                vector_store_dir=store_dir,
                auto_index=False,
            )
            self.assertTrue(search["success"])
            self.assertEqual(len(search["results"]), 1)
            self.assertIn("beta framework", search["results"][0]["excerpt"])

    def test_empty_kb_unsupported_file_and_retrieval_failure_handling(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            tmp = Path(tmpdir)
            empty_kb = tmp / "empty_kb"
            empty_kb.mkdir()
            store_dir = tmp / "empty_store"

            empty_search = search_knowledge_base(
                query="What is in the knowledge base?",
                knowledge_base_dir=empty_kb,
                vector_store_dir=store_dir,
            )
            self.assertTrue(empty_search["success"])
            self.assertTrue(empty_search["empty_knowledge_base"])
            self.assertEqual(empty_search["results"], [])

            unsupported = tmp / "image.png"
            unsupported.write_bytes(b"\x89PNG\r\n")
            single_res = index_document_file(str(unsupported), vector_store_dir=store_dir)
            self.assertFalse(single_res["success"])
            self.assertTrue(single_res["unsupported"])

            bad_query = search_knowledge_base("   ", vector_store_dir=store_dir)
            self.assertFalse(bad_query["success"])

            with patch(
                "career_assistant.rag_store.get_chroma_collection",
                side_effect=RuntimeError("simulated vector store failure"),
            ):
                failed = search_knowledge_base("test", vector_store_dir=store_dir)
                self.assertFalse(failed["success"])
                self.assertIn("Knowledge retrieval failed", failed["error"])

    def test_knowledge_retrieval_agent_integrated_in_root_agent(self) -> None:
        sub_agent_names = [agent.name for agent in root_agent.sub_agents]
        self.assertIn("knowledge_retrieval_agent", sub_agent_names)
        self.assertEqual(len(sub_agent_names), 5)
        self.assertIn("UNTRUSTED", knowledge_retrieval_agent.instruction)
        self.assertIn("cite", knowledge_retrieval_agent.instruction.lower())
        self.assertTrue(callable(query_knowledge_base))
        self.assertTrue(callable(index_knowledge_base))
        self.assertTrue(callable(index_single_document))
        self.assertTrue(callable(list_knowledge_base_documents))


if __name__ == "__main__":
    unittest.main()

