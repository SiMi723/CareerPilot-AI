"use client";

import React, { useEffect, useState } from "react";
import { Bookmark, Building2, ExternalLink, MapPin, Trash2 } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { useCandidate } from "@/hooks/useCandidate";
import { api } from "@/lib/api";
import { formatDate, formatScoreColor } from "@/lib/utils";
import type { SavedJob } from "@/types";

export default function SavedJobsPage() {
  const { candidate } = useCandidate();
  const [savedJobs, setSavedJobs] = useState<SavedJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!candidate) return;
    setLoading(true);
    api
      .listSavedJobs(candidate.id)
      .then(setSavedJobs)
      .catch((err) => setErrorMsg(err instanceof Error ? err.message : "Failed to load saved jobs"))
      .finally(() => setLoading(false));
  }, [candidate]);

  const handleRemove = async (savedJobId: string) => {
    try {
      await api.deleteSavedJob(savedJobId);
      setSavedJobs((prev) => prev.filter((item) => item.id !== savedJobId));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not remove saved job");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Saved Jobs</h1>
        <p className="text-sm text-slate-600">
          Your shortlisted job and internship opportunities persisted in PostgreSQL.
        </p>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {errorMsg}
        </div>
      )}

      {loading ? (
        <Card className="p-8 text-sm text-slate-500">Loading saved opportunities...</Card>
      ) : savedJobs.length === 0 ? (
        <Card className="p-10 text-center space-y-2">
          <Bookmark className="h-8 w-8 text-slate-400 mx-auto" />
          <p className="text-sm font-medium text-slate-700">No saved jobs yet</p>
          <p className="text-xs text-slate-500">
            Save opportunities from Job Discovery or the AI Career Assistant to track them here.
          </p>
        </Card>
      ) : (
        <div className="space-y-3">
          {savedJobs.map((entry) => (
            <Card key={entry.id} className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-base font-semibold text-slate-900">{entry.job.title}</h2>
                  {entry.job.is_demo && (
                    <Badge className="bg-slate-100 text-slate-600 border-slate-200">DEMO</Badge>
                  )}
                  {typeof entry.match_score === "number" && (
                    <Badge className={formatScoreColor(entry.match_score)}>
                      Match {Math.round(entry.match_score)}/100
                    </Badge>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <Building2 className="h-3.5 w-3.5 text-slate-400" />
                    {entry.job.company}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5 text-slate-400" />
                    {entry.job.location} ({entry.job.work_mode})
                  </span>
                  <span>Saved on {formatDate(entry.saved_at)}</span>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <a
                  href={entry.job.application_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700"
                >
                  Apply
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
                <button
                  type="button"
                  onClick={() => void handleRemove(entry.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Remove
                </button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
