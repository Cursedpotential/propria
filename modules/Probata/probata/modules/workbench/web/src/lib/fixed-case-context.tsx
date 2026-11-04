// Byline: Codex · GPT-5 · 2026-09-12 (URL-hydrated, single canonical case shell context)
// Byline: Claude Code · Opus 5.5 · 2026-10-31 (Dev removed: no mode, no URL parsing, nothing that can black the app out)
"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";

import { ApiError, getMatter, listMatters } from "@/lib/api-client";
import type { CourtCase, MatterDetail } from "@/lib/shared/types";

type FixedCaseContextValue = {
  matter: MatterDetail | null;
  primaryCourtCase: CourtCase | null;
  loading: boolean;
  error: string | null;
};

const FixedCaseContext = createContext<FixedCaseContextValue | null>(null);

function errorText(error: unknown) {
  return error instanceof ApiError
    ? error.message
    : error instanceof Error
      ? error.message
      : "The fixed case could not be loaded";
}

/** Select only the engine-admitted court; a primary flag does not grant scope.
 * Input: admitted matter detail. Output: matching court or null. Effects: none.
 * Use for the case shell, never discover scope from primary/sole court heuristics.
 */
export function selectAdmittedCourtCase(matter: MatterDetail | null): CourtCase | null {
  return matter?.court_cases.find((courtCase) => courtCase.id === matter.admitted_court_case_id) ?? null;
}

/** Load the one configured case once and share it; a load failure is kept as text for the screen, never thrown. */
export function FixedCaseProvider({ children }: { children: React.ReactNode }) {
  const [matter, setMatter] = useState<MatterDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    listMatters(50, 0)
      .then((response) => {
        if (response.total === 0) {
          throw new Error(
            "The Platform has no case. Restore the single canonical case before intake continues.",
          );
        }
        if (response.total !== 1 || response.data.length !== 1) {
          throw new Error(
            `The Platform returned ${response.total} Matters. This is split or duplicated case data, not a choice for the operator.`,
          );
        }
        return getMatter(response.data[0].id);
      })
      .then((fixedMatter) => {
        if (!cancelled) {
          setMatter(fixedMatter);
          setError(null);
        }
      })
      .catch((requestError) => {
        if (!cancelled) setError(errorText(requestError));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const value = useMemo<FixedCaseContextValue>(
    () => ({ matter, primaryCourtCase: selectAdmittedCourtCase(matter), loading, error }),
    [matter, loading, error],
  );

  return <FixedCaseContext.Provider value={value}>{children}</FixedCaseContext.Provider>;
}

/** Read the shared fixed-case state; throws only when used outside FixedCaseProvider (a coding error). */
export function useFixedCase() {
  const context = useContext(FixedCaseContext);
  if (!context) throw new Error("useFixedCase must be used within FixedCaseProvider");
  return context;
}
