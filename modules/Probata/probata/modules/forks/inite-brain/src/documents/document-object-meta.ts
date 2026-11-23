/**
 * The caller's object metadata on a document (Propria B3, change 2).
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 *
 * Propria sends one Brain document per chunk of a package and needs every
 * held candidate to say where it came from: the Propria record locator,
 * the container and package, the source party, and the three clocks
 * (when it happened, when it was discovered, when it was recorded). The
 * review list (P3) and later queries filter on these.
 *
 * Kept apart from `meta` on purpose: `meta` is operator vocabulary that is
 * sanitized and projected onto every fact's `source.meta`, where ABAC rules
 * match it, and it is capped at 16 short scalars. These keys are typed and
 * validated here; an unknown key or a bad value is a 400 naming it, never a
 * silent drop (a dropped locator is a lost source).
 *
 * Pure module — no I/O.
 */
import { BadRequestException } from '@nestjs/common';

/** The keys a caller may set, with what each holds. */
export const OBJECT_META_STRING_KEYS = [
  // The Propria record this document was cut from (path, generation and turn range).
  'record_locator',
  'container_id',
  'package_id',
  // The exact source occurrence and version pinned by the Platform reader.
  'occurrence_id',
  'version_id',
  'generation_id',
  'conversation_id',
  'chunk_id',
  // Who holds the device or account the record came from, as a named person.
  'device_holder',
] as const;

/** The three clocks (IDENTITY.md; B4): when it happened, was discovered, was recorded. */
export const OBJECT_META_CLOCK_KEYS = ['occurred_at', 'discovered_at', 'recorded_at'] as const;

/** first = Matt's own; second = the other party's device; third = anyone else. */
export const SOURCE_PARTIES = ['first', 'second', 'third', 'unknown'] as const;

const MAX_STRING = 512;
const MAX_CLOCK_FIELD = 64;
const ISO = /^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/;

export type ObjectMeta = Record<string, unknown>;

/**
 * Validate a clock value: an ISO 8601 date or datetime, the word
 * `unknown`, or `{ value, precision?, tz_source? }` with such a value.
 */
function checkClock(key: string, v: unknown): unknown {
  const ok = (s: unknown) => typeof s === 'string' && (s === 'unknown' || ISO.test(s));
  if (ok(v)) return v;
  if (typeof v === 'object' && v !== null && !Array.isArray(v)) {
    const o = v as Record<string, unknown>;
    const extra = Object.keys(o).filter((k) => !['value', 'precision', 'tz_source'].includes(k));
    if (extra.length > 0) {
      throw new BadRequestException(`objectMeta.${key}: unknown field(s) ${extra.join(', ')}`);
    }
    if (!ok(o.value)) {
      throw new BadRequestException(
        `objectMeta.${key}.value must be an ISO 8601 date/datetime or 'unknown'`,
      );
    }
    for (const f of ['precision', 'tz_source']) {
      const fv = o[f];
      if (fv !== undefined && (typeof fv !== 'string' || fv.length > MAX_CLOCK_FIELD)) {
        throw new BadRequestException(
          `objectMeta.${key}.${f} must be a string of at most ${MAX_CLOCK_FIELD} characters`,
        );
      }
    }
    return { ...o };
  }
  throw new BadRequestException(
    `objectMeta.${key} must be an ISO 8601 date/datetime, 'unknown', or { value, precision?, tz_source? }`,
  );
}

/**
 * Validate a caller's objectMeta and return the stored form.
 *
 * Inputs: the raw `objectMeta` body field (undefined allowed). Output: a
 * copy holding only declared keys, or undefined when absent or empty.
 * Throws 400 for an unknown key, a non-string or over-long string, a
 * source_party outside first/second/third/unknown, an unknown span basis, or a bad clock.
 */
export function parseObjectMeta(input: unknown): ObjectMeta | undefined {
  if (input === undefined || input === null) return undefined;
  if (typeof input !== 'object' || Array.isArray(input)) {
    throw new BadRequestException('objectMeta must be an object');
  }
  const strings = new Set<string>(OBJECT_META_STRING_KEYS);
  const clocks = new Set<string>(OBJECT_META_CLOCK_KEYS);
  const out: ObjectMeta = {};
  for (const [key, value] of Object.entries(input as Record<string, unknown>)) {
    if (value === undefined || value === null) continue;
    if (strings.has(key)) {
      if (typeof value !== 'string' || value.length === 0 || value.length > MAX_STRING) {
        throw new BadRequestException(
          `objectMeta.${key} must be a non-empty string of at most ${MAX_STRING} characters`,
        );
      }
      out[key] = value;
    } else if (key === 'source_party') {
      if (typeof value !== 'string' || !(SOURCE_PARTIES as readonly string[]).includes(value)) {
        throw new BadRequestException(
          `objectMeta.source_party must be one of ${SOURCE_PARTIES.join(', ')}`,
        );
      }
      out[key] = value;
    } else if (key === 'span_basis') {
      if (value !== 'submitted_text') {
        throw new BadRequestException(`objectMeta.span_basis must be 'submitted_text'`);
      }
      out[key] = value;
    } else if (clocks.has(key)) {
      out[key] = checkClock(key, value);
    } else {
      throw new BadRequestException(
        `objectMeta.${key} is not a known key (allowed: ${[
          ...OBJECT_META_STRING_KEYS,
          'source_party',
          'span_basis',
          ...OBJECT_META_CLOCK_KEYS,
        ].join(', ')})`,
      );
    }
  }
  return Object.keys(out).length > 0 ? out : undefined;
}

/** The objectMeta keys the held-document list can filter on. */
export const OBJECT_META_FILTER_KEYS = [
  'container_id',
  'package_id',
  'occurrence_id',
  'version_id',
  'generation_id',
  'conversation_id',
  'source_party',
] as const;
