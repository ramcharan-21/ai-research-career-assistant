import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, Bot, ClipboardCheck, Compass, FileText } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { api, ApiError } from "../lib/api";
import type { DashboardSummary } from "../types/api";

export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getDashboardSummary()
      .then(setSummary)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load dashboard metrics.")
      )
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="text-sm text-slate-500">Loading workspace metrics...</div>;
  }

  return (
    <div>
      <PageHeader
        title="Workspace Dashboard"
        description="Live summary of your conversations, resume analyses, interview practice, knowledge base, and roadmaps."
      />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {summary && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span>AI Conversations</span>
                <Bot className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-900 dark:text-slate-100">
                {summary.total_conversations}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {summary.total_messages} total messages
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span>Resume Reports</span>
                <FileText className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-900 dark:text-slate-100">
                {summary.total_resume_reports}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {summary.latest_keyword_match !== null
                  ? `Latest keyword coverage: ${summary.latest_keyword_match}%`
                  : `${summary.total_resumes} uploaded resumes`}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span>Interview Prep</span>
                <ClipboardCheck className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-900 dark:text-slate-100">
                {summary.total_interview_sessions}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {summary.average_interview_score !== null
                  ? `Avg score: ${summary.average_interview_score}/10`
                  : `${summary.total_interview_answers} evaluated answers`}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span>Knowledge Hub</span>
                <BookOpen className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-900 dark:text-slate-100">
                {summary.private_knowledge_documents}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Private chunks: {summary.private_knowledge_chunks} · Shared:{" "}
                {summary.shared_knowledge_documents} docs
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span>Roadmap Progress</span>
                <Compass className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-900 dark:text-slate-100">
                {summary.roadmap_completion_percentage}%
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {summary.completed_milestones}/{summary.total_milestones} milestones done
              </div>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <div className="rounded-lg border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Recent Activity
                </h2>
              </div>
              {summary.recent_activity.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No activity recorded yet. Start by chatting with the assistant or uploading a resume.
                </p>
              ) : (
                <ul className="space-y-3">
                  {summary.recent_activity.map((item) => (
                    <li
                      key={`${item.category}-${item.id}`}
                      className="border-b border-slate-100 pb-2 last:border-none dark:border-slate-800"
                    >
                      <div className="text-xs font-medium text-slate-900 dark:text-slate-100">
                        {item.title}
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-500">
                        {item.detail} · {new Date(item.timestamp).toLocaleString()}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Resume Analysis History
                </h2>
                <Link to="/resumes" className="text-xs text-slate-600 underline dark:text-slate-400">
                  Open
                </Link>
              </div>
              {summary.recent_reports.length === 0 ? (
                <p className="text-xs text-slate-500">No saved resume analysis reports yet.</p>
              ) : (
                <ul className="space-y-3">
                  {summary.recent_reports.map((report) => (
                    <li
                      key={report.id}
                      className="border-b border-slate-100 pb-2 last:border-none dark:border-slate-800"
                    >
                      <div className="flex items-center justify-between text-xs font-medium text-slate-900 dark:text-slate-100">
                        <span>{report.job_title}</span>
                        <span>{report.match_percentage}%</span>
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-500">
                        Matched {report.matched_count} · Missing {report.missing_count} skills
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Interview Sessions
                </h2>
                <Link to="/interviews" className="text-xs text-slate-600 underline dark:text-slate-400">
                  Practice
                </Link>
              </div>
              {summary.recent_interviews.length === 0 ? (
                <p className="text-xs text-slate-500">No interview sessions created yet.</p>
              ) : (
                <ul className="space-y-3">
                  {summary.recent_interviews.map((sess) => (
                    <li
                      key={sess.id}
                      className="border-b border-slate-100 pb-2 last:border-none dark:border-slate-800"
                    >
                      <div className="text-xs font-medium text-slate-900 dark:text-slate-100">
                        {sess.target_role}
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-500">
                        {sess.interview_type} · {sess.difficulty} · {sess.answer_count}/
                        {sess.question_count} answered
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

