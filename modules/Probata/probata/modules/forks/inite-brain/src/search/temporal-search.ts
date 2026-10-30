import { DateTime, type Surreal } from 'surrealdb';
import { NotFoundException } from '@nestjs/common';
import { loadTemporalWorld, temporalIso, type TemporalRow } from '../common/temporal-store';
import { makeRowPolicyFilter, type PredicatePolicyLookup, type PolicyFilterableRow } from '../policy/row-filter';
import { principalScopeTags, scopeFenceActive, visibleUnderScope } from '../auth/scope-visibility';
import type { ReadPin } from '../episodes/read-pin.service';
import type { SearchDto } from './dto/search.dto';
import type { SearchHit } from './search.types';

/** Check historical ownership and scope against today's principal, in addition to current-row SQL grants. */
export function historicalVisible(row: TemporalRow, userId: string | undefined, scopes: string[]): boolean {
  if (row.userId != null && row.userId !== userId) return false;
  if (scopeFenceActive()) {
    if (row.scope != null && (!Array.isArray(row.scope) || row.scope.some(tag => typeof tag !== 'string'))) return false;
    if (!visibleUnderScope((row.scope ?? []) as string[], principalScopeTags())) return false;
  }
  if (!scopes.includes('brain:read_pii') && row.piiClass != null) return false;
  if (row.userScopes != null && (!Array.isArray(row.userScopes) || (row.userScopes.length > 0 && (row.userScopes.length !== 1 || row.userScopes[0] !== userId)))) return false;
  if (String(row.id).startsWith('episode_segment:') && userId && row.userId == null) {
    // Historical mixed-member windows require positive membership; unknown is not global.
    if (!Array.isArray(row.userIds) || (row.userIds.length > 0 && !row.userIds.includes(userId))) return false;
  }
  return true;
}

/** Read an entity's actual reconstructed fact state with today's authorization and separate clock metadata. */
export async function readTemporalEntity(options: {
  db: Surreal; entityId: string; clocks: { knownAt?: string | undefined; atInstant?: string | undefined; asOf?: string | undefined };
  userId?: string | undefined; scopes: string[]; policyLookup?: PredicatePolicyLookup | undefined; timeline?: boolean;
}) {
  const world = await loadTemporalWorld(options.db, options.clocks, options.userId);
  const policy = makeRowPolicyFilter({ callerScopes: options.scopes, surface: 'entity_profile', policyLookup: options.policyLookup });
  const allowed = (row: TemporalRow) => {
    const current = world.current.get(String(row.id));
    if (!current || !historicalVisible(current, options.userId, options.scopes) || !historicalVisible(row, options.userId, options.scopes)) return false;
    const predicate = String(row.predicate ?? 'name');
    return policy.filter({ ...current, predicate } as PolicyFilterableRow) && policy.filter({ ...row, predicate } as PolicyFilterableRow);
  };
  const entity = world.rows.get(options.entityId);
  if (!entity || !allowed(entity)) throw new NotFoundException(`Entity ${options.entityId} not found at the requested clocks`);
  if (options.timeline) {
    const events: Array<Record<string, unknown>> = [];
    const states = new Map<string, TemporalRow>();
    for (const event of [...world.events].sort((a, b) => a.sequence - b.sequence)) {
      const row = event.snapshot;
      if (String(row.entityId) !== options.entityId || !allowed(row)) continue;
      const id = String(row.id), previous = states.get(id);
      states.set(id, row);
      if (!previous) events.push({ type: 'fact.recorded', at: temporalIso(event.knownAt), validFrom: temporalIso(row.validFrom) ?? '', factId: id, predicate: row.predicate, object: row.object, source: row.source, confidence: row.confidence });
      else if ((row.status === 'retracted' || row.status === 'superseded') && previous.status !== row.status) events.push({ type: 'fact.retracted', at: temporalIso(event.knownAt), factId: id, retractedBy: row.retractedBy ?? null, reason: row.retractionReason ?? row.status });
    }
    policy.finish();
    events.sort((a, b) => String(a.at).localeCompare(String(b.at)));
    return { entityId: options.entityId, events, temporal: world.metadata };
  }
  const facts = [...world.rows.values()].filter(row => String(row.entityId) === options.entityId && String(row.id).startsWith('knowledge_fact:') && allowed(row) && temporalValid(row, world.valid) && row.retractedAt == null && row.status !== 'compacted' && row.status !== 'corroborating').map(row => ({
    factId: String(row.id), predicate: String(row.predicate), object: String(row.object), confidence: Number(row.confidence), validFrom: temporalIso(row.validFrom) ?? '', ...(temporalIso(row.validUntil) ? { validUntil: temporalIso(row.validUntil)! } : {}), status: String(row.status ?? 'active'),
  }));
  policy.finish();
  return { entityId: options.entityId, canonicalName: String(entity.canonicalName), type: String(entity.type), externalRefs: (entity.externalRefs ?? {}) as Record<string, string>, facts, temporal: world.metadata };
}

