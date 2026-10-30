import { AsyncLocalStorage } from 'node:async_hooks';
import { Observable } from 'rxjs';
import type { CallHandler, ExecutionContext, NestInterceptor } from '@nestjs/common';
import { NotImplementedException } from '@nestjs/common';
import { rejectUnsupportedSearchTime } from './temporal-read';
import type { TemporalClocks } from './temporal-store';

const clocks = new AsyncLocalStorage<{ clocks: Readonly<TemporalClocks>; metadata?: Record<string, unknown> }>();

/** Read this request's independent clocks; no mutable process-global clock is shared. */
export function requestTemporalClocks(): Readonly<TemporalClocks> {
  return clocks.getStore()?.clocks ?? {};
}

/** Attach verified coverage/read strategy to this request's response without changing any clock or principal. */
export function publishTemporalMetadata(metadata: Record<string, unknown>): void {
  const current = clocks.getStore();
  if (current) current.metadata = metadata;
}

/** Return the metadata of the reconstructed world actually read by this request. */
export function requestTemporalMetadata(): Record<string, unknown> | undefined {
  return clocks.getStore()?.metadata;
}

/** Carry clocks through nested search/graph/multi-hop calls without changing authorization context. */
export function withTemporalRead<T>(input: TemporalClocks, run: () => T): T {
  const selected = { ...requestTemporalClocks() };
  for (const name of ['knownAt', 'atInstant', 'asOf'] as const) if (input[name] !== undefined) selected[name] = input[name];
  rejectUnsupportedSearchTime(selected);
  return clocks.run({ clocks: Object.freeze(selected) }, run);
}

/** Preserve explicitly supplied REST clocks through nested native read services and their awaits. */
export class TemporalReadInterceptor implements NestInterceptor {
  intercept(context: ExecutionContext, next: CallHandler): Observable<unknown> {
    if (context.getType() !== 'http') return next.handle();
    const req = context.switchToHttp().getRequest<{ body?: TemporalClocks; query?: TemporalClocks; path?: string }>();
    const input = { ...req.query, ...req.body };
    if (input.knownAt === undefined && input.atInstant === undefined) return next.handle();
    if (/^\/v1\/entities\/(?:autocomplete|search|top)\/?$/.test(req.path ?? '')) throw new NotImplementedException('This entity listing does not declare temporal reads');
    if (!/^\/v1\/(?:search(?:\/multi-hop)?|synthesize|facts\/[^/]+(?:\/provenance)?|entities\/[^/]+(?:\/(?:timeline|connections))?)\/?$/.test(req.path ?? '')) {
      throw new NotImplementedException('This route does not declare temporal reads; use temporal search, synthesis, or entity profile/timeline/connections');
    }
    return new Observable(subscriber => withTemporalRead(input, () => next.handle().subscribe({
      next: value => subscriber.next(value && typeof value === 'object' ? { ...value, ...(requestTemporalMetadata() ? { temporal: requestTemporalMetadata() } : {}) } : value),
      error: error => subscriber.error(error), complete: () => subscriber.complete(),
    })));
  }
}
