"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Bookmark,
  CheckCircle2,
  FileUser,
  MessageSquareText,
  Search,
  Sparkles,
} from "lucide-react";
import { JobCard } from "@/components/JobCard";
import { Badge, Card } from "@/components/ui/primitives";
import { useCandidate } from "@/hooks/useCandidate";
import { api } from "@/lib/api";
import type { HealthStatus, Job, RecommendedJob, SavedJob } from "@/types";

export default function DashboardPage() {
  const router = useRouter();
  const { candidate, loading: candLoading, error: candError } = useCandidate();
  const [quickQuery, setQuickQuery] = useState("");
  const [recommendations, setRecommendations] = useState<RecommendedJob[]>([]);
  const [savedJobs, setSavedJobs] = useState<SavedJob[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loadingRecs, setLoadingRecs] = useState(false);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    if (!candidate) return;
    setLoadingRecs(true);
    Promise.all([
      api.getRecommendations({
        candidate_id: candidate.id,
        limit: 6,
        include_llm_explanations: false,
      }),
      api.listSavedJobs(candidate.id),
    ])
      .then(([recRes, savedRes]) => {
        setRecommendations(recRes.recommendations);
        setSavedJobs(savedRes);
      })
      .catch((err) => {
        setErrorMsg(err instanceof Error ? err.message : "Failed to load dashboard data");
      })
      .finally(() => setLoadingRecs(false));
  }, [candidate]);

  const savedJobIds = new Set(savedJobs.map((s) => s.job_id));

  const handleSaveJob = async (job: Job, score?: number) => {
    if (!candidate) return;
    try {
      const saved = await api.saveJob({
        candidate_id: candidate.id,
        job_id: job.id,
        match_score: score,
      });
      setSavedJobs((prev) => [saved, ...prev.filter((p) => p.job_id !== job.id)]);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not save job");
    }
  };

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = quickQuery.trim();
    router.push(q ? `/jobs?q=${encodeURIComponent(q)}` : "/jobs");
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <Card className="p-6 bg-white">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge className="bg-indigo-50 text-indigo-700 border-indigo-200">
                CareerPilot AI
              </Badge>
              {health && (
                <Badge
                  className={
                    health.llm.configured
                      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                      : "bg-amber-50 text-amber-700 border-amber-200"
                  }
                >
                  {health.llm.configured ? "Gemini Agent Active" : "Deterministic Fallback Mode"}
                </Badge>
              )}
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Welcome back{candidate?.full_name ? `, ${candidate.full_name}` : ""}
            </h1>
            <p className="text-sm text-slate-600 max-w-2xl">
              Your personal AI career agent combines resume intelligence, persistent preferences,
              and pgvector hybrid semantic retrieval to surface explainable opportunities.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              href="/profile"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <FileUser className="h-4 w-4 text-indigo-600" />
              Update Resume & Profile
            </Link>
            <Link
              href="/assistant"
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              <MessageSquareText className="h-4 w-4" />
              Ask Career Agent
            </Link>
          </div>
        </div>

        <form onSubmit={handleQuickSearch} className="mt-5 flex flex-col sm:flex-row gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={quickQuery}
              onChange={(e) => setQuickQuery(e.target.value)}
              placeholder="Search jobs naturally (e.g. 'Remote AI engineering internship with Python and RAG')..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 pl-10 pr-4 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:bg-slate-800"
          >
            Search Jobs
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>
      </Card>

      {(candError || errorMsg) && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {candError || errorMsg}
        </div>
      )}

      {/* Metrics Summary Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Profile Completion
          </div>
          <div className="mt-2 flex items-end justify-between">
            <span className="text-2xl font-bold text-slate-900">
              {candLoading ? "..." : `${candidate?.profile_completion ?? 0}%`}
            </span>
            <Link href="/profile" className="text-xs font-medium text-indigo-600 hover:underline">
              Edit profile
            </Link>
          </div>
          <div className="mt-2 h-2 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full bg-indigo-600 transition-all"
              style={{ width: `${candidate?.profile_completion ?? 0}%` }}
            />
          </div>
        </Card>

        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Recommended Jobs
          </div>
          <div className="mt-2 flex items-end justify-between">
            <span className="text-2xl font-bold text-slate-900">{recommendations.length}</span>
            <Sparkles className="h-5 w-5 text-indigo-500" />
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Ranked via hybrid semantic + skill formula
          </p>
        </Card>

        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Saved Shortlist
          </div>
          <div className="mt-2 flex items-end justify-between">
            <span className="text-2xl font-bold text-slate-900">{savedJobs.length}</span>
            <Link href="/saved" className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline">
              <Bookmark className="h-3.5 w-3.5" />
              View saved
            </Link>
          </div>
          <p className="mt-1 text-xs text-slate-500">Persisted in PostgreSQL</p>
        </Card>

        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Indexed Job Database
          </div>
          <div className="mt-2 flex items-end justify-between">
            <span className="text-2xl font-bold text-slate-900">
              {health?.inventory.jobs ?? "—"}
            </span>
            <CheckCircle2 className="h-5 w-5 text-emerald-500" />
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {health?.inventory.job_embeddings ?? 0} pgvector embeddings active
          </p>
        </Card>
      </div>

      {/* Recent Activity / Remembered Preferences */}
      {candidate?.preferences && (
        <Card className="p-4 flex flex-wrap items-center justify-between gap-3 bg-indigo-50/40 border-indigo-100">
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-700">
            <span className="font-semibold text-indigo-900">Active Remembered Preferences:</span>
            {candidate.preferences.work_mode_preference && (
              <Badge className="bg-white text-indigo-700 border-indigo-200">
                Mode: {candidate.preferences.work_mode_preference}
              </Badge>
            )}
            {candidate.preferences.preferred_locations.map((loc) => (
              <Badge key={loc} className="bg-white text-slate-700 border-slate-200">
                Location: {loc}
              </Badge>
            ))}
            {candidate.preferences.target_roles.map((role) => (
              <Badge key={role} className="bg-white text-slate-700 border-slate-200">
                Role: {role}
              </Badge>
            ))}
            {candidate.preferences.career_interests.map((interest) => (
              <Badge key={interest} className="bg-white text-slate-700 border-slate-200">
                Interest: {interest}
              </Badge>
            ))}
          </div>
          <Link href="/profile" className="text-xs font-medium text-indigo-700 hover:underline">
            Manage Preferences →
          </Link>
        </Card>
      )}

      {/* Personalised Recommendations */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Personalised Job Recommendations
            </h2>
            <p className="text-xs text-slate-500">
              Match scores (0–100) reflect heuristic semantic, skill, keyword, and preference relevance—not hiring probability.
            </p>
          </div>
          <Link href="/jobs" className="text-sm font-medium text-indigo-600 hover:underline">
            Explore all jobs →
          </Link>
        </div>

        {loadingRecs ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {[1, 2, 3, 4].map((i) => (
              <Card key={i} className="p-5 h-52 animate-pulse bg-slate-100/70" />
            ))}
          </div>
        ) : recommendations.length === 0 ? (
          <Card className="p-8 text-center text-sm text-slate-600">
            No recommendations available yet. Upload your resume or seed demo jobs to begin.
          </Card>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {recommendations.map((rec) => (
              <JobCard
                key={rec.job.id}
                job={rec.job}
                matchScore={rec.match_score}
                matchingSkills={rec.matching_skills}
                missingSkills={rec.missing_required_skills}
                whySuitable={rec.why_suitable}
                potentialGaps={rec.potential_gaps}
                isSaved={savedJobIds.has(rec.job.id)}
                onSave={handleSaveJob}
                onViewDetails={setSelectedJob}
              />
            ))}
          </div>
        )}
      </div>

      {/* Job Detail Modal */}
      {selectedJob && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <Card className="max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h3 className="text-xl font-bold text-slate-900">{selectedJob.title}</h3>
                <p className="text-sm text-slate-600">
                  {selectedJob.company} • {selectedJob.location} ({selectedJob.work_mode})
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedJob(null)}
                className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                Close
              </button>
            </div>
            <p className="text-sm text-slate-700 whitespace-pre-line">{selectedJob.description}</p>
            <div className="space-y-2">
              <div className="text-xs font-semibold uppercase text-slate-500">Required Skills</div>
              <div className="flex flex-wrap gap-1.5">
                {selectedJob.required_skills.map((s) => (
                  <Badge key={s} className="bg-slate-100 text-slate-800 border-slate-200">
                    {s}
                  </Badge>
                ))}
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <a
                href={selectedJob.application_url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                Open Application Link
              </a>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
