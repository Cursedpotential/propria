// Byline: Claude Code · Opus 5 · 2026-09-20 (cursor-paged message rows for the Review message browser)
// Byline: Claude Code · Sonnet 5.5 · 2026-10-03 (table preview line capped at 300 characters)
"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { getProfferPreviewMessages, type ProfferPreviewMessageFilters } from "@/lib/api-client";
import type { MatterMode, ProfferPreviewMessage, ProfferPreviewParticipant } from "@/lib/shared/types";

export type { ProfferPreviewMessageFilters };

/** Page size for one cursor request against the governed messages endpoint. */
export const MESSAGE_PAGE_SIZE = 200;

/** Self-authored messages carry the reserved `self` display name from the parser. */
const SELF_DISPLAY_NAME = "self";

export type MessageDirection = "in" | "out" | "unknown";

/** One flattened grid row. The underlying record stays attached, never copied apart. */
export interface PreviewMessageRow {
  message: ProfferPreviewMessage;
  senderName: string;
  senderAddress: string | null;
  direction: MessageDirection;
  timeLabel: string;
  bodyLine: string;
  attachmentCount: number;
  /** Attachments this source names but carries no bytes for. */
  missingPayloadCount: number;
}

/** Bubble display contract permits a missing retained ordinal without weakening Proffer records. */
export type MessageDisplayRow = Omit<PreviewMessageRow, "message"> & {
  message: Omit<ProfferPreviewMessage, "ordinal"> & { ordinal?: number };
};

/** Longest one-line preview a table cell is given; the full body stays on the row's `message`. */
export const BODY_LINE_LIMIT = 300;

function singleLine(body: string) {
  const line = body
    .slice(0, BODY_LINE_LIMIT * 4)
    .replace(/\s+/gu, " ")
    .trim();
  return line.length > BODY_LINE_LIMIT || body.length > BODY_LINE_LIMIT * 4
    ? `${line.slice(0, BODY_LINE_LIMIT)}…`
    : line;
}

function timeLabel(sentAt: string | null | undefined) {
  if (!sentAt) return "Timestamp unavailable";
  const parsed = new Date(sentAt);
  return Number.isNaN(parsed.getTime()) ? sentAt : parsed.toLocaleString();
}

const EMPTY_FILTERS: ProfferPreviewMessageFilters = {};

/**
 * Fetches message rows for one preview attempt. `filters` is part of the query key: a
 * cursor is bound to the filter that minted it, so changing any filter value restarts
 * paging from the first page rather than reusing a stale cursor (the server 422s on that).
 */
export function useProfferPreviewMessages(
  previewHandle: string,
  mode: MatterMode,
  filters: ProfferPreviewMessageFilters = EMPTY_FILTERS,
  enabled = true
) {
  return useInfiniteQuery({
    queryKey: [
      "proffer",
      "preview-messages",
      mode,
      previewHandle,
      filters.q ?? "",
      filters.hasAttachments ?? false,
      filters.sender ?? "",
      filters.from ?? "",
      filters.to ?? "",
    ] as const,
    enabled: Boolean(previewHandle) && enabled,
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam, signal }) =>
      getProfferPreviewMessages(previewHandle, mode, pageParam, MESSAGE_PAGE_SIZE, signal, filters),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

/** Reads the server-reported match/total counts off the most recent loaded page.
 * `-1` (or a missing field, on an older engine) means "unavailable" and callers should
 * fall back to the count of rows actually loaded in this browser session. */
export function usePreviewMessageTotals(
  pages: Array<{ total_matches?: number | null; total_messages?: number | null }> | undefined
) {
  return useMemo(() => {
    const last = pages && pages.length > 0 ? pages[pages.length - 1] : undefined;
    const totalMatches = last?.total_matches;
    const totalMessages = last?.total_messages;
    return {
      totalMatches: totalMatches !== undefined && totalMatches !== null && totalMatches >= 0 ? totalMatches : null,
      totalMessages: totalMessages !== undefined && totalMessages !== null && totalMessages >= 0 ? totalMessages : null,
    };
  }, [pages]);
}

/**
 * Collapses every loaded cursor page into ordinal-sorted rows plus the merged
 * participant directory. Duplicate message identities across pages resolve to
 * the newest projection rather than repeating a row.
 */
export function usePreviewMessageRows(
  pages: Array<{ messages: ProfferPreviewMessage[]; participants: ProfferPreviewParticipant[] }> | undefined
) {
  return useMemo(() => {
    const participants = new Map<string, ProfferPreviewParticipant>();
    const messages = new Map<string, ProfferPreviewMessage>();
    (pages ?? []).forEach((page) => {
      page.participants.forEach((participant) => participants.set(participant.participant_id, participant));
      page.messages.forEach((message) => messages.set(message.message_id, message));
    });

    const rows: PreviewMessageRow[] = [...messages.values()]
      .sort((left, right) => left.ordinal - right.ordinal)
      .map((message) => {
        const participant = message.sender_participant_id ? participants.get(message.sender_participant_id) : undefined;
        const native = message.native_record?.native;
        const senderName =
          participant?.display_name ??
          (native?.sender_role === "source_owner" ? "Phone/export owner" : "Unattributed sender");
        return {
          message,
          senderName,
          senderAddress: participant?.canonical_address ?? null,
          direction: native
            ? native.direction === "sent"
              ? "out"
              : native.direction === "received"
                ? "in"
                : "unknown"
            : senderName === SELF_DISPLAY_NAME
              ? "out"
              : "in",
          timeLabel: message.sent_at
            ? timeLabel(message.sent_at)
            : native && typeof native.native_date === "string"
              ? `Native date: ${native.native_date}`
              : "Timestamp unavailable",
          bodyLine: singleLine(message.body) || "(no message body)",
          attachmentCount:
            native && Array.isArray(native.native_parts) ? native.native_parts.length : message.attachments.length,
          missingPayloadCount: message.attachments.filter((attachment) => attachment.payload_missing).length,
        };
      });

    return { rows, participants };
  }, [pages]);
}
