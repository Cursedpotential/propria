-- Admit the format IDs renamed on 2026-11-22 in the live handler signature ledger. NOT APPLIED: needs Matt's sign-off.
-- Byline: Claude Code · Opus 5.5 · 2026-11-22 (task fmtrename). Pattern: handler_imessage_html_20261011.sql.
-- Owner rulings: docs/OWNER-RULES.md 2026-11-21 01:08-01:19 and 2026-11-22 18:02 ("Rename the fucking shit").
-- Inputs: the context.handler_detected_format CHECK with the 18 formats handler_imessage_html_20261011.sql left.
-- Outputs: the same constraint plus smsbackuprestore_sms_xml, smsbackuprestore_calls_xml, document_pdf,
--          document_docx and document_txt. The retired IDs stay allowed, so every existing row still satisfies it;
--          no row is changed. Without this, the engine's handler recommendation insert
--          (engine/postgres/handler_selection_store.go) is refused for SMS, call log, PDF, DOCX and text sources.
-- Side effects: one transactional DDL change. Apply before deploying the renamed engine.
DO $migration$
DECLARE
    actual text[];
    expected text[] := ARRAY[
        'archive', 'binary', 'callsbackuprestore_xml', 'chatgpt_official_json',
        'claude_ai_export_json', 'csv', 'docx', 'facebook_messenger_html',
        'facebook_messenger_json', 'generic_html_document', 'imessage_html',
        'json', 'messages_transcript', 'ndjson', 'pdf',
        'smsbackuprestore_xml', 'text', 'xml'
    ];
BEGIN
    SELECT array_agg(DISTINCT match[1] ORDER BY match[1])
      INTO actual
      FROM pg_constraint c,
           regexp_matches(pg_get_constraintdef(c.oid), '''([^'']+)''::text', 'g') AS match
     WHERE c.conrelid = 'context.handler_detected_format'::regclass
       AND c.conname = 'handler_detected_format_format_id_check';

    IF 'smsbackuprestore_sms_xml' = ANY (actual) THEN
        RETURN;
    END IF;
    IF actual IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'handler format constraint drifted; observed: %', actual;
    END IF;

    ALTER TABLE context.handler_detected_format
        DROP CONSTRAINT handler_detected_format_format_id_check;
    ALTER TABLE context.handler_detected_format
        ADD CONSTRAINT handler_detected_format_format_id_check
        CHECK (format_id = ANY (ARRAY[
            'archive', 'binary', 'callsbackuprestore_xml', 'chatgpt_official_json',
            'claude_ai_export_json', 'csv', 'docx', 'document_docx', 'document_pdf',
            'document_txt', 'facebook_messenger_html', 'facebook_messenger_json',
            'generic_html_document', 'imessage_html', 'json', 'messages_transcript',
            'ndjson', 'pdf', 'smsbackuprestore_calls_xml', 'smsbackuprestore_sms_xml',
            'smsbackuprestore_xml', 'text', 'xml'
        ]));
END
$migration$;
