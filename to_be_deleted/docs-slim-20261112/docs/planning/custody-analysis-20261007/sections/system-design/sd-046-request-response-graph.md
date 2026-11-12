### Request-response graph

**Nodes:** requests, questions, proposals, notices, deadlines, acknowledgments, substantive responses, partial responses, counterproposals, refusals, resolutions, response obligations.

**Edges:**

```text
message_contains_request
request_directed_to
requests_action
requests_information
proposes_time
proposes_location
response_due_under
acknowledged_by
answered_by
partially_answered_by
countered_by
refused_by
resolved_by
superseded_by
remained_unresolved_at
```

Response classifications:

- No response expected.
- Acknowledged.
- Substantively answered.
- Partially answered.
- Counterproposal.
- Express refusal.
- Technically unavailable.
- Legally restricted.
- Located on another channel.
- Response not located because imports are incomplete.
- Unanswered in available context.
- Repeatedly unanswered under a defined comparison rule.

“Ignored” is a reviewed pattern hypothesis, not a primitive message status.

