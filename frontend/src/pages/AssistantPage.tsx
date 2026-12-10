import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Plus, Send, Trash2 } from "lucide-react";
import { MarkdownRenderer } from "../components/MarkdownRenderer";
import { PageHeader } from "../components/PageHeader";
import { api, ApiError } from "../lib/api";
import type {
  AgentMode,
  ChatMessage,
  CitationItem,
  Conversation,
} from "../types/api";

const AGENT_OPTIONS: Array<{ value: AgentMode; label: string }> = [
  { value: "root_agent", label: "Coordinator (Auto-Route All 5 Specialists)" },
  { value: "career_planning_agent", label: "Career Planning Specialist" },
  { value: "interview_question_agent", label: "Interview Question Specialist" },
  { value: "answer_evaluation_agent", label: "Answer Evaluation Specialist" },
  { value: "resume_intelligence_agent", label: "Resume Intelligence Specialist" },
  { value: "knowledge_retrieval_agent", label: "Knowledge Retrieval Specialist (RAG)" },
];

export function AssistantPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(searchParams.get("conversation"));
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [agentMode, setAgentMode] = useState<AgentMode>("root_agent");
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamText, setStreamText] = useState("");
  const [streamAgent, setStreamAgent] = useState("");
  const [streamCitations, setStreamCitations] = useState<CitationItem[]>([]);
  const [error, setError] = useState("");

  const loadConversations = async () => {
    const list = await api.listConversations();
    setConversations(list);
    if (!activeId && list.length > 0) {
      setActiveId(list[0].id);
    }
  };

  useEffect(() => {
    loadConversations().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Failed to load conversations.")
    );
  }, []);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return;
    }
    setSearchParams({ conversation: activeId }, { replace: true });
    api
      .getConversation(activeId)
      .then((detail) => {
        setMessages(detail.messages);
        setAgentMode(detail.agent_mode as AgentMode);
      })
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load conversation.")
      );
  }, [activeId]);

  const handleNewConversation = async () => {
    setError("");
    const created = await api.createConversation("New Conversation", agentMode);
    setConversations((prev) => [created, ...prev]);
    setActiveId(created.id);
    setMessages([]);
  };

  const handleDeleteConversation = async (id: string) => {
    await api.deleteConversation(id);
    setConversations((prev) => prev.filter((c) => c.id !== id));
    if (activeId === id) {
      setActiveId(null);
      setMessages([]);
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || streaming) return;
    setError("");

    let targetId = activeId;
    if (!targetId) {
      const created = await api.createConversation(input.trim().slice(0, 60), agentMode);
      setConversations((prev) => [created, ...prev]);
      targetId = created.id;
      setActiveId(created.id);
    }

    const userText = input.trim();
    setInput("");
    setStreaming(true);
    setStreamText("");
    setStreamAgent(agentMode);
    setStreamCitations([]);

    const optimisticUserMsg: ChatMessage = {
      id: `temp-${Date.now()}`,
      conversation_id: targetId,
      role: "user",
      agent_name: "user",
      content: userText,
      citations: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      await api.streamMessage(
        targetId,
        { message: userText, agent_mode: agentMode },
        {
          onAgent: (name) => setStreamAgent(name),
          onDelta: (delta) => setStreamText((prev) => prev + delta),
          onCitations: (cits) => setStreamCitations((prev) => [...prev, ...cits]),
          onDone: async () => {
            const refreshed = await api.getConversation(targetId!);
            setMessages(refreshed.messages);
            await loadConversations();
          },
          onError: (msg) => setError(msg),
        }
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Streaming chat failed.");
    } finally {
      setStreaming(false);
      setStreamText("");
      setStreamAgent("");
      setStreamCitations([]);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col">
      <PageHeader
        title="AI Assistant"
        description="Unified multi-agent chat powered by Google ADK with SSE streaming, Markdown, and source citations."
        actions={
          <button
            type="button"
            onClick={handleNewConversation}
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 dark:bg-slate-100 dark:text-slate-900"
          >
            <Plus className="h-3.5 w-3.5" />
            New Chat
          </button>
        }
      />

      {error && (
        <div className="mb-3 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[260px_1fr]">
        <div className="hidden min-h-0 flex-col rounded-lg border border-slate-200 bg-white p-3 lg:flex dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Sessions
          </div>
          <div className="flex-1 space-y-1 overflow-y-auto">
            {conversations.map((conv) => (
              <div
                key={conv.id}
                className={`group flex items-center justify-between rounded-md px-2.5 py-2 text-xs ${
                  activeId === conv.id
                    ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900"
                    : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <button
                  type="button"
                  onClick={() => setActiveId(conv.id)}
                  className="flex-1 truncate text-left font-medium"
                >
                  {conv.title}
                </button>
                <button
                  type="button"
                  onClick={() => handleDeleteConversation(conv.id)}
                  className="ml-1 opacity-60 hover:opacity-100"
                  aria-label="Delete conversation"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
            {conversations.length === 0 && (
              <p className="text-xs text-slate-500">No conversations yet.</p>
            )}
          </div>
        </div>

        <div className="flex min-h-0 flex-col rounded-lg border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
            <label className="text-xs font-medium text-slate-600 dark:text-slate-400">
              Active Agent:
            </label>
            <select
              value={agentMode}
              onChange={(e) => setAgentMode(e.target.value as AgentMode)}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              {AGENT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.length === 0 && !streaming && (
              <div className="py-12 text-center text-sm text-slate-500">
                Ask about career roadmaps, technical or HR interview practice, answer evaluation,
                resume strategy, or grounded knowledge base questions.
              </div>
            )}

            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`rounded-lg p-3.5 ${
                  msg.role === "user"
                    ? "ml-auto max-w-2xl bg-slate-900 text-white dark:bg-slate-800"
                    : "max-w-3xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950"
                }`}
              >
                <div className="mb-1 text-[11px] font-medium opacity-70">
                  {msg.role === "user" ? "You" : msg.agent_name}
                </div>
                {msg.role === "user" ? (
                  <div className="whitespace-pre-wrap text-sm">{msg.content}</div>
                ) : (
                  <MarkdownRenderer content={msg.content} />
                )}
                {msg.citations && msg.citations.length > 0 && (
                  <div className="mt-3 border-t border-slate-200 pt-2 dark:border-slate-800">
                    <div className="mb-1 text-[11px] font-semibold text-slate-500">
                      Retrieved Citations
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {msg.citations.map((cit, i) => (
                        <span
                          key={i}
                          className="rounded bg-slate-200 px-2 py-0.5 text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        >
                          {cit.citation || cit.source}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}

            {streaming && (
              <div className="max-w-3xl rounded-lg border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-950">
                <div className="mb-1 text-[11px] font-medium text-slate-500">
                  {streamAgent || "root_agent"} · streaming...
                </div>
                <MarkdownRenderer content={streamText || "Thinking..."} />
                {streamCitations.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {streamCitations.map((cit, i) => (
                      <span
                        key={i}
                        className="rounded bg-slate-200 px-2 py-0.5 text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                      >
                        {cit.citation || cit.source}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <form
            onSubmit={handleSend}
            className="flex items-center gap-2 border-t border-slate-200 p-3 dark:border-slate-800"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask the coordinator or a specialist agent..."
              className="flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:focus:border-slate-300"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
            >
              <Send className="h-4 w-4" />
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

