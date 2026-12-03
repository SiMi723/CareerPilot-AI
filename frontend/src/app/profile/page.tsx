"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Loader2, Save, Trash2, Upload } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { useCandidate } from "@/hooks/useCandidate";
import { api } from "@/lib/api";
import type { ResumeParseResponse } from "@/types";

function parseCommaList(raw: string): string[] {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default function ProfilePage() {
  const { candidate, setCandidate, loading } = useCandidate();

  // Profile form state
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [university, setUniversity] = useState("");
  const [graduationYear, setGraduationYear] = useState("");
  const [yearsExp, setYearsExp] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("intern");
  const [summary, setSummary] = useState("");
  const [technicalSkills, setTechnicalSkills] = useState("");
  const [programmingLangs, setProgrammingLangs] = useState("");
  const [frameworks, setFrameworks] = useState("");
  const [targetRoles, setTargetRoles] = useState("");
  const [domains, setDomains] = useState("");
  const [projectsText, setProjectsText] = useState("");
  const [experienceText, setExperienceText] = useState("");

  // Preferences form state
  const [prefLocations, setPrefLocations] = useState("");
  const [workMode, setWorkMode] = useState<"remote" | "hybrid" | "on-site" | "any">("any");
  const [empTypes, setEmpTypes] = useState("");
  const [prefIndustries, setPrefIndustries] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [excludedCats, setExcludedCats] = useState("");
  const [careerInterests, setCareerInterests] = useState("");

  // Upload & Save state
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [parseResult, setParseResult] = useState<ResumeParseResponse | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!candidate) return;
    setFullName(candidate.full_name || "");
    setEmail(candidate.email || "");
    const p = candidate.profile;
    if (p) {
      setUniversity(p.university || "");
      setGraduationYear(p.graduation_year ? String(p.graduation_year) : "");
      setYearsExp(p.years_of_experience !== null ? String(p.years_of_experience) : "");
      setExperienceLevel(p.experience_level || "entry");
      setSummary(p.summary || "");
      setTechnicalSkills((p.technical_skills || []).join(", "));
      setProgrammingLangs((p.programming_languages || []).join(", "));
      setFrameworks((p.frameworks_technologies || []).join(", "));
      setTargetRoles((p.target_roles || []).join(", "));
      setDomains((p.domains_of_interest || []).join(", "));
      setProjectsText(
        (p.projects || []).map((pr) => pr.name).filter(Boolean).join("\n")
      );
      const combinedExp = [
        ...(p.work_experience || []),
        ...(p.internship_experience || []),
        ...(p.research_experience || []),
      ];
      setExperienceText(
        combinedExp
          .map((e) => [e.title, e.organization, e.duration].filter(Boolean).join(" — "))
          .join("\n")
      );
    }

    const prefs = candidate.preferences;
    if (prefs) {
      setPrefLocations((prefs.preferred_locations || []).join(", "));
      setWorkMode(prefs.work_mode_preference || "any");
      setEmpTypes((prefs.employment_types || []).join(", "));
      setPrefIndustries((prefs.preferred_industries || []).join(", "));
      setMinSalary(prefs.min_salary ? String(prefs.min_salary) : "");
      setExcludedCats((prefs.excluded_categories || []).join(", "));
      setCareerInterests((prefs.career_interests || []).join(", "));
    }
  }, [candidate]);

  const handleResumeUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !candidate) return;
    setUploading(true);
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const res = await api.uploadResume(candidate.id, file);
      setParseResult(res);
      const ext = res.extracted_profile;
      if (ext.full_name) setFullName(ext.full_name);
      if (ext.email) setEmail(ext.email);
      if (ext.university) setUniversity(ext.university);
      if (ext.graduation_year) setGraduationYear(String(ext.graduation_year));
      if (ext.years_of_experience !== null) setYearsExp(String(ext.years_of_experience));
      if (ext.summary) setSummary(ext.summary);
      if (ext.technical_skills.length) setTechnicalSkills(ext.technical_skills.join(", "));
      if (ext.programming_languages.length) setProgrammingLangs(ext.programming_languages.join(", "));
      if (ext.frameworks_technologies.length) setFrameworks(ext.frameworks_technologies.join(", "));
      if (ext.target_roles.length) setTargetRoles(ext.target_roles.join(", "));
      if (ext.domains_of_interest.length) setDomains(ext.domains_of_interest.join(", "));
      if (ext.projects.length) {
        setProjectsText(ext.projects.map((p) => p.name).join("\n"));
      }
      const allExp = [
        ...ext.work_experience,
        ...ext.internship_experience,
        ...ext.research_experience,
      ];
      if (allExp.length) {
        setExperienceText(
          allExp.map((item) => [item.title, item.organization].filter(Boolean).join(" — ")).join("\n")
        );
      }
      setStatusMessage(
        `Extracted profile from ${res.filename} (${res.extraction_method}). Review and click Save Profile & Preferences to persist.`
      );
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to parse resume");
    } finally {
      setUploading(false);
    }
  };

  const handleSaveAll = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!candidate) return;
    setSaving(true);
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const projects = projectsText
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean)
        .map((name) => ({ name, technologies: [] }));

      const workExperience = experienceText
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean)
        .map((title) => ({ title, skills: [] }));

      await api.updateCandidateProfile(candidate.id, {
        full_name: fullName || null,
        email: email || null,
        university: university || null,
        graduation_year: graduationYear ? Number(graduationYear) : null,
        years_of_experience: yearsExp ? Number(yearsExp) : null,
        experience_level: experienceLevel || null,
        summary: summary || null,
        technical_skills: parseCommaList(technicalSkills),
        programming_languages: parseCommaList(programmingLangs),
        frameworks_technologies: parseCommaList(frameworks),
        target_roles: parseCommaList(targetRoles),
        domains_of_interest: parseCommaList(domains),
        projects,
        work_experience: workExperience,
        resume_source_filename: parseResult?.filename || candidate.profile?.resume_source_filename,
        confirm_profile: true,
      });

      await api.updatePreferences(candidate.id, {
        target_roles: parseCommaList(targetRoles),
        preferred_locations: parseCommaList(prefLocations),
        work_mode_preference: workMode,
        employment_types: parseCommaList(empTypes),
        preferred_industries: parseCommaList(prefIndustries),
        min_salary: minSalary ? Number(minSalary) : null,
        excluded_categories: parseCommaList(excludedCats),
        career_interests: parseCommaList(careerInterests),
      });

      const refreshed = await api.getCandidate(candidate.id);
      setCandidate(refreshed);
      setStatusMessage("Profile and persistent preferences saved to PostgreSQL.");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to save changes");
    } finally {
      setSaving(false);
    }
  };

  const handleClearPreferences = async () => {
    if (!candidate) return;
    try {
      await api.clearPreferences(candidate.id);
      const refreshed = await api.getCandidate(candidate.id);
      setCandidate(refreshed);
      setStatusMessage("Preferences cleared from persistent memory.");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to clear preferences");
    }
  };

  if (loading) {
    return <Card className="p-8 text-sm text-slate-600">Loading candidate profile...</Card>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Resume & Candidate Profile</h1>
        <p className="text-sm text-slate-600">
          Upload a PDF or DOCX resume to extract structured skills and experience. Raw resume files
          are processed in memory and never exposed publicly.
        </p>
      </div>

      {/* Resume Upload Card */}
      <Card className="p-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-slate-900">Upload Resume (PDF or DOCX)</h2>
            <p className="text-xs text-slate-500">
              Maximum file size: 5 MB. Review extracted fields below before saving.
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700">
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Parsing Resume...
              </>
            ) : (
              <>
                <Upload className="h-4 w-4" />
                Choose Resume File
              </>
            )}
            <input
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              onChange={handleResumeUpload}
              disabled={uploading}
              className="hidden"
            />
          </label>
        </div>

        {parseResult && (
          <div className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50/70 p-3 text-xs text-indigo-900 flex flex-wrap items-center justify-between gap-2">
            <span>
              Parsed <strong>{parseResult.filename}</strong> ({parseResult.extracted_text_length}{" "}
              chars) using <strong>{parseResult.extraction_method}</strong>.
            </span>
            {parseResult.fallback_used && (
              <Badge className="bg-amber-50 text-amber-800 border-amber-200">
                Deterministic Fallback Parser
              </Badge>
            )}
          </div>
        )}
      </Card>

      {statusMessage && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}
      {errorMessage && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {errorMessage}
        </div>
      )}

      <form onSubmit={handleSaveAll} className="space-y-6">
        {/* Core Candidate Info */}
        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Candidate Information & Skills</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                College / University
              </label>
              <input
                type="text"
                value={university}
                onChange={(e) => setUniversity(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Graduation Year
              </label>
              <input
                type="number"
                value={graduationYear}
                onChange={(e) => setGraduationYear(e.target.value)}
                placeholder="2026"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Years of Experience
              </label>
              <input
                type="number"
                step="0.5"
                value={yearsExp}
                onChange={(e) => setYearsExp(e.target.value)}
                placeholder="0.5"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Experience Level
              </label>
              <select
                value={experienceLevel}
                onChange={(e) => setExperienceLevel(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                <option value="student">Student</option>
                <option value="intern">Intern</option>
                <option value="entry">Entry Level / Fresh Grad</option>
                <option value="junior">Junior (1-2 yrs)</option>
                <option value="mid">Mid Level</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Profile Summary</label>
            <textarea
              rows={2}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Technical Skills (comma-separated)
              </label>
              <input
                type="text"
                value={technicalSkills}
                onChange={(e) => setTechnicalSkills(e.target.value)}
                placeholder="Python, LLM, RAG, PostgreSQL, Docker"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Programming Languages (comma-separated)
              </label>
              <input
                type="text"
                value={programmingLangs}
                onChange={(e) => setProgrammingLangs(e.target.value)}
                placeholder="Python, TypeScript, SQL"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Frameworks & Technologies (comma-separated)
              </label>
              <input
                type="text"
                value={frameworks}
                onChange={(e) => setFrameworks(e.target.value)}
                placeholder="FastAPI, Next.js, PyTorch, pgvector"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Domains of Interest (comma-separated)
              </label>
              <input
                type="text"
                value={domains}
                onChange={(e) => setDomains(e.target.value)}
                placeholder="AI Engineering, NLP, Backend Development"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Projects (one per line)
              </label>
              <textarea
                rows={3}
                value={projectsText}
                onChange={(e) => setProjectsText(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Work / Internship / Research Experience (one per line)
              </label>
              <textarea
                rows={3}
                value={experienceText}
                onChange={(e) => setExperienceText(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
          </div>
        </Card>

        {/* Persistent Career Preferences */}
        <Card className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Career Preferences (Persistent Agent Memory)
              </h2>
              <p className="text-xs text-slate-500">
                Saved in PostgreSQL and automatically loaded by the AI agent across conversations.
              </p>
            </div>
            <button
              type="button"
              onClick={handleClearPreferences}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear Preferences
            </button>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Target Job Roles (comma-separated)
              </label>
              <input
                type="text"
                value={targetRoles}
                onChange={(e) => setTargetRoles(e.target.value)}
                placeholder="AI Engineer, Backend Engineer"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Preferred Locations (comma-separated)
              </label>
              <input
                type="text"
                value={prefLocations}
                onChange={(e) => setPrefLocations(e.target.value)}
                placeholder="Bangalore, Remote"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Work Mode Preference
              </label>
              <select
                value={workMode}
                onChange={(e) =>
                  setWorkMode(e.target.value as "remote" | "hybrid" | "on-site" | "any")
                }
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                <option value="any">Any</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="on-site">On-site</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Employment Types (comma-separated)
              </label>
              <input
                type="text"
                value={empTypes}
                onChange={(e) => setEmpTypes(e.target.value)}
                placeholder="internship, full-time"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Preferred Industries
              </label>
              <input
                type="text"
                value={prefIndustries}
                onChange={(e) => setPrefIndustries(e.target.value)}
                placeholder="AI / ML, Developer Tools"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Minimum Salary (optional)
              </label>
              <input
                type="number"
                value={minSalary}
                onChange={(e) => setMinSalary(e.target.value)}
                placeholder="80000"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Excluded Job Categories
              </label>
              <input
                type="text"
                value={excludedCats}
                onChange={(e) => setExcludedCats(e.target.value)}
                placeholder="e.g. Sales"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Career Interests (comma-separated)
              </label>
              <input
                type="text"
                value={careerInterests}
                onChange={(e) => setCareerInterests(e.target.value)}
                placeholder="LLMs, RAG, Semantic Search"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
          </div>
        </Card>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save Profile & Preferences
          </button>
        </div>
      </form>
    </div>
  );
}
