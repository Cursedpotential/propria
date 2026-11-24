"""Read-only dedup PLAN for B2 (no deletes). Applies Matt's 2026-11-13 duplicate rules
(modules/Consignatio/docs/decisions/2026-11-13-packages-originals-dedup.md) to the catalog and writes JSON for the HTML report.
Byline: Claude Code · Opus 5.5 · 2026-11-13

Copy quality (Matt 2026-11-23, docs/planning/copy-quality-20261123/PROPOSAL.md §4): a duplicate set is byte-identical,
so quality cannot differ inside it. Each set carries its content's ``copy_quality`` and ``good_copy_sha1``; sets whose
content is scrambled, zero-filled or empty are flagged ``bad_content`` with ``twin_key`` (an indexed B2 copy of the
intact twin, shortest key first) and counted in the totals. The keeper rule and reclaim maths are unchanged.
DEDUP_OUT (default /home/ubuntu/cleanup-20261113) is where the run reads delete_keys.txt (optional when overridden) and
writes its outputs, so a new run never overwrites the 2026-11-13 plan. Claude Code · Opus 5.5 · 2026-11-24"""
import json, os, subprocess, duckdb, yaml

conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True).stdout)["b2"]
OUT = os.environ.get("DEDUP_OUT", "/home/ubuntu/cleanup-20261113")
os.makedirs(OUT, exist_ok=True)
con = duckdb.connect(f"{OUT}/dedup.duckdb")  # not /tmp: /tmp on ovh-files is RAM
con.execute(f"SET memory_limit='4GB'; SET threads=4; SET temp_directory='{OUT}/duck_tmp'; INSTALL delta; LOAD delta;")
con.execute(f"""CREATE OR REPLACE SECRET b2 (TYPE s3, KEY_ID '{conf["account"]}', SECRET '{conf["key"]}',
  ENDPOINT 's3.us-west-004.backblazeb2.com', REGION 'us-west-004', URL_STYLE 'path')""")
con.execute("""CREATE OR REPLACE TABLE f AS SELECT key, size, sha1, media_type, modtime, original_location,
  copy_quality, good_copy_sha1
  FROM delta_scan('s3://salem-data/propria/unity/files') WHERE provider='b2' AND bucket='salem-data'""")
# The excluded qualities come from the one registry (Matt 2026-11-24 08:27 "Don't hard code"): COPY_QUALITY_REGISTRY_FILE,
# else this checkout's modules/Probata/probata/registry/copy_quality.yaml. NULL (unchecked) is never flagged.
_REG = os.environ.get("COPY_QUALITY_REGISTRY_FILE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Probata", "probata", "registry", "copy_quality.yaml")
_EXCLUDED = yaml.safe_load(open(_REG, encoding="utf-8"))["copy_quality"]["excluded"]
BAD = "(" + ", ".join("'" + q.replace("'", "''") + "'" for q in _EXCLUDED) + ")"
# drop what is already gone: tonight's software deletes, and Takeout zips (handled by the Takeout move)
gone_file = f"{OUT}/delete_keys.txt"
gone = ([l.rstrip("\n") for l in open(gone_file, encoding="utf-8") if l.strip()]
        if os.path.exists(gone_file) or "DEDUP_OUT" not in os.environ else [])
con.execute("CREATE OR REPLACE TABLE gone AS SELECT unnest(?::VARCHAR[]) AS key", [gone])
con.execute("DELETE FROM f WHERE key IN (SELECT key FROM gone) OR regexp_matches(lower(key), '(^|/)takeout-[^/]*[.](zip|tgz)$')")
con.execute(r"""CREATE OR REPLACE TABLE c AS SELECT *,
  try_strptime(substr(modtime,1,19), '%Y-%m-%dT%H:%M:%S') AS mt,
  array_to_string(list_slice(string_split(key,'/'),1,3),'/') AS origin,
  lower(coalesce(nullif(regexp_extract(key,'[.]([^./]+)$',1),''),'(none)')) AS ext
  FROM f WHERE sha1 IS NOT NULL AND size > 0""")
con.execute("""CREATE OR REPLACE TABLE dup AS SELECT * FROM c WHERE (sha1,size) IN
  (SELECT sha1,size FROM c GROUP BY 1,2 HAVING count(*)>1)""")
# keeper per Matt's rule: valid date (>=1990, so 1970 is ignored), oldest wins; ties: richest metadata, then shortest key
con.execute("""CREATE OR REPLACE TABLE ranked AS SELECT *,
  (mt IS NOT NULL AND year(mt) >= 1990) AS date_ok,
  (original_location IS NOT NULL)::INT + (media_type IS NOT NULL)::INT AS meta,
  row_number() OVER (PARTITION BY sha1,size ORDER BY (mt IS NOT NULL AND year(mt)>=1990) DESC, mt ASC,
     (original_location IS NOT NULL)::INT + (media_type IS NOT NULL)::INT DESC, length(key), key) AS rnk,
  count(*) OVER (PARTITION BY sha1,size) AS n,
  count(DISTINCT origin) OVER (PARTITION BY sha1,size) AS origins
  FROM dup""")
con.execute("""CREATE OR REPLACE TABLE sets0 AS SELECT sha1, size, any_value(n) n, any_value(origins) origins,
  max(CASE WHEN rnk=1 THEN key END) keeper, max(CASE WHEN rnk=1 THEN mt END) keeper_date,
  max(CASE WHEN rnk=1 THEN date_ok::INT END) keeper_date_ok, any_value(ext) ext,
  (any_value(n)-1)*size reclaim, any_value(copy_quality) content_quality, any_value(good_copy_sha1) good_copy_sha1
  FROM ranked GROUP BY 1,2""")
