import { BadRequestException, ServiceUnavailableException } from '@nestjs/common';
import { DateTime, type Surreal } from 'surrealdb';
import { temporalInstant } from './temporal-read';
import { scopeFenceSql } from '../auth/scope-visibility';
import { segmentUserGate } from '../auth/segment-scope';
import { publishTemporalMetadata } from './temporal-context';

/** Every content family reconstructed together; no present-day graph/backfill leg is mixed in. */
export const TEMPORAL_TABLES = ['knowledge_entity', 'knowledge_fact', 'knowledge_edge', 'episode_segment', 'episode', 'memory_episode', 'semantic_belief', 'strategy_memory', 'procedural_memory', 'community_node', 'derived_representation'] as const;
export type TemporalRow = Record<string, unknown> & { id: unknown };
export interface TemporalEvent {
  recordId: unknown;
  tableName: string;
  sequence: number;
  knownAt: unknown;
  snapshot: TemporalRow;
}
export interface TemporalClocks { knownAt?: string | undefined; atInstant?: string | undefined; asOf?: string | undefined }

/** Canonicalize SDK Date/Datetime values without fabricating an absent clock. */
export function temporalIso(value: unknown): string | undefined {
  if (value == null) return undefined;
  if (value instanceof DateTime) return value.toISOString();
  const raw = value instanceof Date ? value : typeof (value as { toDate?: unknown }).toDate === 'function'
    ? (value as { toDate(): Date }).toDate() : new Date(String(value));
  return Number.isFinite(raw.getTime()) ? raw.toISOString() : undefined;
}

/** Reduce immutable application-write events independently of the database VERSION instant. */
export function reconstructTemporalRows(events: TemporalEvent[], known: Date | DateTime): Map<string, TemporalRow> {
  const latest = new Map<string, TemporalEvent>();
  for (const event of events) {
    const at = temporalIso(event.knownAt);
    if (!at || new DateTime(at).compare(new DateTime(known.toISOString())) > 0) continue;
    const id = String(event.recordId);
    const previous = latest.get(id);
    if (!previous || event.sequence > previous.sequence) latest.set(id, event);
  }
  return new Map([...latest].map(([id, event]) => [id, event.snapshot]));
}

/**
 * Read one complete temporal content world with current grants and an optional independent MVCC instant.
 * All queries use this invocation's bindings; no process-global clock or cross-request connection state is changed.
 * Current scope gates run on the unversioned connection and intersect historical scope later in the reader.
 */
export async function loadTemporalWorld(db: Surreal, clocks: TemporalClocks, userId: string | undefined) {
  temporalInstant(clocks.knownAt, 'knownAt');
  temporalInstant(clocks.atInstant, 'atInstant');
  temporalInstant(clocks.asOf, 'asOf');
  const system = clocks.atInstant === undefined ? null : new DateTime(clocks.atInstant);
  const [coverageRows] = await db.query<[Array<{ since: unknown; readAt?: unknown }>]>(
    'SELECT since, time::now() AS readAt FROM brain_temporal_meta:coverage',
  );
  const since = temporalIso(coverageRows?.[0]?.since);
  if (!since) throw new ServiceUnavailableException('Temporal history is not initialized; apply the additive history migration before temporal reads');
  const readAt = clocks.knownAt ?? temporalIso(coverageRows?.[0]?.readAt);
  if (!readAt) throw new ServiceUnavailableException('The database did not report its read clock');
  const known = new DateTime(readAt);
  const valid = clocks.asOf === undefined ? known : new DateTime(clocks.asOf);
  if (known.compare(new DateTime(since)) < 0) throw new BadRequestException(`knownAt precedes available application history (${since})`);
  let versionSince: string | undefined;
  if (system) {
    versionSince = process.env.BRAIN_VERSIONED_READS_SINCE;
    const verified = temporalInstant(versionSince, 'BRAIN_VERSIONED_READS_SINCE');
    if (!verified) throw new ServiceUnavailableException('atInstant requires verified SurrealKV VERSION support and BRAIN_VERSIONED_READS_SINCE');
    if (system.compare(new DateTime(versionSince!)) < 0 || system.compare(new DateTime(since)) < 0) {
      throw new BadRequestException('atInstant precedes verified snapshot/history coverage');
    }
  }
  const current = new Map<string, TemporalRow>();
  // Authorization and current row visibility deliberately DO NOT use VERSION.
  for (const table of TEMPORAL_TABLES) {
    const tags = scopeFenceSql(userId, 'temporalScope');
    const scope = userId ? '(userId IS NONE OR userId = $temporalUser)' : 'userId IS NONE';
    const segment = table === 'episode_segment' ? segmentUserGate(userId) : { clause: '', params: {} };
    for (let offset = 0; ; offset += 500) {
      const [rows] = await db.query<[TemporalRow[]]>(
        `SELECT * FROM ${table} WHERE ${scope} ${tags.clause} ${segment.clause} ORDER BY id LIMIT 500 START $offset`,
        { temporalUser: userId, offset, ...tags.params, ...segment.params },
      );
      for (const row of rows ?? []) current.set(String(row.id), row);
      if ((rows ?? []).length < 500) break;
      if (offset >= 100_000) throw new ServiceUnavailableException('Temporal exact-read bound exceeded; no partial historical answer was returned');
    }
  }
  const events: TemporalEvent[] = [];
  for (let offset = 0; ; offset += 500) {
    const [page] = await db.query<[TemporalEvent[]]>(
      `SELECT recordId, tableName, sequence, knownAt, snapshot FROM brain_temporal_version WHERE knownAt <= $known ORDER BY knownAt, recordId, sequence LIMIT 500 START $offset${system ? ' VERSION $system' : ''}`,
      { known, offset, ...(system ? { system } : {}) },
    );
    events.push(...(page ?? []));
    if ((page ?? []).length < 500) break;
    if (offset >= 100_000) throw new ServiceUnavailableException('Temporal journal read bound exceeded; no partial historical answer was returned');
  }
  const rows = reconstructTemporalRows(events, known);
  const metadata = {
    validAt: valid.toISOString(), knownAt: known.toISOString(), atInstant: system?.toISOString() ?? null,
    historySince: since, versionedReadsSince: versionSince ?? null,
    retrieval: 'exact-reconstructed-history', authorization: 'current-grants-intersect-historical-scope',
    families: [...TEMPORAL_TABLES],
  };
  publishTemporalMetadata(metadata);
  return { rows, current, events, valid, known, metadata };
}
