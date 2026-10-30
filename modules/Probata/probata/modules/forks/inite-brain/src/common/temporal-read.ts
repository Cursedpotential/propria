import { DateTime } from 'surrealdb';
import { BadRequestException, ServiceUnavailableException } from '@nestjs/common';
import { isISO8601 } from 'class-validator';

/** Parse an explicit clock instant without substituting wall time or guessing an offset. */
export function temporalInstant(value: string | undefined, name: string): Date | null {
  if (value === undefined) return null;
  if (!isISO8601(value, { strict: true }) || !/T.*(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)) {
    throw new BadRequestException(`${name} must be an ISO 8601 instant with a timezone`);
  }
  const result = new Date(value);
  if (!Number.isFinite(result.getTime())) throw new BadRequestException(`${name} is invalid`);
  return result;
}

/** Validate the independently supplied system snapshot and require an explicit verified-engine capability. */
export function rejectSystemSnapshot(atInstant: unknown): void {
  if (atInstant === undefined) return;
  temporalInstant(String(atInstant), 'atInstant');
  if (!process.env.BRAIN_VERSIONED_READS_SINCE) {
    throw new ServiceUnavailableException('atInstant requires verified SurrealKV VERSION support and BRAIN_VERSIONED_READS_SINCE');
  }
}

/**
 * Resolve knownAt as the independent application knowledge cutoff, retaining recordedAt as an alias.
 * Inputs are explicit request instants; outputs are the existing fact-recordedAt-axis Date or null.
 * This is application knowledge time, not actor discovery time; a historical observed-time write override is unimplemented.
 * Conflicting aliases and unsupported system snapshots fail before any query or model call.
 */
export function entityKnownAt(options: {
  knownAtRaw?: string | undefined;
  recordedAtRaw?: string | undefined;
  atInstantRaw?: string | undefined;
}): Date | null {
  rejectSystemSnapshot(options.atInstantRaw);
  const known = temporalInstant(options.knownAtRaw, 'knownAt');
  const recorded = options.recordedAtRaw === undefined ? null : new Date(options.recordedAtRaw);
  if (recorded && !Number.isFinite(recorded.getTime())) throw new BadRequestException('recordedAt is invalid');
  if (known && recorded && new DateTime(options.knownAtRaw!).compare(new DateTime(options.recordedAtRaw!)) !== 0) {
    throw new BadRequestException('knownAt and recordedAt must name the same instant when both are supplied');
  }
  return known ?? recorded;
}

/** Validate search clocks before routing them to the complete immutable-history reader. */
export function rejectUnsupportedSearchTime(options: { knownAt?: unknown; atInstant?: unknown }): void {
  rejectSystemSnapshot(options.atInstant);
  if (options.knownAt !== undefined) temporalInstant(String(options.knownAt), 'knownAt');
}

