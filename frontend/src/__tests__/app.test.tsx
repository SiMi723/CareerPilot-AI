import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProfilePage from "@/app/profile/page";
import JobsPage from "@/app/jobs/page";
import AssistantPage from "@/app/assistant/page";
import { api } from "@/lib/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const mockCandidate = {
  id: "00000000-0000-4000-8000-000000000001",
  full_name: "Aarav Mehta",
  email: "aarav@demo.local",
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
  profile_completion: 75,
  profile: {
    id: "p1",
    candidate_id: "00000000-0000-4000-8000-000000000001",
    summary: "CS student building RAG apps.",
    university: "NIT",
    graduation_year: 2026,
    years_of_experience: 0.5,
    experience_level: "intern",
    education: [],
    technical_skills: ["Python", "FastAPI", "RAG"],
    programming_languages: ["Python"],
    frameworks_technologies: ["FastAPI"],
    projects: [{ name: "RAG Assistant", technologies: ["Python"] }],
    work_experience: [],
    internship_experience: [],
    research_experience: [],
    domains_of_interest: ["AI Engineering"],
    target_roles: ["AI Engineer"],
    resume_source_filename: null,
    resume_parsed_at: null,
    updated_at: "2026-12-01T00:00:00Z",
  },
  preferences: {
    id: "pref1",
    candidate_id: "00000000-0000-4000-8000-000000000001",
    target_roles: ["AI Engineer"],
    preferred_locations: ["Bangalore"],
    work_mode_preference: "remote" as const,
    employment_types: ["internship"],
    preferred_industries: ["AI"],
    min_salary: null,
    excluded_categories: [],
    career_interests: ["LLMs"],
    additional_preferences: {},
    preference_history: [],
    updated_at: "2026-12-01T00:00:00Z",
  },
};

