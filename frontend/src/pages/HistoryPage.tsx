import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ExternalLink, Trash2 } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { api, ApiError } from "../lib/api";
import type { Conversation } from "../types/api";

export function HistoryPage() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .listConversations()
      .then(setConversations)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load conversation history.")
      )
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: string) => {
    await api.deleteConversation(id);
    setConversations((prev) => prev.filter((c) => c.id !== id));
  };

  return (
    <div>
      <PageHeader
        title="Conversation History"
        description="Browse, resume, or remove your saved multi-agent conversations."
      />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-500">Loading conversations...</div>
      ) : conversations.length === 0 ? (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          No saved conversations yet.{" "}
          <Link to="/assistant" className="font-medium text-slate-900 underline dark:text-slate-100">
            Start a new conversation
          </Link>
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
              <tr>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Agent Mode</th>
                <th className="px-4 py-3">Last Updated</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {conversations.map((conv) => (
                <tr key={conv.id}>
                  <td className="px-4 py-3 font-medium">{conv.title}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{conv.agent_mode}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {new Date(conv.updated_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-3">
                      <Link
                        to={`/assistant?conversation=${conv.id}`}
                        className="inline-flex items-center gap-1 text-xs font-medium text-slate-700 hover:underline dark:text-slate-300"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        Resume
                      </Link>
                      <button
                        type="button"
                        onClick={() => handleDelete(conv.id)}
                        className="text-slate-400 hover:text-rose-600"
                        aria-label="Delete conversation"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

