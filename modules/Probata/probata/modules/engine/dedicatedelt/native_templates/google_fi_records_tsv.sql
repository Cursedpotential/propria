-- Carrier usage metadata, not message content. The pinned original remains the exact-byte anchor.
WITH source AS (
    SELECT row_number() OVER () AS record_ordinal, to_json(row_value)::JSON AS csv_row
    FROM read_csv('__PROPRIA_SOURCE_URL__', header=true, delim=chr(9), all_varchar=true,
        strict_mode=true, parallel=false) AS row_value
), restored AS (
    SELECT record_ordinal, to_json(map_from_entries(list_transform(json_keys(csv_row), lambda key:
        struct_pack(key:=key, value:=coalesce(json_extract_string(csv_row, '/' ||
            replace(replace(key,'~','~0'),'/','~1')), '')))))::JSON AS source_row
    FROM source
), checked AS (
    SELECT record_ordinal, CASE WHEN json_keys(source_row) = [
        'User phone number','Usage Type','Start Date/Time','End Date/Time','Direction','Directional Usage',
        'User country','Remote Country','Remote phone number','Equipment ID','Carrier','Network Carrier',
        'Network Carrier Start Date/Time','Is WiFi','Is Hosted Voice','Is Hangouts','Is Voicemail']
        THEN source_row ELSE error('Unexpected Google Fi Takeout header') END AS source_row
    FROM restored
), projected AS (
    SELECT *, source_row->>'/Start Date~1Time' AS raw_timestamp,
        source_row->>'/Usage Type' AS usage_type,
        source_row->>'/Direction' AS direction_as_recorded,
        try_strptime(regexp_replace(source_row->>'/Start Date~1Time', ' Z$', ' +00:00'),
            '%Y-%m-%d %H:%M:%S %z') AT TIME ZONE 'UTC' AS stamp,
        try_strptime(regexp_replace(source_row->>'/End Date~1Time', ' Z$', ' +00:00'),
            '%Y-%m-%d %H:%M:%S %z') AT TIME ZONE 'UTC' AS end_stamp
    FROM checked
)
SELECT source_row::VARCHAR AS stored_bytes,
    json_object('record_kind','object', 'event_type', CASE usage_type
        WHEN 'USAGE_TYPE_CALL' THEN 'call' WHEN 'USAGE_TYPE_RCS' THEN 'rcs_event'
        WHEN 'USAGE_TYPE_SMS' THEN 'text_event' WHEN 'USAGE_TYPE_TEXT' THEN 'text_event'
        WHEN 'USAGE_TYPE_MMS' THEN 'mms_event' ELSE 'unknown' END,
        'direction', CASE WHEN direction_as_recorded IN ('DIRECTION_INCOMING','DIRECTION_INBOUND') THEN 'inbound'
        WHEN direction_as_recorded IN ('DIRECTION_OUTGOING','DIRECTION_OUTBOUND') THEN 'outbound' ELSE 'unknown' END,
        'direction_as_recorded', direction_as_recorded,
        'raw_timestamp', raw_timestamp, 'occurred_at', CASE WHEN stamp IS NULL THEN error('Invalid Google Fi Takeout timestamp')
            ELSE strftime(stamp, '%Y-%m-%dT%H:%M:%SZ') END,
        'end_timestamp', CASE WHEN end_stamp IS NOT NULL THEN strftime(end_stamp, '%Y-%m-%dT%H:%M:%SZ') END,
        'time_precision','second', 'usage_type',usage_type, 'message_body_available',false,
        'owner_phone_as_recorded', source_row->>'/User phone number',
        'remote_phone_as_recorded', source_row->>'/Remote phone number')::VARCHAR AS native_fields,
    json_object('duckdb_template', 'google_fi_records_tsv', 'record_ordinal', record_ordinal,
        'source_row', source_row, 'stored_bytes_representation', 'duckdb_canonical_source_row_json',
        'source_byte_offsets_available', false)::VARCHAR AS native_metadata
FROM projected ORDER BY record_ordinal