# point a bad set to its intact twin: an indexed B2 copy of good_copy_sha1 that is not bad itself
con.execute(f"""CREATE OR REPLACE TABLE sets AS
  WITH tk AS (SELECT sha1, arg_min(key, lpad(length(key)::VARCHAR, 5, '0') || key) twin_key FROM f
              WHERE sha1 IN (SELECT good_copy_sha1 FROM sets0) AND coalesce(copy_quality NOT IN {BAD}, true)
              GROUP BY sha1)
  SELECT s.*, coalesce(s.content_quality IN {BAD}, false) bad_content, tk.twin_key
  FROM sets0 s LEFT JOIN tk ON tk.sha1 = s.good_copy_sha1""")

def rows(sql):
    cur = con.execute(sql); cols = [d[0] for d in cur.description]
    return [dict(zip(cols, [v.isoformat() if hasattr(v, "isoformat") else v for v in r])) for r in cur.fetchall()]

out = {
  "totals": rows("""SELECT count(*) sets, sum(n) copies, sum(n-1) extra, sum(reclaim) reclaim_bytes,
     count(*) FILTER (WHERE origins>1) sets_multi_origin, sum(reclaim) FILTER (WHERE origins>1) reclaim_multi_origin,
     count(*) FILTER (WHERE origins=1) sets_same_origin, sum(reclaim) FILTER (WHERE origins=1) reclaim_same_origin,
     count(*) FILTER (WHERE keeper_date_ok=0) sets_no_valid_date,
     count(*) FILTER (WHERE keeper_date_ok=1 AND year(keeper_date)<2018) sets_pre2018,
     sum(reclaim) FILTER (WHERE keeper_date_ok=1 AND year(keeper_date)<2018) reclaim_pre2018,
     count(*) FILTER (WHERE bad_content) sets_bad_content, sum(reclaim) FILTER (WHERE bad_content) reclaim_bad_content,
     count(*) FILTER (WHERE bad_content AND twin_key IS NOT NULL) sets_bad_with_twin FROM sets""")[0],
  "bad_sets_by_quality": rows("""SELECT content_quality, count(*) sets, sum(n) copies, sum(n*size) bytes,
     count(twin_key) with_twin FROM sets WHERE bad_content GROUP BY 1 ORDER BY 1"""),
  "catalog_b2_rows": con.execute("SELECT count(*) FROM f").fetchone()[0],
  "by_origin": rows("""SELECT origin, count(*) copies, sum((rnk>1)::INT) would_remove, sum(CASE WHEN rnk>1 THEN size END) remove_bytes,
     sum((rnk=1)::INT) keepers FROM ranked GROUP BY 1 ORDER BY remove_bytes DESC NULLS LAST"""),
  "by_ext": rows("""SELECT ext, count(*) sets, sum(n-1) extra, sum(reclaim) reclaim FROM sets GROUP BY 1 ORDER BY reclaim DESC LIMIT 40"""),
  "by_year": rows("""SELECT CASE WHEN keeper_date_ok=0 THEN 'no valid date' ELSE year(keeper_date)::VARCHAR END yr,
     count(*) sets, sum(n-1) extra, sum(reclaim) reclaim FROM sets GROUP BY 1 ORDER BY 1"""),
  "by_copies": rows("SELECT least(n,10) n, count(*) sets, sum(reclaim) reclaim FROM sets GROUP BY 1 ORDER BY 1"),
  "origin_pairs": rows("""WITH k AS (SELECT sha1,size,origin FROM ranked WHERE rnk=1), r AS (SELECT sha1,size,origin FROM ranked WHERE rnk>1)
     SELECT k.origin keeper_origin, r.origin removed_origin, count(*) copies, sum(r.size) bytes FROM k JOIN r USING (sha1,size)
     GROUP BY 1,2 ORDER BY bytes DESC LIMIT 60"""),
}
top = rows("""SELECT sha1, size, n, origins, ext, keeper_date, keeper_date_ok, reclaim, content_quality, bad_content,
  good_copy_sha1, twin_key FROM sets ORDER BY reclaim DESC LIMIT 1500""")
ids = {(t["sha1"], t["size"]) for t in top}
con.execute("CREATE OR REPLACE TEMP TABLE topk AS SELECT sha1, size FROM sets ORDER BY reclaim DESC LIMIT 1500")
copies = rows("""SELECT r.sha1, r.size, r.key, r.origin, r.mt, r.date_ok, r.meta, r.rnk, r.original_location
  FROM ranked r JOIN topk USING (sha1,size) ORDER BY r.sha1, r.rnk""")
by = {}
for cp in copies:
    by.setdefault(cp["sha1"] + ":" + str(cp["size"]), []).append(
        {"key": cp["key"], "origin": cp["origin"], "date": cp["mt"], "date_ok": cp["date_ok"], "meta": cp["meta"],
         "keep": cp["rnk"] == 1, "orig": cp["original_location"]})
for t in top:
    t["copies"] = by.get(t["sha1"] + ":" + str(t["size"]), [])
out["top_sets"] = top
con.execute(f"""COPY (SELECT r.sha1,r.size,r.key,r.origin,r.mt,r.date_ok,r.meta,r.rnk,r.n,r.origins,s.content_quality,
  s.bad_content,s.good_copy_sha1,s.twin_key FROM ranked r JOIN sets s USING (sha1,size) ORDER BY r.sha1,r.size,r.rnk)
  TO '{OUT}/dedup_plan_all.parquet' (FORMAT parquet)""")
json.dump(out, open(f"{OUT}/dedup_plan.json", "w"), default=str)
print(json.dumps(out["totals"], default=str), out["catalog_b2_rows"])
