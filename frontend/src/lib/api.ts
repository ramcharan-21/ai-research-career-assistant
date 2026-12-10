import type {
  AgentMode,
  CareerRoadmap,
  CitationItem,
  Conversation,
  ConversationDetail,
  DashboardSummary,
  InterviewAnswer,
  InterviewSession,
  KnowledgeAskResponse,
  KnowledgeDocument,
  KnowledgeSearchResponse,
  LearningMilestone,
  ResumeAnalysisReport,
  ResumeItem,
  TokenResponse,
  User,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";
const TOKEN_KEY = "career_assistant_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = "api_error") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const errMsg =
      data?.error?.message || data?.detail || `Request failed (${response.status})`;
    const errCode = data?.error?.code || "api_error";
    throw new ApiError(errMsg, response.status, errCode);
  }
  return data as T;
}

export const api = {
  // Auth & Profile
  register: (payload: { email: string; password: string; full_name: string }) =>
    request<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  me: () => request<User>("/auth/me"),

  updateProfile: (payload: Record<string, unknown>) =>
    request<User>("/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Dashboard
  getDashboardSummary: () => request<DashboardSummary>("/dashboard/summary"),

  // Conversations & SSE Chat
  listConversations: () => request<Conversation[]>("/conversations"),

  createConversation: (title: string, agent_mode: AgentMode = "root_agent") =>
    request<Conversation>("/conversations", {
      method: "POST",
      body: JSON.stringify({ title, agent_mode }),
    }),

  getConversation: (conversationId: string) =>
    request<ConversationDetail>(`/conversations/${conversationId}`),

  deleteConversation: (conversationId: string) =>
    request<void>(`/conversations/${conversationId}`, { method: "DELETE" }),

  async streamMessage(
    conversationId: string,
    payload: { message: string; agent_mode?: AgentMode },
    handlers: {
      onAgent?: (agentName: string) => void;
      onDelta?: (text: string) => void;
      onCitations?: (citations: CitationItem[]) => void;
      onDone?: (data: {
        message_id: string;
        agent_name: string;
        content: string;
        citations: CitationItem[];
      }) => void;
      onError?: (message: string) => void;
    }
  ): Promise<void> {
    const token = getStoredToken();
    const response = await fetch(
      `${API_BASE}/conversations/${conversationId}/messages/stream`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(payload),
      }
    );

    if (!response.ok || !response.body) {
      const errData = await response.json().catch(() => null);
      throw new ApiError(
        errData?.error?.message || `Streaming request failed (${response.status})`,
        response.status
      );
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    const dispatchBlock = (block: string) => {
      const lines = block.split(/\r?\n/);
      let eventName = "message";
      let dataRaw = "";
      for (const line of lines) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataRaw += line.slice(5).trim();
        }
      }
      if (!dataRaw) return;
      const parsed = JSON.parse(dataRaw);
      if (eventName === "agent") handlers.onAgent?.(parsed.agent_name);
      if (eventName === "delta") handlers.onDelta?.(parsed.text || "");
      if (eventName === "citations") handlers.onCitations?.(parsed.citations || []);
      if (eventName === "done") handlers.onDone?.(parsed);
      if (eventName === "error") handlers.onError?.(parsed.message || "Stream error");
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";
      for (const block of blocks) {
        if (block.trim()) dispatchBlock(block);
      }
    }
    if (buffer.trim()) dispatchBlock(buffer);
  },

  // Resume Intelligence
  listResumes: () => request<ResumeItem[]>("/resumes"),

  uploadResume: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<ResumeItem>("/resumes/upload", {
      method: "POST",
      body: form,
    });
  },

  deleteResume: (resumeId: string) =>
    request<void>(`/resumes/${resumeId}`, { method: "DELETE" }),

  analyzeResume: (payload: {
    resume_id: string;
    job_title: string;
    job_description: string;
  }) =>
    request<ResumeAnalysisReport>("/resumes/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listResumeReports: () => request<ResumeAnalysisReport[]>("/resumes/reports"),

  // Interview Preparation
  listInterviews: () => request<InterviewSession[]>("/interviews"),

  createInterview: (payload: {
    target_role: string;
    interview_type: "technical" | "hr" | "mixed";
    difficulty: "beginner" | "intermediate" | "advanced";
    topic: string;
    question_count: number;
  }) =>
    request<InterviewSession>("/interviews", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteInterview: (sessionId: string) =>
    request<void>(`/interviews/${sessionId}`, { method: "DELETE" }),

  submitInterviewAnswer: (
    sessionId: string,
    payload: { question_index: number; answer_text: string }
  ) =>
    request<InterviewAnswer>(`/interviews/${sessionId}/answers`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Research & Knowledge Hub
  listKnowledgeDocuments: () =>
    request<KnowledgeDocument[]>("/knowledge/documents"),

  listSharedKnowledgeDocuments: () =>
    request<{
      success: boolean;
      documents: Array<{
        source: string;
        relative_source: string;
        file_type: string;
        chunk_count: number;
      }>;
      total_documents: number;
      total_chunks_in_store: number;
    }>("/knowledge/shared"),

  uploadKnowledgeDocument: (
    file: File,
    chunkSize = 500,
    chunkOverlap = 100
  ) => {
    const form = new FormData();
    form.append("file", file);
    form.append("chunk_size", String(chunkSize));
    form.append("chunk_overlap", String(chunkOverlap));
    return request<{
      status: string;
      message: string;
      document: KnowledgeDocument;
    }>("/knowledge/documents/upload", {
      method: "POST",
      body: form,
    });
  },

  reindexKnowledgeDocuments: () =>
    request<{
      indexed: number;
      skipped_duplicates: number;
      failed: number;
      total_documents: number;
    }>("/knowledge/reindex", { method: "POST" }),

  deleteKnowledgeDocument: (documentId: string) =>
    request<void>(`/knowledge/documents/${documentId}`, { method: "DELETE" }),

  searchKnowledge: (payload: {
    query: string;
    top_k: number;
    scope: "private" | "shared" | "all";
  }) =>
    request<KnowledgeSearchResponse>("/knowledge/search", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  askKnowledge: (payload: {
    question: string;
    top_k: number;
    scope: "private" | "shared" | "all";
  }) =>
    request<KnowledgeAskResponse>("/knowledge/ask", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Career Roadmaps
  listRoadmaps: () => request<CareerRoadmap[]>("/roadmaps"),

  createRoadmap: (payload: {
    title: string;
    target_role: string;
    experience_level: string;
    summary: string;
    recommended_skills: string[];
    milestones: Array<{
      title: string;
      description: string;
      skills: string[];
      estimated_hours: number;
    }>;
  }) =>
    request<CareerRoadmap>("/roadmaps", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  generateRoadmap: (payload: {
    target_role: string;
    experience_level: string;
    current_skills: string[];
    focus_areas: string;
  }) =>
    request<CareerRoadmap>("/roadmaps/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteRoadmap: (roadmapId: string) =>
    request<void>(`/roadmaps/${roadmapId}`, { method: "DELETE" }),

  toggleMilestone: (milestoneId: string, is_completed: boolean) =>
    request<LearningMilestone>(`/roadmaps/milestones/${milestoneId}`, {
      method: "PATCH",
      body: JSON.stringify({ is_completed }),
    }),
};

