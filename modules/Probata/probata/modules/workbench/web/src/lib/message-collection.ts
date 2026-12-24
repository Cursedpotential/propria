// Byline: Claude Code · Sonnet 5.5 · 2026-12-23
// TanStack DB collection for messages — reactive client-first store on top of
// TanStack Query. Wraps the imported-messages API so filtering, sorting and
// selection stay reactive without re-fetching from the server for every change.
// 140k+ messages in the normalized table make differential dataflow worthwhile.
"use client";

import { createCollection } from "@tanstack/react-db";
import { queryCollectionOptions } from "@tanstack/query-db-collection";
import { z } from "zod";

import { importedApi, type ImportedMessage } from "@/lib/imported-client";

// ── Zod schema for message records ─────────────────────────────────────────
export const messageSchema = z.object({
  id: z.string(),
  at: z.string().nullable(),
  body: z.string(),
  outgoing: z.boolean(),
  sender: z.object({
    id: z.string(),
    label: z.string(),
    number: z.string().nullable(),
  }),
  attachments: z.number(),
  party: z.enum(["first_party", "third_party", null]),
  certainty: z.string().nullable(),
});

export type MessageRecord = z.infer<typeof messageSchema>;

// ── Convert API message to DB record ───────────────────────────────────────
function toDbRecord(message: ImportedMessage): MessageRecord {
  return {
    id: message.id,
    at: message.at,
    body: message.body,
    outgoing: message.outgoing,
    sender: {
      id: message.sender.id,
      label: message.sender.label,
      number: message.sender.number ?? null,
    },
    attachments: message.attachments,
    party: message.party,
    certainty: message.certainty,
  };
}

// ── Message collection — module-level singleton ────────────────────────────
// Syncs with TanStack Query for server fetching; provides reactive local
// queries via useLiveQuery for filtering/sorting 140k+ messages locally.
export const messageCollection = createCollection(
  queryCollectionOptions({
    queryKey: ["db-messages"],
    queryFn: async () => {
      // Seed collection is empty; messages are added via addMessages() below
      // when a conversation is opened. This keeps the collection as a local
      // reactive cache rather than pre-loading all 140k messages.
      return [] as MessageRecord[];
    },
    getKey: (item) => item.id,
    schema: messageSchema,
    syncMode: "on-demand",
    onInsert: async ({ transaction }) => {
      // Messages are immutable — no server writes from this collection
    },
    onUpdate: async ({ transaction }) => {
      // Selection state lives in TanStack Store/Form, not DB writes
    },
    onDelete: async ({ transaction }) => {
      // Messages are immutable records
    },
  })
);

/** Add fetched messages to the reactive collection. Call after each Query page load. */
export function addMessages(messages: ImportedMessage[]) {
  const records = messages.map(toDbRecord);
  messageCollection.insert(records);
}

export type { MessageDisplayRow } from "@/hooks/use-preview-messages";
