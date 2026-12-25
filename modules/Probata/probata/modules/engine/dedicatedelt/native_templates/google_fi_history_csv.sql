-- Portal history header supplies the source offset. No account number or text body is inferred.
WITH source AS (
    SELECT row_number() OVER () AS record_ordinal, to_json(row_value)::JSON AS csv_row
    FROM read_csv('__PROPRIA_SOURCE_URL__', header=true, delim=',', all_varchar=true,
        strict_mode=true, parallel=false) AS row_value
), restored AS (
    SELECT record_ordinal, to_json(map_from_entries(list_transform(json_keys(csv_row), lambda key:
        struct_pack(key:=key, value:=coalesce(json_extract_string(csv_row, '/' ||
            replace(replace(key,'~','~0'),'/','~1')), '')))))::JSON AS source_row
    FROM source
), headers AS (
    SELECT *, json_keys(source_row) AS names,
        regexp_extract(json_keys(source_row)[1], '^Date \(([+-][0-9]{2}:[0-9]{2})\)$',1) AS source_offset
    FROM restored
), checked AS (
    SELECT record_ordinal, names, source_offset,
        CASE WHEN len(names) = 7 AND source_offset <> ''
            AND names[2] = 'Time (' || source_offset || ')'
            AND names[3:7] = ['Phone #','Type','Duration','Rate','Cost']
            THEN source_row ELSE error('Google Fi history requires matching source offset headers') END AS source_row
    FROM headers
), projected AS (
    SELECT *, json_extract_string(source_row,'/' || names[1]) || ' ' ||
        json_extract_string(source_row,'/' || names[2]) AS raw_timestamp,
        source_row->>'/Type' AS usage_type
    FROM checked
), stamp_input AS (
    SELECT *, trim(replace(replace(raw_timestamp,chr(160),' '),chr(8239),' ')) || ' ' || source_offset AS stamp_text,
        lower(trim(usage_type)) AS normalized_usage
    FROM projected
), parsed AS (
    SELECT *, coalesce(try_strptime(stamp_text,'%b %d, %Y %I:%M %p %z'),
        try_strptime(stamp_text,'%B %d, %Y %I:%M %p %z')) AT TIME ZONE 'UTC' AS stamp
    FROM stamp_input
)
SELECT source_row::VARCHAR AS stored_bytes,
    json_object('record_kind','object', 'event_type', CASE
        WHEN normalized_usage IN ('incoming call','received call','outgoing call','placed call') THEN 'call'
        WHEN normalized_usage = 'missed call' THEN 'missed_call'
        WHEN normalized_usage IN ('received text','incoming text','sent text','outgoing text') THEN 'text_event'
        ELSE 'unknown' END,
        'direction', CASE
        WHEN normalized_usage IN ('incoming call','received call','missed call','received text','incoming text') THEN 'inbound'
        WHEN normalized_usage IN ('outgoing call','placed call','sent text','outgoing text') THEN 'outbound'
        ELSE 'unknown' END,
        'raw_timestamp',raw_timestamp, 'occurred_at', CASE WHEN stamp IS NULL THEN error('Invalid Google Fi history timestamp')
            ELSE strftime(stamp,'%Y-%m-%dT%H:%M:%SZ') END,
        'time_precision','minute', 'source_offset',source_offset,'usage_type',usage_type,'message_body_available',false,
        'remote_phone_as_recorded',source_row->>'/Phone #')::VARCHAR AS native_fields,
    json_object('duckdb_template', 'google_fi_history_csv', 'record_ordinal', record_ordinal,
        'source_row', source_row, 'stored_bytes_representation', 'duckdb_canonical_source_row_json',
        'source_byte_offsets_available', false)::VARCHAR AS native_metadata
FROM parsed ORDER BY record_ordinal
