## Time and correction model

Track independently:

- Source-created time.
- Message time.
- Provider-accepted time.
- Delivery time.
- Display/read-receipt time.
- Reported event interval.
- Capture time.
- Export time.
- Ingestion time.
- Transformation time.
- Correction time.
- Review time.
- Valid-time interval.
- Known-from time.
- Walk-observed time.

Rules:

- Preserve the original expression.
- Preserve timezone and timezone basis.
- Preserve source order independently from chronological order.
- Represent approximate dates as intervals.
- Represent relative references as ordering constraints.
- Do not replace ranges with exact midpoints.
- Create successor revisions rather than overwriting.
- Mark dependent findings stale after corrections.
- Preserve withdrawal and deletion history without silently erasing the prior imported version.

