### D-11 — First vertical-slice source

**Status: RESOLVED**

Use two successive fixtures:

1. **Synthetic fixture first** to validate schema, retries, corrections, timeline behavior, graph updates, and boundary enforcement without exposing case data.
2. **Owner-approved, sanitized SMS/MMS XML export second** because the repository reports a mature SMS/MMS parser lane and this source exercises messages, participants, timestamps, attachments, delivery-related metadata, and calls.[^2]

Then prioritize:

1. iMessage HTML/TXT/PDF.
2. Facebook Messenger JSON.
3. Email export.
4. Co-parenting application export.
5. Counsel and court correspondence.
6. Documents and orders.
7. Owner-authorized location exports.

Known parser gaps include WhatsApp/text media archives, native `chat.db`, standalone call logs, and MMS binary handling when the preferred lane is unavailable.[^2]

