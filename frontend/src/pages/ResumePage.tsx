import React, { useEffect, useState } from "react";
import { AlertCircle, Trash2, Upload } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { api, ApiError } from "../lib/api";
import type { ResumeAnalysisReport, ResumeItem } from "../types/api";

export function ResumePage() {
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [reports, setReports] = useState<ResumeAnalysisReport[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState("");
  const [jobTitle, setJobTitle] = useState("AI / ML Engineer");
  const [jobDescription, setJobDescription] = useState("");
  const [activeReport, setActiveReport] = useState<ResumeAnalysisReport | null>(null);
  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState("");

  const loadData = async () => {
    const [resList, repList] = await Promise.all([
      api.listResumes(),
      api.listResumeReports(),
    ]);
    setResumes(resList);
    setReports(repList);
    if (!selectedResumeId && resList.length > 0) {
      setSelectedResumeId(resList[0].id);
    }
    if (!activeReport && repList.length > 0) {
      setActiveReport(repList[0]);
    }
  };

  useEffect(() => {
    loadData().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Failed to load resumes.")
    );
  }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    setUploading(true);
    try {
      const uploaded = await api.uploadResume(file);
      setResumes((prev) => [uploaded, ...prev]);
      setSelectedResumeId(uploaded.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Resume upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleDeleteResume = async (id: string) => {
    await api.deleteResume(id);
    setResumes((prev) => prev.filter((r) => r.id !== id));
    setReports((prev) => prev.filter((rep) => rep.resume_id !== id));
    if (selectedResumeId === id) setSelectedResumeId("");
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedResumeId || !jobDescription.trim()) return;
    setError("");
    setAnalyzing(true);
    try {
      const report = await api.analyzeResume({
        resume_id: selectedResumeId,
        job_title: jobTitle,
        job_description: jobDescription,
      });
      setReports((prev) => [report, ...prev]);
      setActiveReport(report);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Resume Intelligence"
        description="Upload PDF or DOCX resumes, extract technical skills, and measure recognized skill keyword coverage against target job descriptions."
      />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-5">
          <div className="rounded-lg border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">1. Upload Resume (PDF or DOCX)</h2>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-md border border-dashed border-slate-300 px-4 py-6 text-sm text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-800/50">
              <Upload className="h-4 w-4" />
              <span>{uploading ? "Uploading and parsing..." : "Choose PDF or DOCX file (max 10 MB)"}</span>
              <input
                type="file"
                accept=".pdf,.docx"
                onChange={handleUpload}
                className="hidden"
                disabled={uploading}
              />
            </label>

            <div className="mt-4 space-y-2">
              {resumes.map((resume) => (
                <div
                  key={resume.id}
                  className={`flex items-center justify-between rounded-md border px-3 py-2 text-xs ${
                    selectedResumeId === resume.id
                      ? "border-slate-900 bg-slate-50 dark:border-slate-200 dark:bg-slate-800"
                      : "border-slate-200 dark:border-slate-800"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setSelectedResumeId(resume.id)}
                    className="flex-1 text-left"
                  >
                    <div className="font-medium text-slate-900 dark:text-slate-100">
                      {resume.filename}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {resume.extracted_skills.length} detected skills ·{" "}
                      {Math.round(resume.file_size_bytes / 1024)} KB
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteResume(resume.id)}
                    className="text-slate-400 hover:text-rose-600"
                    aria-label="Delete resume"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
              {resumes.length === 0 && (
                <p className="text-xs text-slate-500">No resumes uploaded yet.</p>
              )}
            </div>
          </div>

          <form
            onSubmit={handleAnalyze}
            className="rounded-lg border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900"
          >
            <h2 className="text-sm font-semibold">2. Match Against Job Description</h2>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Target Role Title
              </label>
              <input
                type="text"
                value={jobTitle}
                onChange={(e) => setJobTitle(e.target.value)}
                required
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Job Description
              </label>
              <textarea
                rows={6}
                required
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                placeholder="Paste the full job description including required technical skills..."
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <button
              type="submit"
              disabled={analyzing || !selectedResumeId}
              className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
            >
              {analyzing ? "Analyzing..." : "Run Resume Analysis"}
            </button>
          </form>
        </div>

        <div className="space-y-5">
          {activeReport ? (
            <div className="rounded-lg border border-slate-200 bg-white p-5 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-start justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
                <div>
                  <h2 className="text-base font-semibold">{activeReport.job_title}</h2>
                  <p className="text-xs text-slate-500">
                    Generated {new Date(activeReport.created_at).toLocaleString()}
                  </p>
                </div>
                <div className="text-right">
                  <div className="text-2xl font-bold">{activeReport.match_percentage}%</div>
                  <div className="text-[11px] text-slate-500">Keyword Coverage</div>
                </div>
              </div>

              <div className="flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-300">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{activeReport.score_note}</span>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <h3 className="mb-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                    Matched Skills ({activeReport.matched_skills.length})
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {activeReport.matched_skills.map((skill) => (
                      <span
                        key={skill}
                        className="rounded bg-emerald-100 px-2 py-0.5 text-xs text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
                <div>
                  <h3 className="mb-1.5 text-xs font-semibold text-rose-700 dark:text-rose-400">
                    Missing Skills ({activeReport.missing_skills.length})
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {activeReport.missing_skills.map((skill) => (
                      <span
                        key={skill}
                        className="rounded bg-rose-100 px-2 py-0.5 text-xs text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              </div>

              {activeReport.relevant_projects.length > 0 && (
                <div>
                  <h3 className="mb-1.5 text-xs font-semibold">Relevant Projects</h3>
                  <ul className="space-y-2">
                    {activeReport.relevant_projects.map((proj, idx) => (
                      <li
                        key={idx}
                        className="rounded border border-slate-200 p-2.5 text-xs dark:border-slate-800"
                      >
                        <div className="font-medium">{proj.project}</div>
                        <div className="mt-1 text-slate-600 dark:text-slate-400">
                          Skills: {proj.relevant_skills.join(", ")}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div>
                <h3 className="mb-1.5 text-xs font-semibold">Recommendations</h3>
                <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700 dark:text-slate-300">
                  {activeReport.recommendations.map((rec, idx) => (
                    <li key={idx}>{rec}</li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              Upload a resume and run an analysis to view matched skills, missing skills, and
              recommendations.
            </div>
          )}

          {reports.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Saved Analysis Reports
              </h3>
              <div className="space-y-1.5">
                {reports.map((rep) => (
                  <button
                    key={rep.id}
                    type="button"
                    onClick={() => setActiveReport(rep)}
                    className={`flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-xs ${
                      activeReport?.id === rep.id
                        ? "bg-slate-100 font-medium dark:bg-slate-800"
                        : "hover:bg-slate-50 dark:hover:bg-slate-800/50"
                    }`}
                  >
                    <span>{rep.job_title}</span>
                    <span>{rep.match_percentage}%</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

