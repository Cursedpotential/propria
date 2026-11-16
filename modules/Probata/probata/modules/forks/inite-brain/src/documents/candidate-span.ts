/**
 * Where a candidate sits in its document (Propria B3, change 1).
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 *
 * A reviewer has to see the words a candidate came from, and a correction
 * has to name the same place after a re-extraction, so every held
 * candidate carries a span over the STORED document text (redacted when
 * redaction is on, and trimmed — so offsets are not the caller's own
 * coordinates if it sent leading whitespace).
 *
 * Offsets are given twice (gotcha A-3): `charStart`/`charEnd` in UTF-16
 * code units, which is what JavaScript, the Brain chunker and the stored
 * chunk boundaries use, and `cpStart`/`cpEnd` in Unicode code points,
 * which is what Python, LangExtract and the canonical Propria turns use.
 * They differ on every character outside the Basic Multilingual Plane
 * (emoji, some CJK).
 *
 * When the words cannot be found (an inferred value, a document stored
 * without content) the span is the candidate's chunk, with `exact: false`:
 * a chunk locator, never an invented position.
 *
 * Pure module — no I/O.
 */
import type { DocumentChunk } from './chunker';

/** A candidate's place in the stored document text. */
export interface CandidateSpan {
  docId: string;
  chunkSeq: number;
  /** UTF-16 offsets into the stored document text. */
  charStart: number;
  charEnd: number;
  /** Code-point offsets into the same text. */
  cpStart: number;
  cpEnd: number;
  /** true = the quoted words were found; false = only the chunk is known. */
  exact: boolean;
  /** Which payload field was found ('clause', 'object', 'name'); absent for a chunk locator. */
  matched?: 'clause' | 'object' | 'name';
}

/** The fields of a candidate the locator reads. */
export interface SpanCandidate {
  kind: string;
  chunkSeq: number;
  payload: Record<string, unknown>;
}

/**
 * Rebuild the stored document text from its (overlapping) chunks.
 *
 * Inputs: the chunks in seq order, each with document-coordinate
 * charStart/charEnd. Output: the document text (empty when no chunks).
 * Chunks overlap by design (chunker.ts), so each chunk contributes only
 * the part past the text already rebuilt.
 */
export function documentTextFromChunks(chunks: DocumentChunk[]): string {
  let text = '';
  for (const c of [...chunks].sort((a, b) => a.seq - b.seq)) {
    if (c.charEnd <= text.length) continue;
    text += c.text.slice(Math.max(0, text.length - c.charStart));
  }
  return text;
}

/**
 * Convert a UTF-16 offset into a code-point offset over the same text.
 *
 * Inputs: the text and a UTF-16 offset (clamped to the text). Output: the
 * number of code points before that offset. A surrogate pair counts once.
 */
export function codePointOffset(text: string, utf16: number): number {
  const end = Math.max(0, Math.min(utf16, text.length));
  let cp = 0;
  for (let i = 0; i < end; i++) {
    const code = text.charCodeAt(i);
    // A low surrogate that follows a high surrogate closes a pair counted
    // at its high half.
    const isLow = code >= 0xdc00 && code <= 0xdfff;
    const prev = i > 0 ? text.charCodeAt(i - 1) : 0;
    const followsHigh = prev >= 0xd800 && prev <= 0xdbff;
    if (!(isLow && followsHigh)) cp++;
  }
  return cp;
}

/**
 * Build a span from UTF-16 document offsets.
 *
 * Inputs: the document text, ids, offsets and how it was found. Output: a
 * CandidateSpan with both offset units. No side effects.
 */
export function spanAt(p: {
  docText: string;
  docId: string;
  chunkSeq: number;
  charStart: number;
  charEnd: number;
  exact: boolean;
  matched?: CandidateSpan['matched'];
}): CandidateSpan {
  return {
    docId: p.docId,
    chunkSeq: p.chunkSeq,
    charStart: p.charStart,
    charEnd: p.charEnd,
    cpStart: codePointOffset(p.docText, p.charStart),
    cpEnd: codePointOffset(p.docText, p.charEnd),
    exact: p.exact,
    ...(p.matched ? { matched: p.matched } : {}),
  };
}

/**
 * Find `needle` in `haystack`: exact first, then case-insensitive with any
 * run of whitespace matching any run (the grounding gate's normalization).
 *
 * Output: the UTF-16 [start, end) of the first match, or null.
 */
export function findQuote(haystack: string, needle: string): [number, number] | null {
  const trimmed = needle.trim();
  if (!trimmed) return null;
  const exact = haystack.indexOf(trimmed);
  if (exact !== -1) return [exact, exact + trimmed.length];
  const pattern = trimmed
    .split(/\s+/)
    .map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
    .join('\\s+');
  const m = new RegExp(pattern, 'iu').exec(haystack);
  return m ? [m.index, m.index + m[0].length] : null;
}

/** The payload strings worth quoting for each kind, most specific first. */
function quoteFields(c: SpanCandidate): Array<[NonNullable<CandidateSpan['matched']>, string]> {
  const out: Array<[NonNullable<CandidateSpan['matched']>, string]> = [];
  const take = (field: NonNullable<CandidateSpan['matched']>) => {
    const v = c.payload[field];
    if (typeof v === 'string' && v.trim()) out.push([field, v]);
  };
  if (c.kind === 'entity') take('name');
  else {
    take('clause');
    if (c.kind === 'fact') take('object');
  }
  return out;
}

/**
 * Locate one candidate in its document.
 *
 * Inputs: the document id, its chunks (empty for a document stored
 * without content) and the rebuilt text, and the candidate. Output: an
 * exact span when one of its quote fields is found — its own chunk first,
 * then the whole document (external submissions stage everything at
 * chunkSeq 0) — else the candidate's chunk as a locator (exact: false).
 */
export function locateCandidate(p: {
  docId: string;
  chunks: DocumentChunk[];
  docText: string;
  candidate: SpanCandidate;
}): CandidateSpan {
  const own = p.chunks.find((ch) => ch.seq === p.candidate.chunkSeq);
  for (const [field, quote] of quoteFields(p.candidate)) {
    if (own) {
      const hit = findQuote(own.text, quote);
      if (hit) {
        return spanAt({
          docText: p.docText,
          docId: p.docId,
          chunkSeq: own.seq,
          charStart: own.charStart + hit[0],
          charEnd: own.charStart + hit[1],
          exact: true,
          matched: field,
        });
      }
    }
    const anywhere = findQuote(p.docText, quote);
    if (anywhere) {
      const chunk = p.chunks.find((ch) => ch.charStart <= anywhere[0] && anywhere[1] <= ch.charEnd);
      return spanAt({
        docText: p.docText,
        docId: p.docId,
        chunkSeq: chunk?.seq ?? p.candidate.chunkSeq,
        charStart: anywhere[0],
        charEnd: anywhere[1],
        exact: true,
        matched: field,
      });
    }
  }
  return spanAt({
    docText: p.docText,
    docId: p.docId,
    chunkSeq: p.candidate.chunkSeq,
    charStart: own?.charStart ?? 0,
    charEnd: own?.charEnd ?? 0,
    exact: false,
  });
}
