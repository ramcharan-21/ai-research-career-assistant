import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../contexts/AuthContext";
import { ThemeProvider } from "../contexts/ThemeContext";
import { MarkdownRenderer } from "../components/MarkdownRenderer";
import { DashboardPage } from "../pages/DashboardPage";
import { ResumePage } from "../pages/ResumePage";

describe("AI Research & Career Assistant Frontend", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("redirects unauthenticated users to the sign-in page", () => {
    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/Sign in to Career Assistant/i)).toBeInTheDocument();
  });

  it("renders real dashboard metrics from the backend API", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          total_conversations: 3,
          total_messages: 12,
          total_resumes: 1,
          total_resume_reports: 2,
          average_keyword_match: 75.0,
          latest_keyword_match: 80.0,
          total_interview_sessions: 2,
          total_interview_answers: 4,
          average_interview_score: 8.5,
          private_knowledge_documents: 1,
          private_knowledge_chunks: 4,
          shared_knowledge_documents: 4,
          shared_knowledge_chunks: 13,
          total_roadmaps: 1,
          total_milestones: 4,
          completed_milestones: 2,
          roadmap_completion_percentage: 50.0,
          recent_activity: [],
          recent_reports: [],
          recent_interviews: [],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Workspace Dashboard")).toBeInTheDocument();
    expect(await screen.findByText(/Latest keyword coverage: 80%/i)).toBeInTheDocument();
    expect(await screen.findByText(/Avg score: 8.5\/10/i)).toBeInTheDocument();
    expect(await screen.findByText("50%")).toBeInTheDocument();
  });

  it("displays the honest keyword coverage note on Resume Intelligence", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify([]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify([
            {
              id: "rep-1",
              resume_id: "res-1",
              job_title: "ML Engineer",
              job_description: "Python FastAPI",
              required_skills: ["Python", "FastAPI"],
              matched_skills: ["Python"],
              missing_skills: ["FastAPI"],
              match_percentage: 50.0,
              relevant_projects: [],
              recommendations: ["Learn or strengthen FastAPI."],
              score_note:
                "This is a recognized keyword coverage score, not a hiring probability or complete ATS score.",
              created_at: new Date().toISOString(),
            },
          ]),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );

    render(
      <MemoryRouter>
        <ResumePage />
      </MemoryRouter>
    );

    expect(
      await screen.findByText(/not a hiring probability or complete ATS score/i)
    ).toBeInTheDocument();
  });

  it("neutralizes raw HTML and javascript: links in MarkdownRenderer", () => {
    const { container } = render(
      <MarkdownRenderer
        content={
          'Safe text <script>window.__xss=1</script> and [bad link](javascript:alert(1)) and [ok](https://example.com)'
        }
      />
    );
    expect(container.querySelector("script")).toBeNull();
    const links = Array.from(container.querySelectorAll("a"));
    const bad = links.find((a) => a.textContent === "bad link");
    expect(bad?.getAttribute("href") || "").toBe("");
    const ok = links.find((a) => a.textContent === "ok");
    expect(ok?.getAttribute("href")).toBe("https://example.com");
  });
});

