"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { FileUp, Search, SlidersHorizontal } from "lucide-react";
import { JobCard } from "@/components/JobCard";
import { Badge, Card } from "@/components/ui/primitives";
import { useCandidate } from "@/hooks/useCandidate";
import { api } from "@/lib/api";
import type { Job, JobSearchResultItem } from "@/types";

function JobsDiscoveryContent() {
  const searchParams = useSearchParams();
  const { candidate } = useCandidate();

  const [query, setQuery] = useState(searchParams.get("q") || "Python AI backend engineer");
  const [mode, setMode] = useState<"hybrid" | "semantic" | "keyword">("hybrid");
  const [location, setLocation] = useState("");
  const [workMode, setWorkMode] = useState("any");
  const [employmentType, setEmploymentType] = useState("any");
  const [experienceLevel, setExperienceLevel] = useState("any");
  const [requiredSkills, setRequiredSkills] = useState("");
  const [sortBy, setSortBy] = useState<"relevance" | "semantic">("relevance");
  const [page, setPage] = useState(1);

  const [results, setResults] = useState<JobSearchResultItem[]>([]);
  const [total, setTotal] = useState(0);
  const [savedIds, setSavedIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [importStatus, setImportStatus] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const runSearch = useCallback(
    async (targetPage: number = 1) => {
      setLoading(true);
      setErrorMsg(null);
      try {
        const candSkills = [
          ...(candidate?.profile?.technical_skills || []),
          ...(candidate?.profile?.programming_languages || []),
          ...(candidate?.profile?.frameworks_technologies || []),
        ].join(",");

        const res = await api.searchJobs({
          q: query.trim() || "software engineering",
          mode,
          location: location.trim() || undefined,
          work_mode: workMode,
          employment_type: employmentType,
          experience_level: experienceLevel,
          required_skills: requiredSkills.trim() || undefined,
          candidate_skills: candSkills || undefined,
          page: targetPage,
          page_size: 10,
        });
        let items = [...res.items];
        if (sortBy === "semantic") {
          items.sort((a, b) => b.semantic_score - a.semantic_score);
        }
        setResults(items);
        setTotal(res.total);
        setPage(res.page);
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to search jobs");
      } finally {
        setLoading(false);
      }
    },
    [query, mode, location, workMode, employmentType, experienceLevel, requiredSkills, sortBy, candidate]
  );

  useEffect(() => {
    void runSearch(1);
  }, [runSearch]);

  useEffect(() => {
    if (!candidate) return;
    api
      .listSavedJobs(candidate.id)
      .then((list) => setSavedIds(new Set(list.map((s) => s.job_id))))
      .catch(() => {});
  }, [candidate]);

  const handleSave = async (job: Job, score?: number) => {
    if (!candidate) return;
    try {
      await api.saveJob({
        candidate_id: candidate.id,
        job_id: job.id,
        match_score: score,
      });
      setSavedIds((prev) => new Set([...prev, job.id]));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not save job");
    }
  };

  const handleCsvImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportStatus(null);
    setErrorMsg(null);
    try {
      const res = await api.importJobsCsv(file);
      setImportStatus(
        `Imported ${res.inserted} new, updated ${res.updated}, skipped ${res.skipped_duplicates} duplicates (${res.embeddings_generated} embeddings generated).`
      );
      void runSearch(1);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "CSV import failed");
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / 10));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Job Discovery</h1>
          <p className="text-sm text-slate-600">
            Hybrid retrieval combining pgvector cosine similarity, PostgreSQL full-text search, and
            Reciprocal Rank Fusion.
          </p>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
          <FileUp className="h-4 w-4 text-indigo-600" />
          Import Jobs CSV
          <input type="file" accept=".csv" onChange={handleCsvImport} className="hidden" />
        </label>
      </div>

      {importStatus && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {importStatus}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {errorMsg}
        </div>
      )}

      {/* Search & Filters */}
      <Card className="p-5 space-y-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void runSearch(1);
          }}
          className="flex flex-col md:flex-row gap-3"
        >
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Natural language search (e.g. 'NLP semantic retrieval internship in Python')..."
              className="w-full rounded-lg border border-slate-200 pl-10 pr-4 py-2.5 text-sm"
            />
          </div>
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value as "hybrid" | "semantic" | "keyword")}
            aria-label="Retrieval mode"
            className="rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm"
          >
            <option value="hybrid">Hybrid (RRF)</option>
            <option value="semantic">Semantic (pgvector)</option>
            <option value="keyword">Keyword (FTS)</option>
          </select>
          <button
            type="submit"
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Search
          </button>
        </form>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5 pt-2 border-t border-slate-100">
          <input
            type="text"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="Location (e.g. Bangalore)"
            className="rounded-lg border border-slate-200 px-3 py-2 text-xs"
          />
          <select
            value={workMode}
            onChange={(e) => setWorkMode(e.target.value)}
            aria-label="Work mode filter"
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
          >
            <option value="any">All Work Modes</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="on-site">On-site</option>
          </select>
          <select
            value={employmentType}
            onChange={(e) => setEmploymentType(e.target.value)}
            aria-label="Employment type filter"
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
          >
            <option value="any">All Employment Types</option>
            <option value="internship">Internship</option>
            <option value="full-time">Full-time</option>
            <option value="part-time">Part-time</option>
          </select>
          <select
            value={experienceLevel}
            onChange={(e) => setExperienceLevel(e.target.value)}
            aria-label="Experience level filter"
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
          >
            <option value="any">All Experience Levels</option>
            <option value="intern">Intern</option>
            <option value="entry">Entry Level</option>
            <option value="junior">Junior</option>
          </select>
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-3.5 w-3.5 text-slate-400 shrink-0" />
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "relevance" | "semantic")}
              aria-label="Sort order"
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              <option value="relevance">Sort: Hybrid Score</option>
              <option value="semantic">Sort: Semantic Similarity</option>
            </select>
          </div>
        </div>
        <div>
          <input
            type="text"
            value={requiredSkills}
            onChange={(e) => setRequiredSkills(e.target.value)}
            placeholder="Filter by required skills (comma-separated, e.g. Python, FastAPI)"
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs"
          />
        </div>
      </Card>

      <div className="flex items-center justify-between text-xs text-slate-600">
        <span>
          Showing <strong>{results.length}</strong> of <strong>{total}</strong> matched jobs ({mode}{" "}
          retrieval)
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => void runSearch(page - 1)}
            className="rounded border border-slate-200 bg-white px-2.5 py-1 disabled:opacity-50"
          >
            Previous
          </button>
          <span>
            Page {page} / {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => void runSearch(page + 1)}
            className="rounded border border-slate-200 bg-white px-2.5 py-1 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((n) => (
            <Card key={n} className="h-48 animate-pulse bg-slate-100" />
          ))}
        </div>
      ) : results.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-600">
          No jobs matched your search and filter combination.
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {results.map((item) => (
            <JobCard
              key={item.job.id}
              job={item.job}
              matchScore={Math.round(item.hybrid_score * 100)}
              matchingSkills={item.matched_skills}
              missingSkills={item.missing_skills}
              whySuitable={`Semantic similarity: ${Math.round(
                item.semantic_score * 100
              )}% • Keyword relevance: ${Math.round(
                item.keyword_score * 100
              )}% • Skill overlap: ${Math.round(item.skill_score * 100)}%`}
              isSaved={savedIds.has(item.job.id)}
              onSave={handleSave}
              onViewDetails={setSelectedJob}
            />
          ))}
        </div>
      )}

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
                className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium text-slate-600"
              >
                Close
              </button>
            </div>
            <p className="text-sm text-slate-700 whitespace-pre-line">{selectedJob.description}</p>
            <div className="flex flex-wrap gap-1.5">
              {selectedJob.required_skills.map((s) => (
                <Badge key={s} className="bg-slate-100 text-slate-800 border-slate-200">
                  {s}
                </Badge>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function JobsPage() {
  return (
    <Suspense fallback={<Card className="p-8 text-sm text-slate-600">Loading jobs...</Card>}>
      <JobsDiscoveryContent />
    </Suspense>
  );
}