const mockJob = {
  id: "job-1",
  external_id: "DEMO-JOB-001",
  title: "AI Engineering Intern - LLM & RAG",
  company: "AetherAI (DEMO)",
  description: "Build LLM pipelines.",
  required_skills: ["Python", "RAG"],
  preferred_skills: ["FastAPI"],
  experience_requirements: "0-1 years",
  min_experience_years: 0,
  experience_level: "intern",
  category: "AI Engineering",
  location: "Remote",
  employment_type: "internship",
  work_mode: "remote",
  salary_min: null,
  salary_max: null,
  salary_currency: null,
  salary_text: null,
  application_url: "https://demo.careerpilot.local/apply/DEMO-JOB-001",
  posted_date: null,
  source: "demo_csv",
  is_demo: true,
  ingested_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

describe("CareerPilot AI Frontend Interactions", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.setItem("careerpilot_candidate_id", mockCandidate.id);
    vi.spyOn(api, "getCandidate").mockResolvedValue(mockCandidate);
    vi.spyOn(api, "listCandidates").mockResolvedValue([mockCandidate]);
    vi.spyOn(api, "listSavedJobs").mockResolvedValue([]);
    vi.spyOn(api, "listConversations").mockResolvedValue([]);
  });

  it("uploads resume and saves edited profile", async () => {
    vi.spyOn(api, "uploadResume").mockResolvedValue({
      candidate_id: mockCandidate.id,
      filename: "cv.pdf",
      extracted_text_length: 420,
      extraction_method: "deterministic_fallback",
      fallback_used: true,
      requires_confirmation: true,
      extracted_profile: {
        full_name: "Aarav Updated",
        email: "aarav@demo.local",
        summary: null,
        university: "NIT",
        graduation_year: 2026,
        education: [],
        technical_skills: ["Python", "FastAPI", "pgvector"],
        programming_languages: ["Python"],
        frameworks_technologies: ["FastAPI"],
        projects: [],
        work_experience: [],
        internship_experience: [],
        research_experience: [],
        domains_of_interest: [],
        target_roles: ["AI Engineer"],
        years_of_experience: 1,
      },
    });
    const updateProfileSpy = vi
      .spyOn(api, "updateCandidateProfile")
      .mockResolvedValue(mockCandidate);
    const updatePrefSpy = vi
      .spyOn(api, "updatePreferences")
      .mockResolvedValue(mockCandidate.preferences);

    const { container } = render(<ProfilePage />);
    await waitFor(() => expect(screen.getByText("Resume & Candidate Profile")).toBeInTheDocument());

    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["%PDF-1.4 dummy"], "cv.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    await waitFor(() =>
      expect(screen.getByText(/Extracted profile from cv\.pdf/i)).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: /Save Profile & Preferences/i }));
    await waitFor(() => {
      expect(updateProfileSpy).toHaveBeenCalled();
      expect(updatePrefSpy).toHaveBeenCalled();
    });
  });

  it("filters jobs and saves a job opportunity", async () => {
    const searchSpy = vi.spyOn(api, "searchJobs").mockResolvedValue({
      query: "Python AI backend engineer",
      mode: "hybrid",
      total: 1,
      page: 1,
      page_size: 10,
      items: [
        {
          job: mockJob,
          semantic_score: 0.88,
          keyword_score: 0.75,
          skill_score: 0.9,
          hybrid_score: 0.86,
          matched_skills: ["Python", "RAG"],
          missing_skills: [],
        },
      ],
    });
    const saveSpy = vi.spyOn(api, "saveJob").mockResolvedValue({
      id: "saved-1",
      candidate_id: mockCandidate.id,
      job_id: mockJob.id,
      match_score: 86,
      notes: null,
      saved_at: "2026-12-01T00:00:00Z",
      job: mockJob,
    });

    render(<JobsPage />);
    await waitFor(() =>
      expect(screen.getByText("AI Engineering Intern - LLM & RAG")).toBeInTheDocument()
    );

    fireEvent.change(screen.getByLabelText("Work mode filter"), {
      target: { value: "remote" },
    });
    await waitFor(() => expect(searchSpy).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("button", { name: /Save Job/i }));
    await waitFor(() => expect(saveSpy).toHaveBeenCalled());
  });

  it("submits chat message, shows fallback/tool indicators, and handles errors", async () => {
    const chatSpy = vi
      .spyOn(api, "agentChat")
      .mockResolvedValueOnce({
        conversation_id: "conv-1",
        candidate_id: mockCandidate.id,
        intent: "job_recommendation",
        agent_message: "Found 1 matching AI internship.",
        recommended_jobs: [
          {
            job_id: mockJob.id,
            title: mockJob.title,
            company: mockJob.company,
            location: mockJob.location,
            work_mode: mockJob.work_mode,
            employment_type: mockJob.employment_type,
            application_url: mockJob.application_url,
            salary_text: "Unavailable",
            match_score: 88,
            matching_skills: ["Python", "RAG"],
            missing_skills: [],
            reason: "Matches Python and RAG.",
            gap_summary: "No critical gaps.",
            is_demo: true,
          },
        ],
        follow_up_suggestion: "Save this job.",
        tool_executions: [
          {
            tool_name: "recommend_jobs",
            arguments: { query: "Find AI jobs" },
            status: "success",
            summary: "Returned 1 job(s)",
          },
        ],
        fallback_used: true,
        active_preferences_snapshot: { work_mode_preference: "remote" },
      })
      .mockRejectedValueOnce(new Error("Backend timeout"));

    render(<AssistantPage />);
    await waitFor(() => expect(screen.getByText("AI Career Assistant")).toBeInTheDocument());

    const input = screen.getByPlaceholderText(/Ask about matching jobs/i);
    fireEvent.change(input, { target: { value: "Find AI jobs" } });
    fireEvent.click(screen.getByRole("button", { name: /Send/i }));

    await waitFor(() => {
      expect(chatSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Found 1 matching AI internship\./i)).toBeInTheDocument();
      expect(screen.getByText(/Deterministic Tool-Calling Fallback Active/i)).toBeInTheDocument();
      expect(screen.getByText(/recommend_jobs: Returned 1 job\(s\)/i)).toBeInTheDocument();
    });

    // Error handling check on second message
    fireEvent.change(input, { target: { value: "Another query" } });
    fireEvent.click(screen.getByRole("button", { name: /Send/i }));
    await waitFor(() => expect(screen.getByText("Backend timeout")).toBeInTheDocument());
  });
});
