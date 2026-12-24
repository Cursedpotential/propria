// Byline: Claude Code · Sonnet 5.5 · 2026-12-24
// SurrealDB client for the Workbench message viewer.
// Connects directly from the browser to SurrealDB over WebSocket (wss://).
// All connection values resolve from Vite env vars — nothing hardcoded, per AGENTS.md anti-hardcoding rule.
// Required env vars:
//   VITE_SURREAL_URL      — wss://<host>/rpc  (tailnet, same system or same mesh)
//   VITE_SURREAL_USER     — username
//   VITE_SURREAL_PASSWORD — password
// Optional:
//   VITE_SURREAL_NAMESPACE — namespace (default "analysis")
//   VITE_SURREAL_DATABASE  — database (default "main")
import { Surreal, type RecordID } from "surrealdb.js";

const SURREAL_URL = import.meta.env.VITE_SURREAL_URL;
const SURREAL_NAMESPACE = import.meta.env.VITE_SURREAL_NAMESPACE || "analysis";
const SURREAL_DATABASE = import.meta.env.VITE_SURREAL_DATABASE || "main";
const SURREAL_USER = import.meta.env.VITE_SURREAL_USER;
const SURREAL_PASSWORD = import.meta.env.VITE_SURREAL_PASSWORD;

if (!SURREAL_URL) {
  throw new Error("VITE_SURREAL_URL is required (e.g. wss://host:8000/rpc)");
}
if (!SURREAL_USER || !SURREAL_PASSWORD) {
  throw new Error("VITE_SURREAL_USER and VITE_SURREAL_PASSWORD are required");
}

/** One shared Surreal client — persistent WebSocket, safe for concurrent use across components. */
class SurrealClient {
  private db: Surreal;
  private connected = false;
  private connectPromise: Promise<void> | null = null;

  constructor() {
    this.db = new Surreal();
  }

  /** Connect once, authenticate, and select the analysis/main database. */
  async connect(): Promise<void> {
    if (this.connected) return;
    if (this.connectPromise) return this.connectPromise;
    this.connectPromise = (async () => {
      await this.db.connect(SURREAL_URL);
      await this.db.signin({ user: SURREAL_USER, pass: SURREAL_PASSWORD });
      await this.db.use({ namespace: SURREAL_NAMESPACE, database: SURREAL_DATABASE });
      this.connected = true;
    })();
    return this.connectPromise;
  }

  async client(): Promise<Surreal> {
    await this.connect();
    return this.db;
  }

  async close(): Promise<void> {
    if (this.connected) {
      await this.db.close();
      this.connected = false;
      this.connectPromise = null;
    }
  }
}

export const surreal = new SurrealClient();

/** One context record from SurrealDB context_record table. */
export interface SurrealContextRecord {
  id: RecordID | string;
  native_id: string;
  ordinal: number;
  kind: string;
  content?: string | null;
  role?: string | null;
  parent_native_ids: string[];
  branch_id?: string | null;
  occurred_at?: string | null;
  known_at?: string | null;
  raw_time?: string | null;
  native: Record<string, unknown>;
}

/** Page context records from SurrealDB, ordered by ordinal ascending. */
export async function listContextRecords(
  generationId: string,
  afterOrdinal = -1,
  limit = 100
): Promise<{ items: SurrealContextRecord[]; next_after_ordinal: number | null }> {
  const db = await surreal.client();
  const result = await db.query<SurrealContextRecord[]>(
    `SELECT * FROM context_record WHERE generation_key = $g AND ordinal > $o ORDER BY ordinal ASC LIMIT $l;`,
    { g: generationId, o: afterOrdinal, l: limit }
  );
  const rows = result[0]?.result ?? [];
  let next: number | null = null;
  if (rows.length > 0) {
    const last = rows[rows.length - 1];
    next = last.ordinal;
    if (rows.length === limit) {
      const more = await db.query<SurrealContextRecord[]>(
        `SELECT * FROM context_record WHERE generation_key = $g AND ordinal > $o LIMIT 1;`,
        { g: generationId, o: last.ordinal }
      );
      if ((more[0]?.result ?? []).length === 0) next = null;
    }
  }
  return { items: rows, next_after_ordinal: next };
}

/** Subscribe to live context record changes for a generation. */
export async function* liveContextRecords(
  generationId: string
): AsyncGenerator<{ action: string; result: SurrealContextRecord[] }> {
  const db = await surreal.client();
  const live = await db.live<SurrealContextRecord[]>(
    `SELECT * FROM context_record WHERE generation_key = $g ORDER BY ordinal ASC;`,
    { g: generationId }
  );
  for await (const patch of live) {
    yield patch;
  }
}

/** Read one exact context record by record ID. */
export async function getContextRecord(recordId: string): Promise<SurrealContextRecord | null> {
  const db = await surreal.client();
  const result = await db.query<SurrealContextRecord[]>(
    `SELECT * FROM context_record WHERE id = $id;`,
    { id: recordId }
  );
  const rows = result[0]?.result ?? [];
  return rows.length > 0 ? rows[0] : null;
}

/** Add or replace an annotation on one context record. Writes back to SurrealDB. */
export async function annotateRecord(
  recordId: string,
  annotation: { note: string; created_by: string; created_at: string }
): Promise<void> {
  const db = await surreal.client();
  await db.query(
    `UPDATE type::record($id) SET annotation = $ann WHERE id = $id;`,
    { id: recordId, ann: annotation }
  );
}

/** Add or replace annotations on multiple context records. Writes back to SurrealDB. */
export async function annotateRecords(
  recordIds: string[],
  annotation: { note: string; created_by: string; created_at: string }
): Promise<void> {
  const db = await surreal.client();
  const ids = recordIds.map((id) => typeRecordId(id));
  await db.query(
    `UPDATE $ids SET annotation = $ann WHERE id IN $ids;`,
    { ids, ann: annotation }
  );
}

/** Update the display/contact name for one context record. Writes back to SurrealDB. */
export async function updateRecordContactName(
  recordId: string,
  contactName: string
): Promise<void> {
  const db = await surreal.client();
  await db.query(
    `UPDATE type::record($id) SET native.sender_name = $name WHERE id = $id;`,
    { id: recordId, name: contactName }
  );
}

/** Update the display/contact name for multiple context records. Writes back to SurrealDB. */
export async function updateRecordContactNames(
  recordIds: string[],
  contactName: string
): Promise<void> {
  const db = await surreal.client();
  const ids = recordIds.map((id) => typeRecordId(id));
  await db.query(
    `UPDATE $ids SET native.sender_name = $name WHERE id IN $ids;`,
    { ids, name: contactName }
  );
}

function typeRecordId(id: string): RecordID {
  if (id.includes(":")) {
    const [tb, key] = id.split(":");
    return new RecordID(tb, key);
  }
  return new RecordID("context_record", id);
}
