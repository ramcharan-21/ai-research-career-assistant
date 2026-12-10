export type AgentMode =
  | "root_agent"
  | "career_planning_agent"
  | "interview_question_agent"
  | "answer_evaluation_agent"
  | "resume_intelligence_agent"
  | "knowledge_retrieval_agent";

export interface UserProfile {
  id: string;
  user_id: string;
  target_role: string;
  experience_level: string;
  headline: string;
  bio: string;
  preferred_theme: "light" | "dark" | "system";
  skills: string[];
  goals: string;
  updated_at: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
  profile: UserProfile | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface CitationItem {
  source: string;
  citation: string;
  similarity_score: number;
  excerpt: string;
  scope?: "private" | "shared";
  chunk_index?: number;
  total_chunks?: number;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  agent_name: string;
  content: string;
  citations: CitationItem[];
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  agent_mode: AgentMode;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[];
}

export interface ResumeItem {
  id: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  character_count: number;
  extracted_skills: string[];
  candidate_profile: Record<string, unknown>;
  created_at: string;
}

export interface RelevantProject {
  project: string;
  relevant_skills: string[];
  relevance_note: string;
}

export interface ResumeAnalysisReport {
  id: string;
  resume_id: string;
  job_title: string;
  job_description: string;
  required_skills: string[];
  matched_skills: string[];
  missing_skills: string[];
  match_percentage: number;
  relevant_projects: RelevantProject[];
  recommendations: string[];
  score_note: string;
  created_at: string;
}

export interface InterviewQuestion {
  index: number;
  question: string;
  topic: string;
  difficulty: string;
  type: string;
}

export interface InterviewAnswer {
  id: string;
  session_id: string;
  question_index: number;
  question_text: string;
  answer_text: string;
  evaluation_feedback: string;
  strengths: string[];
  missing_points: string[];
  improvements: string[];
  suggested_answer: string;
  score: number | null;
  created_at: string;
}

export interface InterviewSession {
  id: string;
  target_role: string;
  interview_type: "technical" | "hr" | "mixed";
  difficulty: "beginner" | "intermediate" | "advanced";
  topic: string;
  questions: InterviewQuestion[];
  answers: InterviewAnswer[];
  created_at: string;
}

export interface KnowledgeDocument {
  id: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  content_hash: string;
  chunk_count: number;
  chunk_size: number;
  chunk_overlap: number;
  collection_name: string;
  indexed_at: string;
  created_at: string;
}

export interface KnowledgeSearchHit {
  source: string;
  relative_source: string;
  file_type: string;
  chunk_index: number;
  total_chunks: number;
  similarity_score: number;
  citation: string;
  excerpt: string;
  scope: "private" | "shared";
}

export interface KnowledgeSearchResponse {
  query: string;
  scope: string;
  empty_knowledge_base: boolean;
  content_trust_policy: string;
  results: KnowledgeSearchHit[];
}

export interface KnowledgeAskResponse {
  question: string;
  answer: string;
  citations: KnowledgeSearchHit[];
  content_trust_policy: string;
}

export interface LearningMilestone {
  id: string;
  roadmap_id: string;
  order_index: number;
  title: string;
  description: string;
  skills: string[];
  estimated_hours: number;
  is_completed: boolean;
  completed_at: string | null;
  created_at: string;
}

export interface CareerRoadmap {
  id: string;
  title: string;
  target_role: string;
  experience_level: string;
  summary: string;
  recommended_skills: string[];
  milestones: LearningMilestone[];
  created_at: string;
  updated_at: string;
}

export interface DashboardSummary {
  total_conversations: number;
  total_messages: number;
  total_resumes: number;
  total_resume_reports: number;
  average_keyword_match: number | null;
  latest_keyword_match: number | null;
  total_interview_sessions: number;
  total_interview_answers: number;
  average_interview_score: number | null;
  private_knowledge_documents: number;
  private_knowledge_chunks: number;
  shared_knowledge_documents: number;
  shared_knowledge_chunks: number;
  total_roadmaps: number;
  total_milestones: number;
  completed_milestones: number;
  roadmap_completion_percentage: number;
  recent_activity: Array<{
    id: string;
    category: string;
    title: string;
    detail: string;
    timestamp: string;
  }>;
  recent_reports: Array<{
    id: string;
    job_title: string;
    match_percentage: number;
    matched_count: number;
    missing_count: number;
    created_at: string;
  }>;
  recent_interviews: Array<{
    id: string;
    target_role: string;
    interview_type: string;
    difficulty: string;
    question_count: number;
    answer_count: number;
    created_at: string;
  }>;
}

