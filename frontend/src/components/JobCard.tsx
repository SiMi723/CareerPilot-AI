"use client";

import React from "react";
import {
  Bookmark,
  BookmarkCheck,
  Building2,
  ExternalLink,
  Eye,
  MapPin,
  Sparkles,
} from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { formatScoreColor } from "@/lib/utils";
import type { Job } from "@/types";

interface JobCardProps {
  job: Job;
  matchScore?: number;
  matchingSkills?: string[];
  missingSkills?: string[];
  whySuitable?: string;
  potentialGaps?: string;
  isSaved?: boolean;
  onSave?: (job: Job, matchScore?: number) => void;
  onViewDetails?: (job: Job) => void;
}

export function JobCard({
  job,
  matchScore,
  matchingSkills = [],
  missingSkills = [],
  whySuitable,
  potentialGaps,
  isSaved = false,
  onSave,
  onViewDetails,
}: JobCardProps) {
  return (
    <Card className="p-5 flex flex-col justify-between gap-4 hover:border-indigo-200 transition-colors">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-semibold text-slate-900">{job.title}</h3>
              {job.is_demo && (
                <Badge className="bg-slate-100 text-slate-600 border-slate-200">
                  DEMO
                </Badge>
              )}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-600">
              <span className="inline-flex items-center gap-1">
                <Building2 className="h-3.5 w-3.5 text-slate-400" />
                {job.company}
              </span>
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-slate-400" />
                {job.location}
              </span>
            </div>
          </div>

          {typeof matchScore === "number" && (
            <div
              className={`shrink-0 rounded-xl border px-3 py-1.5 text-center ${formatScoreColor(
                matchScore
              )}`}
              title="Heuristic relevance score (0-100), not a hiring probability"
            >
              <div className="text-lg font-bold leading-none">{Math.round(matchScore)}</div>
              <div className="text-[10px] font-medium uppercase tracking-wide mt-0.5">
                Match
              </div>
            </div>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5">
          <Badge className="bg-indigo-50 text-indigo-700 border-indigo-200 capitalize">
            {job.work_mode}
          </Badge>
          <Badge className="bg-slate-50 text-slate-700 border-slate-200 capitalize">
            {job.employment_type}
          </Badge>
          <Badge className="bg-slate-50 text-slate-700 border-slate-200">
            {job.category}
          </Badge>
          {job.salary_text && (
            <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200">
              {job.salary_text}
            </Badge>
          )}
        </div>

        {whySuitable && (
          <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700 space-y-1 border border-slate-100">
            <p className="flex items-start gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-indigo-600 shrink-0 mt-0.5" />
              <span>{whySuitable}</span>
            </p>
            {potentialGaps && (
              <p className="text-slate-500 pl-5">
                <span className="font-medium text-slate-600">Gaps:</span> {potentialGaps}
              </p>
            )}
          </div>
        )}

        <div className="space-y-1.5">
          <div className="flex flex-wrap gap-1.5">
            {(matchingSkills.length > 0 ? matchingSkills : job.required_skills)
              .slice(0, 6)
              .map((skill) => (
                <span
                  key={skill}
                  className={
                    matchingSkills.includes(skill)
                      ? "rounded-md bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-xs font-medium text-emerald-700"
                      : "rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700"
                  }
                >
                  {skill}
                </span>
              ))}
            {missingSkills.slice(0, 3).map((skill) => (
              <span
                key={`miss-${skill}`}
                className="rounded-md bg-amber-50 border border-amber-200 px-2 py-0.5 text-xs text-amber-800"
                title="Missing required skill"
              >
                + {skill}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100">
        <div className="flex items-center gap-2">
          {onSave && (
            <button
              type="button"
              onClick={() => onSave(job, matchScore)}
              disabled={isSaved}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              {isSaved ? (
                <>
                  <BookmarkCheck className="h-3.5 w-3.5 text-emerald-600" />
                  Saved
                </>
              ) : (
                <>
                  <Bookmark className="h-3.5 w-3.5" />
                  Save Job
                </>
              )}
            </button>
          )}
          {onViewDetails && (
            <button
              type="button"
              onClick={() => onViewDetails(job)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Eye className="h-3.5 w-3.5" />
              View Details
            </button>
          )}
        </div>

        <a
          href={job.application_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
        >
          Apply
          <ExternalLink className="h-3 w-3" />
        </a>
      </div>
    </Card>
  );
}