/** Hydrate both endpoints and relation content from the same temporal world, with current authorization. */
export async function readTemporalConnections(options: {
  db: Surreal; entityId: string; clocks: { knownAt?: string | undefined; atInstant?: string | undefined; asOf?: string | undefined };
  userId?: string | undefined; scopes: string[]; kind?: string | undefined;
}) {
  const world = await loadTemporalWorld(options.db, options.clocks, options.userId);
  const visible = (row: TemporalRow | undefined): row is TemporalRow => Boolean(row && world.current.has(String(row.id)) && historicalVisible(row, options.userId, options.scopes) && historicalVisible(world.current.get(String(row.id))!, options.userId, options.scopes));
  const edges: Array<Record<string, unknown>> = [];
  for (const [id, edge] of world.rows) {
    if (!id.startsWith('knowledge_edge:') || !visible(edge) || !temporalValid(edge, world.valid)) continue;
    if (options.kind && edge.kind !== options.kind) continue;
    const from = world.rows.get(String(edge.in)), to = world.rows.get(String(edge.out));
    if (!visible(from) || !visible(to)) continue;
    const outbound = String(edge.in) === options.entityId;
    if (!outbound && String(edge.out) !== options.entityId) continue;
    const peer = outbound ? to : from;
    edges.push({ edgeId: id, from: String(edge.in), to: String(edge.out), kind: String(edge.kind), weight: Number(edge.weight ?? 1), source: edge.source, createdAt: temporalIso(edge.createdAt) ?? '', direction: outbound ? 'outbound' : 'inbound', neighbour: { id: String(peer.id), type: String(peer.type), canonicalName: String(peer.canonicalName) } });
  }
  return { entityId: options.entityId, edges, temporal: world.metadata };
}

/** Valid time is independent of knowledge time; unspecified bounds remain open, never invented. */
export function temporalValid(row: TemporalRow, valid: Date | DateTime, includeStale = false): boolean {
  if (includeStale) return true;
  const from = temporalIso(row.validFrom);
  const until = temporalIso(row.validUntil);
  return (!from || new DateTime(from).compare(new DateTime(valid.toISOString())) <= 0) && (!until || new DateTime(until).compare(new DateTime(valid.toISOString())) > 0);
}

/** Compute exact same-space cosine; absent/foreign vectors never impersonate compatible embeddings. */
function cosine(row: TemporalRow, query: number[] | undefined, space: string | undefined): number {
  const vector = row.embedding;
  if (!query || !Array.isArray(vector) || vector.length !== query.length || row.embeddingSpaceId !== space) return 0;
  if (vector.some(value => typeof value !== 'number' || !Number.isFinite(value))) return 0;
  let dot = 0, a = 0, b = 0;
  for (let i = 0; i < query.length; i++) {
    dot += Number(vector[i]) * query[i]!;
    a += Number(vector[i]) ** 2;
    b += query[i]! ** 2;
  }
  return a && b ? Math.max(0, dot / Math.sqrt(a * b)) : 0;
}

/**
 * Search a complete reconstructed content world instead of mixing historical facts with current indexes or graph legs.
 * Native current search remains unchanged. Historical search uses exact lexical/vector ranking over the same snapshot
 * for facts, entities, relations, source passages and derived records; current authorization is always re-applied.
 */
