import { Injectable, Optional } from '@nestjs/common';
import { envFlagEnabled } from '../common/env-validation';
import { MentionViaDocumentService } from '../documents/mention-via-document.service';
import { assertDirectWritesOpen } from '../documents/review-hold';
import { IngestFactDto } from './dto/ingest-fact.dto';
import { IngestMentionDto } from './dto/ingest-mention.dto';
import { IngestLinkDto } from './dto/ingest-link.dto';
import { IngestResult } from './ingest-result';
import { FactIngestService } from './fact-ingest.service';
import { MentionIngestService } from './mention-ingest.service';
import { LinkIngestService } from './link-ingest.service';

// Re-exported for callers that import the result types from this module.
export type { IngestOutcome, IngestResult } from './ingest-result';

/**
 * Thin facade over the three ingest paths, each its own focused service:
 *  - {@link FactIngestService}    — typed direct ingest (`ingestFact`)
 *  - {@link MentionIngestService} — free-text → LLM extraction (`ingestMention`)
 *  - {@link LinkIngestService}    — edge / identity declaration (`ingestLink`)
 *
 * The shared per-fact write primitive lives in `FactResolverService`
 * (embed + policy + fn::resolve_fact + HyPE), entity resolution in
 * `EntityUpsertService`. This class only routes; it holds no logic of its own.
 */
@Injectable()
export class IngestService {
  // eslint-disable-next-line max-params -- Nest DI constructor; each param is an injection token
  constructor(
    private readonly factIngest: FactIngestService,
    private readonly mentionIngest: MentionIngestService,
    private readonly linkIngest: LinkIngestService,
    @Optional() private readonly mentionViaDocument?: MentionViaDocumentService,
  ) {}

  /**
   * Typed direct fact write. Refused (409 held_for_review) while
   * CANDIDATE_HOLD_FOR_REVIEW is on: it bypasses the candidate layer, so
   * the fact would reach the graph unreviewed (Propria B3; Claude Code ·
   * Opus 5.5 · 2026-11-16). The gate is here, in the facade, so the REST
   * route, the MCP record_fact tool, code-memory tools and the admin
   * scenarios are all closed by one check.
   */
  ingestFact(companyId: string, dto: IngestFactDto): Promise<IngestResult> {
    assertDirectWritesOpen('fact');
    return this.factIngest.ingestFact(companyId, dto);
  }

  /**
   * INGEST_MENTION_VIA_DOCUMENT: a mention goes through the document
   * pipeline — the same decision engine, and remembered at once with its
   * extraction read in the background. Decided HERE, for every caller (the
   * HTTP route, the source doors' conversation turns, the demo): deciding
   * it in the controller left every in-process caller on the direct path,
   * one synchronous extraction per turn.
   */
  ingestMention(companyId: string, dto: IngestMentionDto) {
    if (this.mentionViaDocument && envFlagEnabled(process.env.INGEST_MENTION_VIA_DOCUMENT)) {
      // Through the document pipeline the mention's candidates are held
      // like any document's, so this path stays open under the hold.
      return this.mentionViaDocument.ingest(companyId, dto);
    }
    // The direct mention path writes extracted facts straight to the graph.
    assertDirectWritesOpen('mention');
    return this.mentionIngest.ingestMention(companyId, dto);
  }

  /** Direct edge write; refused under the hold for the same reason as ingestFact. */
  ingestLink(companyId: string, dto: IngestLinkDto) {
    assertDirectWritesOpen('link');
    return this.linkIngest.ingestLink(companyId, dto);
  }
}
