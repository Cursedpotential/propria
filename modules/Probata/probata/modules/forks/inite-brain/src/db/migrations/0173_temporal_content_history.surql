-- 0173: immutable application-knowledge state alongside independent SurrealKV system versions.
-- Baseline starts NOW; no pre-coverage state or actor discovery time is invented.
-- Events run in the source transaction: failed writes cannot leave committed history.
-- Current row authorization is intersected by the reader; historical data never restores revoked access.
DEFINE TABLE IF NOT EXISTS brain_temporal_meta SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS since ON brain_temporal_meta TYPE datetime;
UPSERT brain_temporal_meta:coverage SET since = since ?? time::now();
DEFINE TABLE IF NOT EXISTS brain_temporal_version SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS recordId ON brain_temporal_version TYPE record;
DEFINE FIELD IF NOT EXISTS tableName ON brain_temporal_version TYPE string;
DEFINE FIELD IF NOT EXISTS sequence ON brain_temporal_version TYPE int;
DEFINE FIELD IF NOT EXISTS knownAt ON brain_temporal_version TYPE datetime;
DEFINE FIELD IF NOT EXISTS snapshot ON brain_temporal_version TYPE object FLEXIBLE;
DEFINE INDEX IF NOT EXISTS temporal_record_sequence ON brain_temporal_version FIELDS recordId, sequence UNIQUE;
DEFINE INDEX IF NOT EXISTS temporal_known ON brain_temporal_version FIELDS knownAt, recordId, sequence;
LET $coverage = (SELECT VALUE since FROM ONLY brain_temporal_meta:coverage);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM knowledge_entity) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'knowledge_entity', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE knowledge_entity
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'knowledge_entity', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE knowledge_entity
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM knowledge_fact) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'knowledge_fact', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE knowledge_fact
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'knowledge_fact', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE knowledge_fact
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM knowledge_edge) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'knowledge_edge', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE knowledge_edge
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'knowledge_edge', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE knowledge_edge
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM episode_segment) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'episode_segment', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE episode_segment
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'episode_segment', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE episode_segment
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM episode) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'episode', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE episode
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'episode', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE episode
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM memory_episode) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'memory_episode', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE memory_episode
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'memory_episode', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE memory_episode
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM semantic_belief) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'semantic_belief', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE semantic_belief
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'semantic_belief', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE semantic_belief
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM strategy_memory) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'strategy_memory', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE strategy_memory
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'strategy_memory', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE strategy_memory
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM procedural_memory) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'procedural_memory', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE procedural_memory
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'procedural_memory', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE procedural_memory
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM community_node) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'community_node', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE community_node
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'community_node', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE community_node
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);

-- Capture only the baseline that is actually present at installation.
FOR $row IN (SELECT * FROM derived_representation) {
  IF array::len((SELECT id FROM brain_temporal_version WHERE recordId = $row.id LIMIT 1)) = 0 {
  CREATE brain_temporal_version SET recordId = $row.id, tableName = 'derived_representation', sequence = 0,
    knownAt = $coverage, snapshot = $row;
  };
};
DEFINE EVENT IF NOT EXISTS brain_temporal_capture ON TABLE derived_representation
WHEN $event IN ['CREATE', 'UPDATE'] THEN {
  LET $previous = (SELECT VALUE sequence FROM brain_temporal_version WHERE recordId = $after.id ORDER BY sequence DESC LIMIT 1);
  LET $next = IF array::len($previous) = 0 { 0 } ELSE { $previous[0] + 1 };
  CREATE brain_temporal_version SET recordId = $after.id, tableName = 'derived_representation', sequence = $next,
    knownAt = time::now(), snapshot = $after;
};
-- Honor physical erasure/forget rather than retaining a second invisible copy of deleted personal content.
DEFINE EVENT IF NOT EXISTS brain_temporal_erase ON TABLE derived_representation
WHEN $event = 'DELETE' THEN (DELETE brain_temporal_version WHERE recordId = $before.id);