export async function searchTemporalWorld(options: {
  db: Surreal; dto: SearchDto; callerScopes: string[]; pin: ReadPin;
  policyLookup?: PredicatePolicyLookup | undefined;
  queryVector?: number[] | undefined; embeddingSpace?: string | undefined;
  graphRefs?: string[] | undefined;
}) {
  const { db, dto, callerScopes, pin } = options;
  const world = await loadTemporalWorld(db, dto, dto.userId);
  const policy = makeRowPolicyFilter({ callerScopes, surface: 'search', policyLookup: options.policyLookup });
  const allowed = (row: TemporalRow): boolean => {
    const current = world.current.get(String(row.id));
    if (!current || !historicalVisible(current, dto.userId, callerScopes) || !historicalVisible(row, dto.userId, callerScopes)) return false;
    const predicate = String(row.predicate ?? row.kind ?? 'verbatim');
    return policy.filter({ ...current, predicate } as PolicyFilterableRow) && policy.filter({ ...row, predicate } as PolicyFilterableRow);
  };
  const entities = new Map<string, TemporalRow>();
  for (const [id, row] of world.rows) if (id.startsWith('knowledge_entity:') && allowed(row)) entities.set(id, row);
  let graphIds: Set<string> | undefined;
  if (options.graphRefs !== undefined) {
    const names = options.graphRefs.map(name => name.toLocaleLowerCase());
    const seeds = new Set([...entities].filter(([id, row]) => names.includes(id.toLocaleLowerCase()) || names.includes(String(row.canonicalName).toLocaleLowerCase()) || dto.query.toLocaleLowerCase().includes(String(row.canonicalName).toLocaleLowerCase())).map(([id]) => id));
    graphIds = new Set(seeds);
    for (const [id, edge] of world.rows) {
      if (!id.startsWith('knowledge_edge:') || !allowed(edge) || !temporalValid(edge, world.valid)) continue;
      const from = String(edge.in), to = String(edge.out);
      if (!entities.has(from) || !entities.has(to)) continue;
      if (seeds.has(from)) graphIds.add(to);
      if (seeds.has(to)) graphIds.add(from);
    }
  }
  const hits = new Map<string, SearchHit>();
  const words = dto.query.toLocaleLowerCase().match(/[\p{L}\p{N}_-]+/gu) ?? [];
  const pins = pin == null ? null : typeof pin === 'string' ? [pin] : pin;
  const add = (row: TemporalRow, entity: TemporalRow, predicate: string, object: string) => {
    if (!allowed(row) || !temporalValid(row, world.valid, Boolean(dto.includeStale))) return;
    if (row.retractedAt != null && !dto.includeRetracted) return;
    if (row.status === 'compacted' || row.status === 'corroborating') return;
    if (row.status === 'competing' && dto.includeContested === false) return;
    if (row.derivedVersion != null && (pins == null || !pins.includes(String(row.derivedVersion)))) return;
    if (String(row.id).startsWith('knowledge_fact:') && (pins == null ? row.derivedVersion != null : !pins.includes(String(row.derivedVersion)))) return;
    const id = String(entity.id);
    if (graphIds && !graphIds.has(id)) return;
    if (dto.entityIds?.length && !dto.entityIds.some(value => value === id || `knowledge_entity:${value}` === id)) return;
    if (dto.entityTypes?.length && !dto.entityTypes.includes(String(entity.type ?? ''))) return;
    if (dto.predicates?.length && !dto.predicates.includes(predicate)) return;
    const confidence = typeof row.confidence === 'number' ? row.confidence : 1;
    if (confidence < (dto.minConfidence ?? 0) || confidence < (dto.confidenceFloor ?? 0)) return;
    if (dto.requireProvenance && row.source == null) return;
    const text = `${entity.canonicalName ?? ''} ${predicate} ${object}`.toLocaleLowerCase();
    const lexical = words.length ? words.filter(word => text.includes(word)).length / words.length : 0;
    const vector = cosine(row, options.queryVector, options.embeddingSpace);
    const score = graphIds ? 1 : dto.searchMode === 'vector' ? vector : dto.searchMode === 'lexical' ? lexical : Math.max(vector, lexical);
    if (score <= 0) return;
    const hit = hits.get(id) ?? { entityId: id, entityType: String(entity.type ?? 'derived'), canonicalName: String(entity.canonicalName ?? id), externalRefs: (entity.externalRefs ?? {}) as Record<string, string>, facts: [], score: 0 };
    hit.facts.push({ factId: String(row.id), predicate, object, confidence, validFrom: temporalIso(row.validFrom) ?? '', ...(temporalIso(row.validUntil) ? { validUntil: temporalIso(row.validUntil)! } : {}), status: String(row.status ?? 'active'), score });
    hit.score = Math.max(hit.score, score);
    hits.set(id, hit);
  };
  for (const [id, row] of world.rows) {
    if (id.startsWith('knowledge_entity:')) continue;
    if (id.startsWith('knowledge_edge:')) {
      const from = entities.get(String(row.in)), to = entities.get(String(row.out));
      if (from && to) add(row, from, String(row.kind ?? 'related_to'), String(to.canonicalName ?? ''));
      continue;
    }
    const entity = entities.get(String(row.entityId));
    const text = [row.object, row.text, row.gist, row.summary, row.content, row.statement, row.description].find(value => typeof value === 'string');
    if (typeof text !== 'string') continue;
    add(row, entity ?? { id: row.id, type: id.split(':')[0], canonicalName: String(row.title ?? row.conversationId ?? id) }, String(row.predicate ?? 'verbatim'), text);
  }
  policy.finish();
  const results = [...hits.values()].sort((a, b) => b.score - a.score || a.entityId.localeCompare(b.entityId)).slice(0, Math.min(dto.limit ?? 10, 100));
  for (const hit of results) hit.facts.sort((a, b) => b.score - a.score || a.factId.localeCompare(b.factId));
  return { results, temporal: { ...world.metadata, derivedReadPin: pin, vectorComparison: 'declared-space-only' } };
}
