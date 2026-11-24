"""Analysis graph names read by the Workbench Timeline and Claims: the one place to change them.

Source: graph plan 05 (docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/
05-graph-adviser-rev.md) §1.4 knowledge envelope, §1.5 edges, §1.7 timeline, and corrected queries (a) and (c);
Codex's Phase 4 contract (draft, not applied on 2026-11-22) keeps these table and field names and adds the reader pins
on ``anchors.*`` and ``context_anchors.*``. The query builders in ``app.service.analysis_timeline_query`` take every identifier from
here; request values are never put in the SQL text, they are always bound.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (MVP Phase 6, timeline-20261122).
"""

from __future__ import annotations

# Explicit target: the Analysis home, never a USE inherited from a connection default.
NAMESPACE = "analysis"
DATABASE = "main"

# Node tables (05 §1.4, §1.7)
EVENT = "event"
CLAIM = "claim"
EVENT_RECONCILIATION = "event_reconciliation"
TIMELINE_ENTRY = "timeline_entry"

# Edge tables (05 §1.5)
DESCRIBES = "describes"  # claim | recollection -> event
SAID_BY = "said_by"  # claim | ... -> person | identifier
MENTIONS = "mentions"  # claim | recollection | ... -> person | identifier
CONTRADICTS = "contradicts_candidate"
PARTICIPATED_IN = "participated_in"  # person | identifier -> event
OCCURRED_BEFORE = "occurred_before"  # earlier event -> later event
SAME_EVENT_AS = "same_event_as"  # event -> event, projection of an applied reconciliation
LANE_MISMATCH = "lane_mismatch"  # timeline_entry -> timeline_entry

# Tables the route needs before it can say "no rows" rather than "not applied".
REQUIRED_TABLES = {
    "events": (EVENT, DESCRIBES, SAID_BY, MENTIONS, CONTRADICTS, PARTICIPATED_IN, OCCURRED_BEFORE,
               SAME_EVENT_AS, EVENT_RECONCILIATION),
    "claims": (CLAIM, SAID_BY, DESCRIBES, MENTIONS, CONTRADICTS),
    "places": (TIMELINE_ENTRY, LANE_MISMATCH),
}

# Knowledge envelope fields shared by event and claim (05 §1.4)
CONTAINER_ID = "container_id"
PACKAGE_ID = "package_id"
ANCHORS = "anchors"
CONTEXT_ANCHORS = "context_anchors"
OCCURRED = "occurred"  # time_bound: start, end, precision, stated_words, relative_anchor, tz_*, basis
OCCURRED_STATED = "occurred_stated"
OCCURRED_START = "occurred_start"  # VALUE occurred.start; index *_occurred
OCCURRED_END = "occurred_end"  # exclusive: [start, end); "in March" = Mar 1 .. Apr 1 (confirm with Phase 5's writer)
SAID_AT = "said_at"  # statement time; never places or orders an item on the event-time axis
DISCOVERED_AT = "discovered_at"
REVIEW_STATE = "review_state"  # 'candidate' | 'source_checked' | 'reviewed' | 'rejected'
RELEVANCE = "relevance"
KEPT = "kept"  # record<review_decision>
STAGE = "stage"
UNCERTAINTIES = "uncertainties"
UNRESOLVED_TIME = "unresolved_time"

REVIEW_STATES = ("candidate", "source_checked", "reviewed", "rejected")

# event payload (03 §3e table row; 05 query (a))
EVENT_DESCRIPTION = "description"
EVENT_RESOLUTION = "resolution_state"  # 'candidate' | 'reviewed_identity' | 'unresolved'
EVENT_DISPUTED = "disputed_attributes"
EVENT_CHRONOLOGY = "chronology"

