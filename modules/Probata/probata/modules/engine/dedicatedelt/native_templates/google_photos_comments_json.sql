-- Photo content owner is not the commenter. Neither sender nor recipient is asserted.
WITH source AS (
    SELECT content::JSON AS document FROM read_text('__PROPRIA_SOURCE_URL__')
), records AS (
    SELECT try_cast(entry.key AS BIGINT) + 1 AS record_ordinal, json(entry.value) AS source_row
    FROM source, json_each(CASE WHEN json_type(document) = 'OBJECT'
        AND json_keys(document) = ['sharedAlbumComments'] AND json_type(document->'sharedAlbumComments') = 'ARRAY'
        THEN document->'sharedAlbumComments' ELSE error('Unexpected Google Photos comment export envelope') END) AS entry
), projected AS (
    SELECT *, source_row->>'$.contentUrl' AS content_url,
        source_row->>'$.creationTime.timestamp' AS raw_timestamp,
        CASE WHEN json_type(source_row->'text') = 'VARCHAR' THEN source_row->>'$.text' ELSE '' END AS body,
        CASE WHEN json_type(source_row->'liked') = 'BOOLEAN' THEN try_cast(source_row->>'$.liked' AS BOOLEAN) END AS liked
    FROM records
), checked AS (
    SELECT *, CASE WHEN json_type(source_row) <> 'OBJECT' OR
        coalesce(json_type(source_row->'contentUrl'),'NULL') <> 'VARCHAR' OR coalesce(content_url,'') = ''
        OR coalesce(json_type(source_row->'creationTime'->'timestamp'),'NULL') <> 'VARCHAR'
        OR try_cast(raw_timestamp AS BIGINT) IS NULL OR NOT regexp_full_match(raw_timestamp,'[+-]?[0-9]+')
        OR (coalesce(body,'') = '' AND liked IS NULL)
        THEN error('Malformed Google Photos interaction') ELSE try_cast(raw_timestamp AS BIGINT) END AS seconds
    FROM projected
)
SELECT source_row::VARCHAR AS stored_bytes,
    json_merge_patch(json_object('record_kind',CASE WHEN body <> '' THEN 'message' ELSE 'object' END,
        'event_type',CASE WHEN body <> '' THEN 'comment' ELSE 'reaction' END,'body',coalesce(body,''),
        'content_url',content_url,'raw_timestamp',raw_timestamp,
        'occurred_at',strftime(to_timestamp(seconds) AT TIME ZONE 'UTC','%Y-%m-%dT%H:%M:%SZ'),
        'identity_resolution','unresolved_missing_author_and_recipients','direction','unknown'),
        CASE WHEN json_type(source_row->'contentOwnerName')='VARCHAR'
            THEN json_object('content_owner_name',source_row->>'$.contentOwnerName') ELSE json_object() END,
        CASE WHEN liked IS NOT NULL THEN json_object('liked',liked) ELSE json_object() END)::VARCHAR AS native_fields,
    json_object('duckdb_template', 'google_photos_comments_json', 'record_ordinal', record_ordinal,
        'source_row', source_row, 'stored_bytes_representation', 'duckdb_canonical_source_row_json',
        'source_byte_offsets_available', false)::VARCHAR AS native_metadata
FROM checked ORDER BY record_ordinal
