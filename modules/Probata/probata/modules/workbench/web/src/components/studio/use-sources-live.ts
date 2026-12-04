import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { applyCatalogLiveEvent, CATALOG_TABLES, PLATFORM_CATALOG_KEY } from "@/lib/platform-catalog-client";
import { applyStudioLiveEvent, STUDIO_KEY, STUDIO_LIVE_TABLES } from "@/lib/studio-client";

/** The live channel URL with the tables the Source Package card listens to (plan D10). Occurrence and edge rows are left out. */
export const SOURCES_LIVE_URL = `/api/live?tables=${[...STUDIO_LIVE_TABLES, ...CATALOG_TABLES].join(",")}`;

/** Wait this long after a change before refetching, so a scan's burst of row changes becomes one refetch. */
export const LIVE_SETTLE_MS = 400;

/** Keep both modes of the Source Package card current from the one live channel (plan D10).
 * Inputs: `enabled` (the card is open). Output: none. Effects: opens one same-origin `EventSource` on `/api/live` while enabled;
 * `change` events go to `applyStudioLiveEvent` (Intake) and `applyCatalogLiveEvent` (Catalog), batched by LIVE_SETTLE_MS; a `status`
 * event with `resync: true` refetches every Cell Studio and catalog read. Activation and each successful connection
 * also refresh these reads, recovering changes missed while a retained panel was hidden or its stream disconnected.
 * Writes and selection/draft state never go through here. Reads refresh on activation even without EventSource support.
 */
export function useSourcesLive(enabled: boolean): void {
  const client = useQueryClient();
  useEffect(() => {
    if (!enabled) return;
    const refresh = () => {
      void client.invalidateQueries({ queryKey: STUDIO_KEY });
      void client.invalidateQueries({ queryKey: PLATFORM_CATALOG_KEY });
    };
    refresh();
    if (typeof EventSource === "undefined") return;
    const source = new EventSource(SOURCES_LIVE_URL);
    let pending: Array<Record<string, unknown>> = [];
    let timer: number | undefined;
    const flush = () => {
      const batch = pending;
      pending = [];
      timer = undefined;
      const seen = new Set<string>();
      for (const event of batch) {
        const key = `${String(event.table)}|${String((event.record as Record<string, unknown> | undefined)?.container_id ?? "")}|${String(event.unit_id ?? "")}`;
        if (seen.has(key)) continue;
        seen.add(key);
        applyStudioLiveEvent(client, event);
        applyCatalogLiveEvent(client, event);
      }
    };
    const onChange = (message: MessageEvent<string>) => {
      try {
        pending.push(JSON.parse(message.data) as Record<string, unknown>);
      } catch {
        return;
      }
      if (timer === undefined) timer = window.setTimeout(flush, LIVE_SETTLE_MS);
    };
    const onStatus = (message: MessageEvent<string>) => {
      let resync = false;
      try {
        resync = (JSON.parse(message.data) as { resync?: unknown }).resync === true;
      } catch {
        resync = false;
      }
      if (!resync) return;
      refresh();
    };
    source.addEventListener("open", refresh);
    source.addEventListener("change", onChange as EventListener);
    source.addEventListener("status", onStatus as EventListener);
    return () => {
      if (timer !== undefined) window.clearTimeout(timer);
      source.removeEventListener("open", refresh);
      source.removeEventListener("change", onChange as EventListener);
      source.removeEventListener("status", onStatus as EventListener);
      source.close();
    };
  }, [client, enabled]);
}