# claim payload (05 §1.4)
CLAIM_FIELDS = (
    "statement_kind", "kind_label", "quote", "proposition", "stance", "hedge", "knowledge_basis",
    "factual_status", "attribution_note",
)
# Edge fields
EDGE_STATUS = "status"  # said_by / describes / participated_in: 'proposed' | 'reviewed' | 'rejected'
SPEAKER_ROLE = "speaker_role"
PARTICIPANT_ROLE = "role"
EDGE_BASIS = "basis"
EDGE_REASON = "reason"
SOURCE_SPAN_REFS = "source_span_refs"  # scoped revision references, kept as stored
RECONCILIATION_CANDIDATE = "candidate"
RECONCILIATION_COMPARED = "compared_event_refs"
RECONCILIATION_FIELDS = ("proposed_resolution", "rationale")
RECONCILIATION_RESOLUTION = "proposed_resolution"
RECONCILIATION_DECISION = "application_decision"
RECONCILIATION_INPUTS = "input_revision_refs"
SAME_EVENT_RECONCILIATION = "reconciliation"

# timeline_entry (05 §1.7): one believed or literal place entry; `basis` is the record the entry rests on
ENTRY_SUBJECT = "subject"  # record<person>
ENTRY_LANE = "lane"  # 'believed' | 'literal'
ENTRY_BASIS = "basis"
ENTRY_START = "start"
ENTRY_END = "end"
ENTRY_WHEN_STATED = "when_stated"
ENTRY_FIELDS = ("place_name", "address", "location", "place", "review_state", "chronology", "discovered_at")
ENTRY_LANES = ("believed", "literal")
PERSON = "person"
PERSON_NAME = "name"  # person.name, the full name (05 §1.1); an identifier has none and stays an identifier

# Reader pins on anchors.* and context_anchors.* (Codex Phase 4 draft, 2026-11-22). `generation` is the existing 05
# field and maps to the reader's generation_id; `conversation` and `turn` stay native chat ids, `conversation_id` is
# the reader coordinate.
PIN_UNIT = "unit_id"
PIN_OCCURRENCE = "occurrence_id"
PIN_VERSION = "version_id"
PIN_GENERATION = "generation"
PIN_ORDINAL = "ordinal"
PIN_CONVERSATION = "conversation_id"
READER_PINS = (PIN_UNIT, PIN_OCCURRENCE, PIN_VERSION, PIN_GENERATION, PIN_ORDINAL)
CONVERSATION_FIELDS = (
    f"{CONTEXT_ANCHORS}.*.conversation",  # native chat id; *_context_conv index
    f"{CONTEXT_ANCHORS}.*.{PIN_CONVERSATION}",
    f"{ANCHORS}.*.{PIN_CONVERSATION}",
)

# Projections, built only from the names above
EVENT_COLUMNS = (
    "id", EVENT_DESCRIPTION, OCCURRED, OCCURRED_STATED, OCCURRED_START, OCCURRED_END, EVENT_RESOLUTION, EVENT_DISPUTED,
    EVENT_CHRONOLOGY, REVIEW_STATE, KEPT, RELEVANCE, STAGE, UNCERTAINTIES, UNRESOLVED_TIME, SAID_AT, DISCOVERED_AT,
    ANCHORS, CONTEXT_ANCHORS, CONTAINER_ID, PACKAGE_ID,
)
ACCOUNT_COLUMNS = (
    "id", "statement_kind", "kind_label", "quote", "proposition", "stance", "hedge", "knowledge_basis", SAID_AT,
    DISCOVERED_AT, OCCURRED, OCCURRED_STATED, REVIEW_STATE, KEPT, ANCHORS, CONTEXT_ANCHORS,
)
CLAIM_COLUMNS = (
    "id", *CLAIM_FIELDS, OCCURRED, OCCURRED_STATED, OCCURRED_START, OCCURRED_END, SAID_AT, DISCOVERED_AT, REVIEW_STATE,
    RELEVANCE, KEPT, STAGE, UNCERTAINTIES, UNRESOLVED_TIME, ANCHORS, CONTEXT_ANCHORS, CONTAINER_ID, PACKAGE_ID,
)
RECONCILIATION_COLUMNS = ("id", *RECONCILIATION_FIELDS)
ENTRY_COLUMNS = ("id", ENTRY_LANE, ENTRY_START, ENTRY_END, ENTRY_WHEN_STATED, ENTRY_BASIS, *ENTRY_FIELDS)
