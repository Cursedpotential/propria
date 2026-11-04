BEGIN READ ONLY;
SELECT current_database() AS database, conname,
       strpos(pg_get_constraintdef(oid), 'chatgpt_official_json') > 0 AS chatgpt_present,
       strpos(pg_get_constraintdef(oid), 'facebook_messenger_json') > 0 AS facebook_preserved,
       strpos(pg_get_constraintdef(oid), 'claude_ai_export_json') > 0 AS claude_already_present,
       pg_get_constraintdef(oid) LIKE 'CHECK (%' AS patchable_check
FROM pg_constraint
WHERE conrelid='context.handler_detected_format'::regclass
AND conname='handler_detected_format_format_id_check';
WITH current_function AS (
  SELECT pg_get_functiondef('context.guard_raw_generation_transition()'::regprocedure) AS definition
)
SELECT strpos(definition, 'claude_ai_export_json_v1') > 0 AS claude_already_present,
       regexp_replace(definition,
         'WHEN[[:space:]]+''chatgpt_official_json''[[:space:]]+THEN[[:space:]]+''chatgpt_json_array_v1''',
         'WHEN ''chatgpt_official_json'' THEN ''chatgpt_json_array_v1'' WHEN ''claude_ai_export_json'' THEN ''claude_ai_export_json_v1''')
       IS DISTINCT FROM definition AS patchable_template_seam
FROM current_function;
ROLLBACK;