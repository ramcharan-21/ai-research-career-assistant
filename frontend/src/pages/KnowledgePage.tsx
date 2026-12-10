import React, { useEffect, useState } from "react";
import { RefreshCw, Search, ShieldAlert, Trash2, Upload } from "lucide-react";
import { MarkdownRenderer } from "../components/MarkdownRenderer";
import { PageHeader } from "../components/PageHeader";
import { api, ApiError } from "../lib/api";
import type {
  KnowledgeAskResponse,
  KnowledgeDocument,
  KnowledgeSearchHit,
} from "../types/api";

export function KnowledgePage() {
  const [privateDocs, setPrivateDocs] = useState<KnowledgeDocument[]>([]);
  const [sharedDocs, setSharedDocs] = useState<
    Array<{ source: string; file_type: string; chunk_count: number }>
  >([]);
  const [scope, setScope] = useState<"all" | "private" | "shared">("all");
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<KnowledgeSearchHit[]>([]);
  const [askResult, setAskResult] = useState<KnowledgeAskResponse | null>(null);
  const [trustNotice, setTrustNotice] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [searching, setSearching] = useState(false);
  const [asking, setAsking] = useState(false);

  const loadDocuments = async () => {
    const [priv, shared] = await Promise.all([
      api.listKnowledgeDocuments(),
      api.listSharedKnowledgeDocuments(),
    ]);
    setPrivateDocs(priv);
    setSharedDocs(shared.documents || []);
  };

  useEffect(() => {
    loadDocuments().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Could not load knowledge hub.")
    );
  }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    setStatusMessage("");
    setUploading(true);
    try {
      const res = await api.uploadKnowledgeDocument(file);
      setStatusMessage(res.message);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleDelete = async (id: string) => {
    await api.deleteKnowledgeDocument(id);
    setPrivateDocs((prev) => prev.filter((d) => d.id !== id));
  };

  const handleReindex = async () => {
    setError("");
    const res = await api.reindexKnowledgeDocuments();
    setStatusMessage(
      `Reindex complete: ${res.indexed} indexed, ${res.skipped_duplicates} skipped duplicates.`
    );
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setError("");
    setSearching(true);
    setAskResult(null);
    try {
      const res = await api.searchKnowledge({ query, top_k: 5, scope });
      setSearchResults(res.results);
      setTrustNotice(res.content_trust_policy);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Semantic search failed.");
    } finally {
      setSearching(false);
    }
  };

  const handleAsk = async () => {
    if (!query.trim()) return;
    setError("");
    setAsking(true);
    try {
      const res = await api.askKnowledge({ question: query, top_k: 4, scope });
      setAskResult(res);
      setSearchResults(res.citations);
      setTrustNotice(res.content_trust_policy);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Cited Q&A failed.");
    } finally {
      setAsking(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Research & Knowledge Hub"
        description="Manage your isolated private knowledge base alongside the read-only shared sample library with local embeddings and cited RAG answers."
        actions={
          <button
            type="button"
            onClick={handleReindex}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Verify Index
          </button>
        }
      />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}
      {statusMessage && (
        <div className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          {statusMessage}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
        <div className="space-y-5">
          <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-2 text-sm font-semibold">Upload Private Document</h2>
            <p className="mb-3 text-xs text-slate-500">
              Supports PDF, DOCX, TXT, and Markdown. Indexed privately per user with duplicate
              prevention.
            </p>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-md border border-dashed border-slate-300 px-3 py-5 text-xs text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-800/50">
              <Upload className="h-4 w-4" />
              <span>{uploading ? "Indexing..." : "Choose document (max 10 MB)"}</span>
              <input
                type="file"
                accept=".pdf,.docx,.txt,.md,.markdown"
                onChange={handleUpload}
                className="hidden"
                disabled={uploading}
              />
            </label>

            <h3 className="mt-4 mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Your Private Documents ({privateDocs.length})
            </h3>
            <div className="space-y-2">
              {privateDocs.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between rounded-md border border-slate-200 px-2.5 py-2 text-xs dark:border-slate-800"
                >
                  <div className="min-w-0">
                    <div className="truncate font-medium">{doc.filename}</div>
                    <div className="text-[11px] text-slate-500">
                      {doc.chunk_count} chunks · {doc.file_type}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDelete(doc.id)}
                    className="ml-2 text-slate-400 hover:text-rose-600"
                    aria-label="Delete document"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
              {privateDocs.length === 0 && (
                <p className="text-xs text-slate-500">No private documents uploaded yet.</p>
              )}
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Shared Sample Library ({sharedDocs.length})
            </h3>
            <div className="space-y-1.5">
              {sharedDocs.map((doc) => (
                <div
                  key={doc.source}
                  className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1.5 text-xs dark:bg-slate-950"
                >
                  <span className="truncate font-medium">{doc.source}</span>
                  <span className="text-[11px] text-slate-500">{doc.chunk_count} chunks</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <form
            onSubmit={handleSearch}
            className="rounded-lg border border-slate-200 bg-white p-4 space-y-3 dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search documents or ask a source-grounded question..."
                className="min-w-[220px] flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <select
                value={scope}
                onChange={(e) => setScope(e.target.value as "all" | "private" | "shared")}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="all">Private + Shared</option>
                <option value="private">Private Only</option>
                <option value="shared">Shared Sample Only</option>
              </select>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="submit"
                disabled={searching || !query.trim()}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                <Search className="h-3.5 w-3.5" />
                {searching ? "Searching..." : "Semantic Search"}
              </button>
              <button
                type="button"
                onClick={handleAsk}
                disabled={asking || !query.trim()}
                className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
              >
                {asking ? "Generating Cited Answer..." : "Ask AI with Citations"}
              </button>
            </div>
          </form>

          {trustNotice && (
            <div className="flex items-start gap-2 rounded-md border border-slate-200 bg-slate-100 px-3 py-2 text-[11px] text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{trustNotice}</span>
            </div>
          )}

          {askResult && (
            <div className="rounded-lg border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Grounded AI Answer
              </h3>
              <MarkdownRenderer content={askResult.answer} />
            </div>
          )}

          <div className="space-y-3">
            {searchResults.map((hit, idx) => (
              <div
                key={`${hit.citation}-${idx}`}
                className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-slate-900 dark:text-slate-100">
                    {hit.citation}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {hit.scope} · similarity {hit.similarity_score}
                  </span>
                </div>
                <p className="whitespace-pre-wrap text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                  {hit.excerpt}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

