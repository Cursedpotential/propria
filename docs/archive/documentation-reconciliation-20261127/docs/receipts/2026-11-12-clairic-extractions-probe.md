# Clairic extractions API: first probe

> _Byline: Claude Code · Opus 5.5 · 2026-11-12. Orchestrator session. Synthetic text only; no corpus data was used. The real-data run belongs on the devbox._

## Endpoint and request shape (worked out from the API's 400 errors)

- `POST https://openrouter.ai/api/alpha/extractions`, with header `Authorization: Bearer $OPENROUTER_API_KEY`.
- The body:

  ```json
  {"model": "cloudflare/clairic",
   "state": "<plain string>",
   "fields": {"<name>": {"type": "text|number|date|list", "items": "text|number|date (list only)", "instructions": "..."}}}
  ```

- `state` must be a string; the API refuses an object. The schema key is `fields`, not `schema`. A list field needs `items`, set to one of `text`, `number` or `date`.
- The LiteLLM route `D-P/clairic` goes to chat/completions, so it can't reach this API. For now Clairic is called on OpenRouter directly. A LiteLLM pass-through is the same open item as the decisions endpoint.

## Result (one call; served as model `cloudflare/clairic-20261029` by provider Cloudflare)

- **Time and cost:** 354 ms. 660 input tokens, of which 63 are text and 471 are schema. 0 output tokens, 3 passes, cost $0.000066.
- **Per field:**

  | Field | Value | Confidence | p_null |
  |---|---|---:|---:|
  | event_date | 2024-03-03 (correct) | 0.9995 | 0.00002 |
  | pickup_day | "Friday", span [69,75] (correct) | 0.99999 | 0.002 |
  | amount_owed | 240 (correct) | 0.9999 | 0.000005 |
  | people | ["Dana","Sam"], with 3 spans (correct) | 0.994 | n/a |
  | agreement_signed ("the custody schedule we signed in January") | 2024-01-01 | 0.52 | 0.03 |
  | missing (the judge's name, which isn't in the text) | null | n/a | 0.9997 |

- **What this shows:**
  - Exact values with character spans, which gives citations back to the text.
  - A calibrated null for fields that aren't there.
  - Low confidence on an inferred date: it filled "January" as the 1st, at 0.52.

## Next step (approved: "test Clairic")

- **Where:** the devbox, on real turns, next to the decision-model test.
- **Fields:** the Tier-2 detail fields from `SPLIT-EXTRACTION-DESIGN.md`: event date and time, people, places, amounts, and the created-work title, kind and date.
- **Scoring:** against Opus reference labels.
- **Watch:**
  - the per-call cost at our turn volume;
  - accuracy when `p_null` is high;
  - confidence on dates that are inferred rather than stated.
