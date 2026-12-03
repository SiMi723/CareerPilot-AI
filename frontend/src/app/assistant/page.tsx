"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bookmark,
  BookmarkCheck,
  Bot,
  Brain,
  ExternalLink,
  Loader2,
  Plus,
  Send,
  User,
  Wrench,
} from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { useCandidate } from "@/hooks/useCandidate";
import { api } from "@/lib/api";
import { formatScoreColor } from "@/lib/utils";
import type {
  AgentJobRecommendationItem,
  Conversation,
  ConversationMessage,
} from "@/types";

const SUGGESTED_QUESTIONS = [
  "Find jobs matching my resume.",
  "I am looking for AI engineering internships involving Python, LLMs and RAG. I prefer Bangalore or remote opportunities.",
  "Which jobs match my technical skills?",
  "What skills am I missing for these jobs?",
  "Find remote Python opportunities.",
];

export default function AssistantPage() {
  const { candidate, refreshCandidate } = useCandidate();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [savedIds, setSavedIds] = useState<Set<string>>(new Set());
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!candidate) return;
    api
      .listConversations(candidate.id)
      .then((list) => {
        setConversations(list);
        if (list.length > 0 && !activeConvId) {
          setActiveConvId(list[0].id);
          setMessages(list[0].messages || []);
        }
      })
      .catch(() => {});

    api
      .listSavedJobs(candidate.id)
      .then((saved) => setSavedIds(new Set(saved.map((s) => s.job_id))))
      .catch(() => {});
  }, [candidate, activeConvId]);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    if (typeof el.scrollTo === "function") {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    } else {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages, sending]);

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
  };

  const selectConversation = (conv: Conversation) => {
    setActiveConvId(conv.id);
    setMessages(conv.messages || []);
  };

  const handleSend = async (promptText?: string) => {
    const text = (promptText ?? input).trim();
    if (!text || !candidate || sending) return;

    setErrorMsg(null);
    if (!promptText) setInput("");

    const optimisticUser: ConversationMessage = {
      id: `temp-${Date.now()}`,
      conversation_id: activeConvId || "new",
      role: "user",
      content: text,
      intent: null,
      tool_calls: [],
      recommendations: [],
      follow_up_suggestion: null,
      fallback_used: false,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setSending(true);

    try {
      const res = await api.agentChat({
        candidate_id: candidate.id,
        conversation_id: activeConvId,
        message: text,
      });

      setActiveConvId(res.conversation_id);
      const assistantMsg: ConversationMessage = {
        id: `assistant-${Date.now()}`,
        conversation_id: res.conversation_id,
        role: "assistant",
        content: res.agent_message,
        intent: res.intent,
        tool_calls: res.tool_executions,
        recommendations: res.recommended_jobs,
        follow_up_suggestion: res.follow_up_suggestion,
        fallback_used: res.fallback_used,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMsg]);

      // Refresh candidate memory & conversation threads
      void refreshCandidate();
      api.listConversations(candidate.id).then(setConversations).catch(() => {});
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Agent request failed");
    } finally {
      setSending(false);
    }
  };

  const handleSaveRec = async (item: AgentJobRecommendationItem) => {
    if (!candidate) return;
    try {
      await api.saveJob({
        candidate_id: candidate.id,
        job_id: item.job_id,
        match_score: item.match_score,
      });
      setSavedIds((prev) => new Set([...prev, item.job_id]));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save job");
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
      {/* Left Sidebar: Threads & Active Memory */}
      <div className="space-y-4 lg:col-span-1">
        <Card className="p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Conversations</h2>
            <button
              type="button"
              onClick={startNewChat}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-indigo-700"
            >
              <Plus className="h-3.5 w-3.5" />
              New
            </button>
          </div>

          <div className="space-y-1 max-h-60 overflow-y-auto">
            {conversations.length === 0 ? (
              <p className="text-xs text-slate-500">No saved conversations yet.</p>
            ) : (
              conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => selectConversation(conv)}
                  className={`w-full text-left rounded-lg px-2.5 py-2 text-xs truncate transition-colors ${
                    conv.id === activeConvId
                      ? "bg-indigo-50 text-indigo-800 font-medium"
                      : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  {conv.title}
                </button>
              ))
            )}
          </div>
        </Card>

        <Card className="p-4 space-y-3">
          <div className="flex items-center gap-2">
            <Brain className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-semibold text-slate-900">Persistent Memory</h2>
          </div>
          <p className="text-xs text-slate-500">
            Loaded from PostgreSQL before every turn and updated when you state preferences.
          </p>
          <div className="space-y-2 text-xs text-slate-700">
            <div>
              <span className="font-medium text-slate-900">Work Mode:</span>{" "}
              {candidate?.preferences?.work_mode_preference || "Any"}
            </div>
            <div>
              <span className="font-medium text-slate-900">Locations:</span>{" "}
              {candidate?.preferences?.preferred_locations?.join(", ") || "None set"}
            </div>
            <div>
              <span className="font-medium text-slate-900">Employment:</span>{" "}
              {candidate?.preferences?.employment_types?.join(", ") || "Any"}
            </div>
            <div>
              <span className="font-medium text-slate-900">Interests:</span>{" "}
              {candidate?.preferences?.career_interests?.join(", ") || "None set"}
            </div>
          </div>
        </Card>
      </div>

      {/* Main Chat Panel */}
      <Card className="lg:col-span-3 flex flex-col h-[78vh]">
        <div className="border-b border-slate-100 px-5 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-bold text-slate-900">AI Career Assistant</h1>
            <p className="text-xs text-slate-500">
              Tool-calling career agent grounded in your profile, persistent preferences, and job database.
            </p>
          </div>
          <Badge className="bg-indigo-50 text-indigo-700 border-indigo-200">
            7 Backend Tools Enabled
          </Badge>
        </div>

        {/* Messages */}
        <div ref={scrollRef} className="flex-1 overflow-y-auto p-5 space-y-5">
          {messages.length === 0 && (
            <div className="space-y-4 py-6">
              <div className="text-center space-y-1">
                <Bot className="h-10 w-10 text-indigo-600 mx-auto" />
                <h2 className="text-base font-semibold text-slate-900">
                  How can I help your career search today?
                </h2>
                <p className="text-xs text-slate-500 max-w-md mx-auto">
                  Tell me your career goals or try one of the prompts below. I remember preferences
                  across sessions in PostgreSQL.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2 pt-2">
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => void handleSend(q)}
                    className="rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 text-left"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              {msg.role !== "user" && (
                <div className="h-8 w-8 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center shrink-0">
                  <Bot className="h-4 w-4" />
                </div>
              )}

              <div
                className={`max-w-3xl space-y-3 ${
                  msg.role === "user"
                    ? "rounded-2xl bg-indigo-600 text-white px-4 py-3 text-sm"
                    : "flex-1 space-y-3"
                }`}
              >
                {msg.role === "user" ? (
                  <p>{msg.content}</p>
                ) : (
                  <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3 shadow-sm">
                    {msg.fallback_used && (
                      <div className="flex items-center gap-1.5 rounded-md bg-amber-50 border border-amber-200 px-2.5 py-1 text-xs text-amber-800">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                        <span>
                          Deterministic Tool-Calling Fallback Active (Gemini API key not configured)
                        </span>
                      </div>
                    )}

                    {msg.tool_calls && msg.tool_calls.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {msg.tool_calls.map((tc, idx) => (
                          <Badge
                            key={`${tc.tool_name}-${idx}`}
                            className="bg-slate-100 text-slate-700 border-slate-200 gap-1"
                          >
                            <Wrench className="h-3 w-3 text-indigo-600" />
                            {tc.tool_name}: {tc.summary}
                          </Badge>
                        ))}
                      </div>
                    )}

                    <p className="text-sm text-slate-800 whitespace-pre-line leading-relaxed">
                      {msg.content}
                    </p>

                    {msg.recommendations && msg.recommendations.length > 0 && (
                      <div className="space-y-2.5 pt-2">
                        {msg.recommendations.map((rec) => {
                          const isSaved = savedIds.has(rec.job_id);
                          return (
                            <div
                              key={rec.job_id}
                              className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-2"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <div className="flex items-center gap-2">
                                    <span className="font-semibold text-sm text-slate-900">
                                      {rec.title}
                                    </span>
                                    {rec.is_demo && (
                                      <Badge className="bg-white text-slate-500 border-slate-200">
                                        DEMO
                                      </Badge>
                                    )}
                                  </div>
                                  <div className="text-xs text-slate-600">
                                    {rec.company} • {rec.location} ({rec.work_mode}, {rec.employment_type})
                                  </div>
                                </div>
                                <span
                                  className={`rounded-lg border px-2 py-1 text-xs font-bold ${formatScoreColor(
                                    rec.match_score
                                  )}`}
                                >
                                  {Math.round(rec.match_score)}/100
                                </span>
                              </div>

                              <p className="text-xs text-slate-700">{rec.reason}</p>
                              <p className="text-xs text-slate-500">{rec.gap_summary}</p>

                              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                                <div className="flex flex-wrap gap-1">
                                  {rec.matching_skills.slice(0, 5).map((s) => (
                                    <span
                                      key={s}
                                      className="rounded bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 text-[11px] text-emerald-700"
                                    >
                                      {s}
                                    </span>
                                  ))}
                                </div>
                                <div className="flex items-center gap-2">
                                  <button
                                    type="button"
                                    disabled={isSaved}
                                    onClick={() => void handleSaveRec(rec)}
                                    className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                                  >
                                    {isSaved ? (
                                      <>
                                        <BookmarkCheck className="h-3.5 w-3.5 text-emerald-600" />
                                        Saved
                                      </>
                                    ) : (
                                      <>
                                        <Bookmark className="h-3.5 w-3.5" />
                                        Save
                                      </>
                                    )}
                                  </button>
                                  <a
                                    href={rec.application_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex items-center gap-1 rounded bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-indigo-700"
                                  >
                                    Apply
                                    <ExternalLink className="h-3 w-3" />
                                  </a>
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {msg.follow_up_suggestion && (
                      <p className="text-xs text-indigo-700 bg-indigo-50/70 rounded-lg px-3 py-2">
                        Next step: {msg.follow_up_suggestion}
                      </p>
                    )}
                  </div>
                )}
              </div>

              {msg.role === "user" && (
                <div className="h-8 w-8 rounded-full bg-slate-200 text-slate-700 flex items-center justify-center shrink-0">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              <span>Agent is executing backend tools and ranking matches...</span>
            </div>
          )}
        </div>

        {errorMsg && (
          <div className="mx-5 mb-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {errorMsg}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void handleSend();
          }}
          className="border-t border-slate-100 p-4 flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about matching jobs, update your preferences, or analyze missing skills..."
            className="flex-1 rounded-lg border border-slate-200 px-4 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </form>
      </Card>
    </div>
  );
}
