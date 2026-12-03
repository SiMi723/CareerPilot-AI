"use client";

import React, { useEffect, useState } from "react";
import { Activity, BarChart3, Loader2, Play, ShieldCheck } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge, Card } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import type { EvaluationReport, HealthStatus } from "@/types";

export default function EvaluationPage() {
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getEvaluationMetrics(), api.getHealth()])
      .then(([evalRes, healthRes]) => {
        setReport(evalRes);
        setHealth(healthRes);
      })
      .catch((err) => setErrorMsg(err instanceof Error ? err.message : "Failed to load evaluation data"))
      .finally(() => setLoading(false));
  }, []);

  const handleRunEval = async () => {
    setRunning(true);
    setErrorMsg(null);
    try {
      const fresh = await api.runEvaluation();
      setReport(fresh);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Evaluation execution failed");
    } finally {
      setRunning(false);
    }
  };

  const chartData = report
    ? [
        {
          metric: "P@5",
          ...Object.fromEntries(report.retrieval_comparison.map((m) => [m.method, m.precision_at_5])),
        },
        {
          metric: "P@10",
          ...Object.fromEntries(report.retrieval_comparison.map((m) => [m.method, m.precision_at_10])),
        },
        {
          metric: "R@5",
          ...Object.fromEntries(report.retrieval_comparison.map((m) => [m.method, m.recall_at_5])),
        },
        {
          metric: "R@10",
          ...Object.fromEntries(report.retrieval_comparison.map((m) => [m.method, m.recall_at_10])),
        },
        {
          metric: "NDCG@5",
          ...Object.fromEntries(report.retrieval_comparison.map((m) => [m.method, m.ndcg_at_5])),
        },
        {
          metric: "NDCG@10",
          ...Object.fromEntries(report.retrieval_comparison.map((m) => [m.method, m.ndcg_at_10])),
        },
        {
          metric: "MRR",
          ...Object.fromEntries(report.retrieval_comparison.map((m) => [m.method, m.mrr])),
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-slate-900">Evaluation & System Insights</h1>
            <Badge className="bg-amber-50 text-amber-800 border-amber-200">
              Benchmark & Demo Dataset
            </Badge>
          </div>
          <p className="text-sm text-slate-600">
            Measured offline IR benchmarks comparing keyword, semantic (pgvector), and hybrid (RRF)
            retrieval plus deterministic explanation grounding checks.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleRunEval()}
          disabled={running}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          Run Evaluation Suite
        </button>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {errorMsg}
        </div>
      )}

      {/* System Health & Ranking Weights */}
      {health && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Card className="p-4 space-y-1">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500">
              <Activity className="h-4 w-4 text-emerald-600" />
              API & Database Health
            </div>
            <div className="text-base font-bold text-slate-900 capitalize">{health.status}</div>
            <p className="text-xs text-slate-500">
              DB: {health.database.detail} • Jobs: {health.inventory.jobs} • Vectors:{" "}
              {health.inventory.job_embeddings}
            </p>
          </Card>

          <Card className="p-4 space-y-1">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500">
              <BarChart3 className="h-4 w-4 text-indigo-600" />
              Embedding & LLM Runtime
            </div>
            <div className="text-sm font-semibold text-slate-900 truncate">
              {health.embeddings.model} ({health.embeddings.dimension}d)
            </div>
            <p className="text-xs text-slate-500">
              LLM: {health.llm.model} ({health.llm.mode})
            </p>
          </Card>

          <Card className="p-4 space-y-1">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500">
              <ShieldCheck className="h-4 w-4 text-indigo-600" />
              Configurable Ranking Formula
            </div>
            <div className="text-xs text-slate-700 pt-1">
              Semantic {Math.round((health.ranking_weights.semantic || 0) * 100)}% • Skill{" "}
              {Math.round((health.ranking_weights.skill || 0) * 100)}% • Keyword{" "}
              {Math.round((health.ranking_weights.keyword || 0) * 100)}% • Prefs{" "}
              {Math.round((health.ranking_weights.preference || 0) * 100)}%
            </div>
          </Card>
        </div>
      )}

      {loading || !report ? (
        <Card className="p-8 text-sm text-slate-500">Running / loading evaluation metrics...</Card>
      ) : (
        <>
          {/* Retrieval Metrics Chart */}
          <Card className="p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Retrieval Method Comparison ({report.dataset_size_queries} Queries,{" "}
                  {report.dataset_size_jobs} Demo Jobs)
                </h2>
                <p className="text-xs text-slate-500">
                  Embedding model: {report.embedding_model}
                </p>
              </div>
            </div>

            <div className="h-80 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="metric" fontSize={12} />
                  <YAxis domain={[0, 1]} fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="keyword" name="Keyword (FTS)" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="semantic" name="Semantic (pgvector)" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="hybrid" name="Hybrid (RRF)" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          {/* Metrics Table + Explanation Evaluation */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <Card className="p-5 lg:col-span-2 overflow-x-auto">
              <h2 className="text-base font-semibold text-slate-900 mb-3">
                Aggregate Retrieval Metrics
              </h2>
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3">Method</th>
                    <th className="py-2 px-2">P@5</th>
                    <th className="py-2 px-2">P@10</th>
                    <th className="py-2 px-2">R@5</th>
                    <th className="py-2 px-2">R@10</th>
                    <th className="py-2 px-2">NDCG@5</th>
                    <th className="py-2 px-2">NDCG@10</th>
                    <th className="py-2 pl-2">MRR</th>
                  </tr>
                </thead>
                <tbody>
                  {report.retrieval_comparison.map((row) => (
                    <tr key={row.method} className="border-b border-slate-100">
                      <td className="py-2.5 pr-3 font-semibold capitalize text-slate-900">
                        {row.method}
                      </td>
                      <td className="py-2.5 px-2">{row.precision_at_5.toFixed(4)}</td>
                      <td className="py-2.5 px-2">{row.precision_at_10.toFixed(4)}</td>
                      <td className="py-2.5 px-2">{row.recall_at_5.toFixed(4)}</td>
                      <td className="py-2.5 px-2">{row.recall_at_10.toFixed(4)}</td>
                      <td className="py-2.5 px-2">{row.ndcg_at_5.toFixed(4)}</td>
                      <td className="py-2.5 px-2">{row.ndcg_at_10.toFixed(4)}</td>
                      <td className="py-2.5 pl-2 font-medium text-indigo-700">
                        {row.mrr.toFixed(4)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>

            <Card className="p-5 space-y-3">
              <h2 className="text-base font-semibold text-slate-900">
                Explanation Grounding Checks
              </h2>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-600">Groundedness Rate</span>
                  <span className="font-semibold text-emerald-700">
                    {(report.explanation_evaluation.groundedness_rate * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Correctness Rate</span>
                  <span className="font-semibold text-emerald-700">
                    {(report.explanation_evaluation.correctness_rate * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Completeness Rate</span>
                  <span className="font-semibold text-emerald-700">
                    {(report.explanation_evaluation.completeness_rate * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Unsupported Claim Rate</span>
                  <span className="font-semibold text-slate-900">
                    {(report.explanation_evaluation.unsupported_claim_rate * 100).toFixed(1)}%
                  </span>
                </div>
              </div>
              <p className="text-[11px] text-slate-500 pt-2 border-t border-slate-100">
                {report.notes}
              </p>
            </Card>
          </div>

          {/* Query Results Table */}
          <Card className="p-5 overflow-x-auto">
            <h2 className="text-base font-semibold text-slate-900 mb-3">
              Per-Query Benchmark Breakdown
            </h2>
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">Query</th>
                  <th className="py-2 px-2">Category</th>
                  <th className="py-2 px-2">Relevant</th>
                  <th className="py-2 px-2">Hybrid NDCG@5</th>
                  <th className="py-2 px-2">Semantic NDCG@5</th>
                  <th className="py-2 pl-2">Keyword NDCG@5</th>
                </tr>
              </thead>
              <tbody>
                {report.query_results.map((q) => (
                  <tr key={q.query_key} className="border-b border-slate-100">
                    <td className="py-2.5 pr-3 max-w-md text-slate-800">{q.query_text}</td>
                    <td className="py-2.5 px-2 text-slate-600">{q.category}</td>
                    <td className="py-2.5 px-2">{q.relevant_count}</td>
                    <td className="py-2.5 px-2 font-semibold text-emerald-700">
                      {(q.per_method.hybrid?.ndcg_at_5 ?? 0).toFixed(4)}
                    </td>
                    <td className="py-2.5 px-2 text-indigo-700">
                      {(q.per_method.semantic?.ndcg_at_5 ?? 0).toFixed(4)}
                    </td>
                    <td className="py-2.5 pl-2 text-slate-600">
                      {(q.per_method.keyword?.ndcg_at_5 ?? 0).toFixed(4)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
