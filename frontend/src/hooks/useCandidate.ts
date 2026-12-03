"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Candidate } from "@/types";

const STORAGE_KEY = "careerpilot_candidate_id";

export function useCandidate() {
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCandidate = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const savedId =
        typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
      if (savedId) {
        try {
          const found = await api.getCandidate(savedId);
          setCandidate(found);
          setLoading(false);
          return found;
        } catch {
          // fall through to list/create
        }
      }

      const existing = await api.listCandidates();
      if (existing.length > 0) {
        const first = existing[0];
        if (typeof window !== "undefined") {
          window.localStorage.setItem(STORAGE_KEY, first.id);
        }
        setCandidate(first);
        setLoading(false);
        return first;
      }

      const created = await api.createCandidate({
        full_name: "New Candidate",
      });
      if (typeof window !== "undefined") {
        window.localStorage.setItem(STORAGE_KEY, created.id);
      }
      setCandidate(created);
      setLoading(false);
      return created;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load candidate profile");
      setLoading(false);
      return null;
    }
  }, []);

  useEffect(() => {
    void loadCandidate();
  }, [loadCandidate]);

  return {
    candidate,
    setCandidate,
    loading,
    error,
    refreshCandidate: loadCandidate,
  };
}
