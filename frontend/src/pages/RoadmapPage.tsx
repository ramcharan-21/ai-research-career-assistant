import React, { useEffect, useState } from "react";
import { CheckCircle2, Circle, Plus, Sparkles, Trash2 } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { api, ApiError } from "../lib/api";
import type { CareerRoadmap } from "../types/api";

export function RoadmapPage() {
  const [roadmaps, setRoadmaps] = useState<CareerRoadmap[]>([]);
  const [targetRole, setTargetRole] = useState("Applied AI Engineer");
  const [experienceLevel, setExperienceLevel] = useState("intermediate");
  const [skillsInput, setSkillsInput] = useState("Python, FastAPI, SQL");
  const [focusAreas, setFocusAreas] = useState("Production RAG, Evaluation, Docker");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .listRoadmaps()
      .then(setRoadmaps)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load roadmaps.")
      );
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setGenerating(true);
    try {
      const created = await api.generateRoadmap({
        target_role: targetRole,
        experience_level: experienceLevel,
        current_skills: skillsInput
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        focus_areas: focusAreas,
      });
      setRoadmaps((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate roadmap.");
    } finally {
      setGenerating(false);
    }
  };

  const handleToggleMilestone = async (
    roadmapId: string,
    milestoneId: string,
    nextCompleted: boolean
  ) => {
    const updated = await api.toggleMilestone(milestoneId, nextCompleted);
    setRoadmaps((prev) =>
      prev.map((rm) =>
        rm.id === roadmapId
          ? {
              ...rm,
              milestones: rm.milestones.map((m) => (m.id === milestoneId ? updated : m)),
            }
          : rm
      )
    );
  };

  const handleDeleteRoadmap = async (id: string) => {
    await api.deleteRoadmap(id);
    setRoadmaps((prev) => prev.filter((r) => r.id !== id));
  };

  return (
    <div>
      <PageHeader
        title="Career Roadmap"
        description="Generate personalized learning plans, track milestone completion, and organize target skills."
      />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <form
          onSubmit={handleGenerate}
          className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex items-center gap-1.5 text-sm font-semibold">
            <Sparkles className="h-4 w-4" />
            <span>Generate AI Roadmap</span>
          </div>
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
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Experience Level
            </label>
            <select
              value={experienceLevel}
              onChange={(e) => setExperienceLevel(e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Current Skills (comma separated)
            </label>
            <input
              type="text"
              value={skillsInput}
              onChange={(e) => setSkillsInput(e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Focus Areas
            </label>
            <textarea
              rows={3}
              value={focusAreas}
              onChange={(e) => setFocusAreas(e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <button
            type="submit"
            disabled={generating}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
          >
            <Plus className="h-3.5 w-3.5" />
            {generating ? "Generating Roadmap..." : "Create Personalized Roadmap"}
          </button>
        </form>

        <div className="space-y-5">
          {roadmaps.length === 0 ? (
            <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              No career roadmaps saved yet. Generate your first roadmap using the form on the left.
            </div>
          ) : (
            roadmaps.map((rm) => {
              const completed = rm.milestones.filter((m) => m.is_completed).length;
              const pct =
                rm.milestones.length > 0
                  ? Math.round((completed / rm.milestones.length) * 100)
                  : 0;
              return (
                <div
                  key={rm.id}
                  className="rounded-lg border border-slate-200 bg-white p-5 space-y-4 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h2 className="text-base font-semibold">{rm.title}</h2>
                      <p className="text-xs text-slate-500">
                        {rm.target_role} · {rm.experience_level} · {completed}/
                        {rm.milestones.length} milestones ({pct}%)
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDeleteRoadmap(rm.id)}
                      className="text-slate-400 hover:text-rose-600"
                      aria-label="Delete roadmap"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  {rm.summary && (
                    <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                      {rm.summary}
                    </p>
                  )}

                  {rm.recommended_skills.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {rm.recommended_skills.map((skill) => (
                        <span
                          key={skill}
                          className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        >
                          {skill}
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className="h-full bg-slate-900 transition-all dark:bg-slate-100"
                      style={{ width: `${pct}%` }}
                    />
                  </div>

                  <div className="space-y-2">
                    {rm.milestones.map((m) => (
                      <div
                        key={m.id}
                        className="flex items-start gap-3 rounded-md border border-slate-200 p-3 dark:border-slate-800"
                      >
                        <button
                          type="button"
                          onClick={() => handleToggleMilestone(rm.id, m.id, !m.is_completed)}
                          className="mt-0.5 text-slate-700 dark:text-slate-300"
                          aria-label={m.is_completed ? "Mark incomplete" : "Mark completed"}
                        >
                          {m.is_completed ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                          ) : (
                            <Circle className="h-4 w-4" />
                          )}
                        </button>
                        <div className="flex-1">
                          <div className="flex items-center justify-between text-xs font-medium">
                            <span className={m.is_completed ? "line-through opacity-60" : ""}>
                              {m.title}
                            </span>
                            <span className="text-[11px] text-slate-500">{m.estimated_hours}h</span>
                          </div>
                          {m.description && (
                            <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                              {m.description}
                            </p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}

