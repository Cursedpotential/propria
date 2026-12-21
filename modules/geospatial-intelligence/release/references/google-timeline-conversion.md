# Google Timeline conversion

Use `timeline_extract` on the original text of a Google on-device export. Pass a stable source locator and bind the text through Code Mode variables so the model can reuse the exact request text between pages.

```python
page=geo.timeline_extract(content=vars.export_text,source_locator=vars.source_locator,family="points",offset=0,limit=25)
page
```

The response includes a SHA-256 for the UTF-8 bytes received, a source ID, counts by family and outcome, and one page of occurrences. Preserve the original file separately as the byte authority. Text transcoding or JSON reserialization creates a different byte stream. Keep the same text and locator when following `next_offset`.

| Family | Content |
| --- | --- |
| `segments` | One source occurrence per recognized Google segment slot, including invalid segments. |
| `children` | Typed visits, activities, paths and provider timeline memories. |
| `points` | Original path point order, parsed longitude and latitude, source time, and parent occurrence identity. |
| `signals` | Provider signals inventoried separately from normalized events. |
| `profiles` | Provider profile metadata. |
| `other` | Unrecognized fields and unsupported input shapes. |

Each occurrence carries a JSON Pointer, original ordinal, outcome and reasons. The point time contains the signed epoch nanoseconds as a decimal string, the source offset and the number of supplied fractional digits. Points with equal clocks keep distinct source positions. Provider candidates and probabilities stay on the provider record.

For full-file processing use the operator's file-based Timeline CLI, which uses the same parser and writes a verified NDJSON ledger. Join a ledger in DuckDB by source ID and pointer, preserve the integer nanosecond value separately from display timestamps, and compare family and outcome totals with the manifest. Preserve all rejected, unsupported and repeated sink rows before deriving an accepted-only view. Group clock bins independently of elapsed time.

Bounds for paths can be derived from their valid point times while retaining the original parent segment times. When calculating sampled coverage, report the selected gap threshold, path grouping and interval union. A long unobserved gap stays visible in the result.
