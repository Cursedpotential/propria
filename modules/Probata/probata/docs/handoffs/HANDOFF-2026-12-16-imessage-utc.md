# SMS native timestamp review

- DEAD — Applying the previous end date to this confirmed line.
- PIVOTED — Process can revisit existing iMessage RAW after time or attribution review.
- RULINGS — See the Platform API specification section 5 and Engram conv_urhNSGPnMSrbzoXegD9jW.
- UNCOMMITTED — Other checkout edits remain separate.
- BLOCKED ON OWNER — None for this review.

## Objective and evidence

TASK-21. Platform API and worker deployed at fc57ac88d after f2b18d206. Both completed Process runs confirmed UTC on existing RAW. The owner confirmed the dated association across all dates. PUT phone-confirmations retained the old statement and added the owner's confirmation. Process projected 148 additional messages (51 received and 97 sent). All 49,384 iMessages normalized with date_raw matching raw_timestamp. Nine call records remain in RAW. Workbench showed both conversation counts and rendered Eastern timestamps past the former cutoff. No ZIP reimport or source moves. Temporary compressed swap removed after build. LiteLLM restarted under memory pressure and recovered.

## Resumption

No remaining messages from these two imports await normalization. Separate media and consolidation work remains outside this review. Check build memory before the next Workbench deployment.
