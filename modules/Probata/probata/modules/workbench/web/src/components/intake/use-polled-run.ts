import { useEffect, useRef, useState } from "react";
import { useQuery, type QueryKey } from "@tanstack/react-query";
import { pollIntervalMs } from "@/lib/intake-selection";

/** Build a `refetchInterval` function that polls every 1 s for the first 10 s and every 3 s afterwards.
 * Inputs: a key text that restarts the clock when the watched run changes, and a predicate saying the run is still open. Output: the function for TanStack Query.
 * Effects: none itself; polling stops on a closed state or an error (the caller offers Retry), and TanStack pauses it while the tab is hidden.
 */
export function usePollInterval(keyText: string, isOpen: (data: unknown) => boolean) {
  const startedAt = useRef<number | null>(null);
  useEffect(() => {
    startedAt.current = null;
  }, [keyText]);
  return (query: { state: { data: unknown; error: unknown } }): number | false => {
    if (query.state.error || !isOpen(query.state.data)) return false;
    if (startedAt.current === null) startedAt.current = Date.now();
    return pollIntervalMs(Date.now() - startedAt.current);
  };
}

/** Read a workflow-backed resource and keep it fresh until the workflow ends.
 * Inputs: a query key, the read, whether to run, and a predicate saying the run is still open. Output: the TanStack query result.
 * Effects: GETs on the `usePollInterval` schedule. Temporal is the source of truth: the caller passes the stored workflow id, so a reload resumes the same run and posts nothing.
 */
export function usePolledRun<T>({
  queryKey,
  queryFn,
  enabled,
  isOpen,
}: {
  queryKey: QueryKey;
  queryFn: (signal: AbortSignal) => Promise<T>;
  enabled: boolean;
  isOpen: (data: T | undefined) => boolean;
}) {
  const refetchInterval = usePollInterval(JSON.stringify(queryKey), (data) => isOpen(data as T | undefined));
  return useQuery({
    queryKey,
    enabled,
    retry: false,
    staleTime: 0,
    queryFn: ({ signal }) => queryFn(signal),
    refetchInterval,
  });
}

/** Return `value`, updated at most once per `ms` (leading edge immediately), so a live region announces at most one step change per interval. */
export function useThrottled<T>(value: T, ms: number): T {
  const [shown, setShown] = useState(value);
  const last = useRef(0);
  useEffect(() => {
    const elapsed = Date.now() - last.current;
    const timer = window.setTimeout(
      () => {
        last.current = Date.now();
        setShown(value);
      },
      elapsed >= ms ? 0 : ms - elapsed
    );
    return () => window.clearTimeout(timer);
  }, [value, ms]);
  return shown;
}
