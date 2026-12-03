export interface EducationItem {
  degree?: string | null;
  field_of_study?: string | null;
  institution?: string | null;
  graduation_year?: number | null;
  gpa?: string | null;
}

export interface ProjectItem {
  name: string;
  description?: string | null;
  technologies: string[];
  url?: string | null;
}

export interface ExperienceItem {
  title: string;
  organization?: string | null;
  duration?: string | null;
  description?: string | null;
  skills: string[];
}

export interface CandidateProfile {
  id: string;
  candidate_id: string;
  summary: string | null;
  university: string | null;
  graduation_year: number | null;
  years_of_experience: number | null;
  experience_level: string | null;
  education: EducationItem[];
  technical_skills: string[];
  programming_languages: string[];
  frameworks_technologies: string[];
  projects: ProjectItem[];
  work_experience: ExperienceItem[];
  internship_experience: ExperienceItem[];
  research_experience: ExperienceItem[];
  domains_of_interest: string[];
  target_roles: string[];
  resume_source_filename: string | null;
  resume_parsed_at: string | null;
  updated_at: string;
}

export interface CandidatePreferences {
  id: string;
  candidate_id: string;
  target_roles: string[];
  preferred_locations: string[];
  work_mode_preference: "remote" | "hybrid" | "on-site" | "any" | null;
  employment_types: string[];
  preferred_industries: string[];
  min_salary: number | null;
  excluded_categories: string[];
  career_interests: string[];
  additional_preferences: Record<string, unknown>;
  preference_history: Array<{
    timestamp: string;
    source: string;
    changes: unknown;
  }>;
  updated_at: string;
}

export interface Candidate {
  id: string;
  full_name: string | null;
  email: string | null;
  created_at: string;
  updated_at: string;
  profile: CandidateProfile | null;
  preferences: CandidatePreferences | null;
  profile_completion: number;
}

export interface ResumeParseResponse {
  candidate_id: string;
  filename: string;
  extracted_text_length: number;
  extraction_method: string;
  fallback_used: boolean;
  extracted_profile: {
    full_name: string | null;
    email: string | null;
    summary: string | null;
    university: string | null;
    graduation_year: number | null;
    education: EducationItem[];
    technical_skills: string[];
    programming_languages: string[];
    frameworks_technologies: string[];
    projects: ProjectItem[];
    work_experience: ExperienceItem[];
    internship_experience: ExperienceItem[];
    research_experience: ExperienceItem[];
    domains_of_interest: string[];
    target_roles: string[];
    years_of_experience: number | null;
  };
  requires_confirmation: boolean;
}

export interface Job {
  id: string;
  external_id: string;
  title: string;
  company: string;
  description: string;
  required_skills: string[];
  preferred_skills: string[];
  experience_requirements: string;
  min_experience_years: number | null;
  experience_level: string;
  category: string;
  location: string;
  employment_type: string;
  work_mode: string;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_text: string | null;
  application_url: string;
  posted_date: string | null;
  source: string;
  is_demo: boolean;
  ingested_at: string;
  updated_at: string;
}

export interface JobSearchResultItem {
  job: Job;
  semantic_score: number;
  keyword_score: number;
  skill_score: number;
  hybrid_score: number;
  matched_skills: string[];
  missing_skills: string[];
}

export interface JobSearchResponse {
  query: string;
  mode: string;
  total: number;
  page: number;
  page_size: number;
  items: JobSearchResultItem[];
}

export interface ScoreBreakdown {
  semantic_similarity: number;
  skill_overlap: number;
  keyword_relevance: number;
  preference_compatibility: number;
  weights_used: Record<string, number>;
}

export interface RecommendedJob {
  job: Job;
  match_score: number;
  score_breakdown: ScoreBreakdown;
  matching_skills: string[];
  missing_required_skills: string[];
  relevant_experience: string[];
  location_compatibility: string;
  why_suitable: string;
  potential_gaps: string;
  explanation_source: string;
}

export interface RecommendationResponse {
  candidate_id: string;
  query: string;
  score_disclaimer: string;
  total_evaluated: number;
  recommendations: RecommendedJob[];
}

export interface SavedJob {
  id: string;
  candidate_id: string;
  job_id: string;
  match_score: number | null;
  notes: string | null;
  saved_at: string;
  job: Job;
}

export interface ToolExecutionRecord {
  tool_name: string;
  arguments: Record<string, unknown>;
  status: string;
  summary: string;
}

export interface AgentJobRecommendationItem {
  job_id: string;
  title: string;
  company: string;
  location: string;
  work_mode: string;
  employment_type: string;
  application_url: string;
  salary_text: string | null;
  match_score: number;
  matching_skills: string[];
  missing_skills: string[];
  reason: string;
  gap_summary: string;
  is_demo: boolean;
}

export interface AgentChatResponse {
  conversation_id: string;
  candidate_id: string;
  intent: string;
  agent_message: string;
  recommended_jobs: AgentJobRecommendationItem[];
  follow_up_suggestion: string;
  tool_executions: ToolExecutionRecord[];
  fallback_used: boolean;
  active_preferences_snapshot: Record<string, unknown>;
}

export interface ConversationMessage {
  id: string;
  conversation_id: string;
  role: string;
  content: string;
  intent: string | null;
  tool_calls: ToolExecutionRecord[];
  recommendations: AgentJobRecommendationItem[];
  follow_up_suggestion: string | null;
  fallback_used: boolean;
  created_at: string;
}

export interface Conversation {
  id: string;
  candidate_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ConversationMessage[];
}

export interface MethodMetrics {
  method: string;
  precision_at_5: number;
  precision_at_10: number;
  recall_at_5: number;
  recall_at_10: number;
  ndcg_at_5: number;
  ndcg_at_10: number;
  mrr: number;
}

export interface EvaluationReport {
  generated_at: string;
  is_benchmark_data: boolean;
  dataset_size_jobs: number;
  dataset_size_queries: number;
  embedding_model: string;
  retrieval_comparison: MethodMetrics[];
  explanation_evaluation: {
    total_evaluated: number;
    groundedness_rate: number;
    correctness_rate: number;
    completeness_rate: number;
    unsupported_claim_rate: number;
    details: Array<Record<string, unknown>>;
  };
  query_results: Array<{
    query_key: string;
    query_text: string;
    category: string;
    relevant_count: number;
    keyword_top5_ids: string[];
    semantic_top5_ids: string[];
    hybrid_top5_ids: string[];
    per_method: Record<string, Record<string, number>>;
  }>;
  notes: string;
}

export interface HealthStatus {
  status: string;
  app: string;
  database: { connected: boolean; detail: string };
  llm: { provider: string; model: string; configured: boolean; mode: string };
  embeddings: { model: string; dimension: number; fallback_active: boolean };
  inventory: { jobs: number; job_embeddings: number };
  ranking_weights: Record<string, number>;
}
