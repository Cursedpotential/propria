-- si.si_catalog_current: fast Superindex tree and search (owner order 2026-11-04: "make sure it gets done").
--
-- Why: the Superindex service read si.si_superindex_source_current through DuckDB's PostgreSQL connector and
-- filtered with starts_with() afterwards, so every tree click or search pulled the whole current listing
-- (2.45M rows) across: 23-25 s per request. The database collation is not C, so a plain key range is not a
-- prefix match ('consignatio/a' < 'consignatio0' is false). This object stores the key in byte order (C), so
-- prefix ranges and ordering match the service's (DuckDB's) byte-order results exactly.
--
-- Verified 2026-11-04 against the old view: identical output for the bucket root, consignatio/,
-- consignatio/vault/v1/ and a deep folder; see the receipt in docs/planning/container-studio-20261104/PLAN.html.
--
-- Refresh contract: after every inventory load (bucket_objects_load.py calls it once the load commits),
-- SELECT si.si_refresh_catalog_current();  Concurrent refresh keeps readers working.
-- Owner of the objects: postgres. Readers: metabase_ro (Superindex), cb_agent.

CREATE MATERIALIZED VIEW IF NOT EXISTS si.si_catalog_current AS
  SELECT provider, bucket, key COLLATE "C" AS key, size, modtime
  FROM si.si_superindex_source_current;

CREATE UNIQUE INDEX IF NOT EXISTS si_catalog_current_key ON si.si_catalog_current (bucket, key, provider);
CREATE INDEX IF NOT EXISTS si_catalog_current_trgm
  ON si.si_catalog_current USING gin (lower(key COLLATE "default") gin_trgm_ops);

GRANT SELECT ON si.si_catalog_current TO metabase_ro;
GRANT ALL ON si.si_catalog_current TO cb_agent;
COMMENT ON MATERIALIZED VIEW si.si_catalog_current IS
  'Current listing (provider, bucket, key in byte order, size, modtime) for fast Superindex tree and search. '
  'Owner order 2026-11-04. Refresh after each inventory refresh: SELECT si.si_refresh_catalog_current();';

CREATE OR REPLACE FUNCTION si.si_refresh_catalog_current() RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
BEGIN
  REFRESH MATERIALIZED VIEW CONCURRENTLY si.si_catalog_current;
END $$;
REVOKE ALL ON FUNCTION si.si_refresh_catalog_current() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION si.si_refresh_catalog_current() TO cb_agent, metabase_ro;

-- One folder level of a bucket, in byte order, without reading every key below it.
-- Inputs: bucket, folder prefix ('' or ending in '/'), keyset cursor (last segment seen, '' for the first
-- page), page size. Output: (seg, has_children, size, modified); size and modified are those of the file
-- named exactly prefix||seg (NULL when the segment is only a folder). Effects: read only.
-- It walks the key index and jumps over each child's keys, so a folder with 833k keys below it costs one
-- or two index probes per child, not 833k rows. Segment order differs from key order when one segment is
-- another's prefix followed by a byte below '/' (e.g. 'a b' and 'a'), so the walk visits every child and
-- the page is cut after sorting, which keeps the cursor exact.
CREATE OR REPLACE FUNCTION si.si_catalog_children(p_bucket text, p_prefix text, p_after text, p_limit int)
RETURNS TABLE (seg text, has_children boolean, size bigint, modified text)
LANGUAGE plpgsql STABLE SET search_path = pg_catalog AS $$
DECLARE
  pre text COLLATE "C" := p_prefix;
  hi  text COLLATE "C" := CASE WHEN p_prefix = '' THEN NULL ELSE left(p_prefix, -1) || '0' END;
  n   int := length(p_prefix);
  k   text COLLATE "C";
  s   text COLLATE "C";
  c1  text COLLATE "C";
  c2  text COLLATE "C";
  segs text[] := '{}';
BEGIN
  IF p_prefix <> '' AND right(p_prefix, 1) <> '/' THEN
    RAISE EXCEPTION 'prefix must be empty or end with /';
  END IF;
  SELECT m.key INTO k FROM si.si_catalog_current m
   WHERE m.bucket = p_bucket AND m.key >= pre AND (hi IS NULL OR m.key < hi)
   ORDER BY m.key LIMIT 1;
  WHILE k IS NOT NULL LOOP
    s := split_part(substr(k, n + 1), '/', 1);
    IF s = '' THEN
      SELECT m.key INTO k FROM si.si_catalog_current m
       WHERE m.bucket = p_bucket AND m.key > k AND (hi IS NULL OR m.key < hi) ORDER BY m.key LIMIT 1;
      CONTINUE;
    END IF;
    segs := segs || s::text;
    -- Next key that is not in this child: either between this key and the child's '/' range
    -- (a sibling that extends this name with a byte below '/'), or past the child's '/' range.
    SELECT m.key INTO c1 FROM si.si_catalog_current m
     WHERE m.bucket = p_bucket AND m.key > k AND m.key < (pre || s || '/') ORDER BY m.key LIMIT 1;
    SELECT m.key INTO c2 FROM si.si_catalog_current m
     WHERE m.bucket = p_bucket AND m.key >= (pre || s || '0') AND (hi IS NULL OR m.key < hi)
     ORDER BY m.key LIMIT 1;
    k := least(c1, c2);
  END LOOP;
  RETURN QUERY
    SELECT x.s::text,
           EXISTS (SELECT 1 FROM si.si_catalog_current d
                    WHERE d.bucket = p_bucket AND d.key >= (pre || x.s || '/') AND d.key < (pre || x.s || '0')),
           f.size::bigint,
           f.modtime::text
      FROM (SELECT DISTINCT u COLLATE "C" AS s FROM unnest(segs) AS u) x
      LEFT JOIN si.si_catalog_current f ON f.bucket = p_bucket AND f.key = (pre || x.s)
     WHERE x.s > (p_after COLLATE "C")
     ORDER BY x.s
     LIMIT p_limit;
END $$;
GRANT EXECUTE ON FUNCTION si.si_catalog_children(text, text, text, int) TO metabase_ro, cb_agent;
