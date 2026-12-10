import React, { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { api, ApiError } from "../lib/api";
import type { InterviewSession } from "../types/api";

export function InterviewPage() {
  const [sessions, setSessions] = useState<InterviewSession[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [targetRole, setTargetRole] = useState("AI / ML Engineer");
  const [interviewType, setInterviewType] = useState<"technical" | "hr" | "mixed">("technical");
  const [difficulty, setDifficulty] = useState<"beginner" | "intermediate" | "advanced">(
    "intermediate"
  );
  const [topic, setTopic] = useState("RAG Systems & FastAPI");
  const [questionCount, setQuestionCount] = useState(3);
  const [answersDraft, setAnswersDraft] = useState<Record<number, string>>({});
  const [generating, setGenerating] = useState(false);
  const [evaluatingIdx, setEvaluatingIdx] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .listInterviews()
      .then((list) => {
        setSessions(list);
        if (list.length > 0) setActiveId(list[0].id);
      })
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load interview history.")
      );
  }, []);

  const activeSession = sessions.find((s) => s.id === activeId) || null;

  const handleCreateSession = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setGenerating(true);
    try {
      const created = await api.createInterview({
        target_role: targetRole,
        interview_type: interviewType,
        difficulty,
        topic,
        question_count: questionCount,
      });
      setSessions((prev) => [created, ...prev]);
      setActiveId(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate interview questions.");
    } finally {
      setGenerating(false);
    }
  };

  const handleDeleteSession = async (id: string) => {
    await api.deleteInterview(id);
    setSessions((prev) => prev.filter((s) => s.id !== id));
    if (activeId === id) setActiveId(null);
  };

  const handleSubmitAnswer = async (questionIndex: number) => {
    if (!activeSession) return;
    const text = (answersDraft[questionIndex] || "").trim();
    if (!text) return;
    setError("");
    setEvaluatingIdx(questionIndex);
    try {
      const evalResult = await api.submitInterviewAnswer(activeSession.id, {
        question_index: questionIndex,
        answer_text: text,
      });
      setSessions((prev) =>
        prev.map((sess) =>
          sess.id === activeSession.id
            ? { ...sess, answers: [...sess.answers, evalResult] }
            : sess
        )
      );
      setAnswersDraft((prev) => ({ ...prev, [questionIndex]: "" }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Answer evaluation failed.");
    } finally {
      setEvaluatingIdx(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Interview Preparation"
        description="Generate role-based technical and HR practice questions, submit answers, and receive structured AI evaluations."
      />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <div className="space-y-4">
          <form
            onSubmit={handleCreateSession}
            className="space-y-3 rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
          >
            <h2 className="text-sm font-semibold">New Practice Session</h2>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Target Role
              </label>
              <input
                type="text"
                required
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Type
                </label>
                <select
                  value={interviewType}
                  onChange={(e) =>
                    setInterviewType(e.target.value as "technical" | "hr" | "mixed")
                  }
                  className="w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="technical">Technical</option>
                  <option value="hr">HR / Behavioral</option>
                  <option value="mixed">Mixed</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Difficulty
                </label>
                <select
                  value={difficulty}
                  onChange={(e) =>
                    setDifficulty(e.target.value as "beginner" | "intermediate" | "advanced")
                  }
                  className="w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Topic Focus (optional)
              </label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Questions ({questionCount})
              </label>
              <input
                type="range"
                min={1}
                max={8}
                value={questionCount}
                onChange={(e) => setQuestionCount(Number(e.target.value))}
                className="w-full"
              />
            </div>
            <button
              type="submit"
              disabled={generating}
              className="w-full rounded-md bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
            >
              {generating ? "Generating Questions..." : "Generate Interview Set"}
            </button>
          </form>

          <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Interview History
            </h2>
            <div className="space-y-1.5">
              {sessions.map((sess) => (
                <div
                  key={sess.id}
                  className={`flex items-center justify-between rounded-md px-2.5 py-2 text-xs ${
                    activeId === sess.id
                      ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900"
                      : "hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setActiveId(sess.id)}
                    className="flex-1 text-left"
                  >
                    <div className="font-medium">{sess.target_role}</div>
                    <div className="text-[11px] opacity-75">
                      {sess.interview_type} · {sess.difficulty} ({sess.answers.length}/
                      {sess.questions.length})
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteSession(sess.id)}
                    aria-label="Delete session"
                  >
                    <Trash2 className="h-3.5 w-3.5 opacity-70 hover:opacity-100" />
                  </button>
                </div>
              ))}
              {sessions.length === 0 && (
                <p className="text-xs text-slate-500">No interview sessions yet.</p>
              )}
            </div>
          </div>
        </div>

        <div className="space-y-4">
          {!activeSession ? (
            <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              Generate an interview question set on the left to start practicing.
            </div>
          ) : (
            activeSession.questions.map((q) => {
              const pastAnswers = activeSession.answers.filter(
                (a) => a.question_index === q.index
              );
              return (
                <div
                  key={q.index}
                  className="rounded-lg border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>
                      Question {q.index + 1} · {q.topic}
                    </span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 dark:bg-slate-800">
                      {q.difficulty}
                    </span>
                  </div>
                  <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
                    {q.question}
                  </p>

                  <textarea
                    rows={3}
                    value={answersDraft[q.index] || ""}
                    onChange={(e) =>
                      setAnswersDraft((prev) => ({ ...prev, [q.index]: e.target.value }))
                    }
                    placeholder="Write your answer here for AI evaluation..."
                    className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <button
                    type="button"
                    disabled={evaluatingIdx === q.index || !(answersDraft[q.index] || "").trim()}
                    onClick={() => handleSubmitAnswer(q.index)}
                    className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
                  >
                    {evaluatingIdx === q.index ? "Evaluating..." : "Submit Answer for Evaluation"}
                  </button>

                  {pastAnswers.map((ans) => (
                    <div
                      key={ans.id}
                      className="mt-3 space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950"
                    >
                      <div className="flex items-center justify-between font-semibold">
                        <span>AI Evaluation (Advisory Coaching Feedback)</span>
                        {ans.score !== null && <span>Score: {ans.score}/10</span>}
                      </div>
                      <p className="text-slate-700 dark:text-slate-300">{ans.evaluation_feedback}</p>
                      {ans.strengths.length > 0 && (
                        <div>
                          <span className="font-semibold text-emerald-700 dark:text-emerald-400">
                            Strengths:{" "}
                          </span>
                          {ans.strengths.join("; ")}
                        </div>
                      )}
                      {ans.missing_points.length > 0 && (
                        <div>
                          <span className="font-semibold text-amber-700 dark:text-amber-400">
                            Missing points:{" "}
                          </span>
                          {ans.missing_points.join("; ")}
                        </div>
                      )}
                      {ans.improvements.length > 0 && (
                        <div>
                          <span className="font-semibold">Improvements: </span>
                          {ans.improvements.join("; ")}
                        </div>
                      )}
                      {ans.suggested_answer && (
                        <div className="border-t border-slate-200 pt-2 dark:border-slate-800">
                          <span className="font-semibold">Stronger Example: </span>
                          {ans.suggested_answer}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}

