"""Copy quality for casevault.index.files: which copies are scrambled, zero-filled or empty, keyed by content.

Owner 2026-11-23 17:53 EST: "when you pull all the things, you should be able to pull the good copies versus the shit
copies, and you should get not the fucking scrambled fucking copies"; 17:54: the scrambled copy folder "is like the one
fucking actually accurate goddamn fucking folder"; hidden B2 versions are not a signal. Proposal approved 2026-11-23
("Yes, as proposed"): docs/planning/copy-quality-20261123/PROPOSAL.md.

Columns added to every files row (all providers):
  copy_quality    'empty' (size 0) | 'scrambled' | 'zero_filled' | 'scrambled_suspect' | 'verified_good' | NULL.
                  NULL means no check found anything: unchecked, NOT proven good.
  quality_basis   which record said so.
  good_copy_sha1  for a scrambled copy whose survey found an intact twin (same name and size, intact head): its sha1.
                  Otherwise, for a scrambled or zero-filled copy: the one good content (no bad mark, sha1 known) that
                  shares its file name and size, when exactly one exists (Matt 2026-11-24 16:05: "I need. One good
                  fucking copy."). Several different good contents of that name and size = left empty, never guessed.
Precedence: empty > scrambled > zero_filled (unless verified_good) > scrambled_suspect > verified_good.
Matching is by content (sha1 + size; md5 + size for zero-filled), so renames and moves never lose a mark.

Inputs (read each run; nothing here is a second writer of the files table):
  * the 2026-10-02 scrambled survey (16,812 rows; the si tables it came from no longer exist):
    b2:salem-data/propria/repo-archive/run-output-20261112/modules/Consignatio/docs/receipts/2026-10-02-scrambled-files-all.csv
    categories A (intact twin known) and B (no twin) -> scrambled; C (random head, but a type that is normally
    random such as .p7s/.jks; never quarantined) -> scrambled_suspect.
  * any B2 object under archive/_quarantine/scrambled-*/ -> its sha1 is scrambled (Matt's one accurate folder).
  * the all-zero hash of each size: REF_ZERO (the si_zero_hash archive extended here for sizes it lacks);
    a non-empty copy whose sha1 or md5 equals the all-zero hash of its size is zero_filled.
  * verified_good: casevault.index.integrity rows with that status (by file_id), plus sha1s already marked
    verified_good in the previous files version, so the mark survives moves.
Used by unity_files_refresh_b2.py (every run) and unity_index_port.py providers.
Byline: Claude Code · Opus 5.5 · 2026-11-23
"""

import hashlib
import os
import subprocess
import time

import pyarrow as pa
from deltalake import DeltaTable

FIELDS = [("copy_quality", pa.string()), ("quality_basis", pa.string()), ("good_copy_sha1", pa.string())]
SCRAMBLED_CSV = ("b2:salem-data/propria/repo-archive/run-output-20261112/modules/Consignatio/docs/receipts/"
                 "2026-10-02-scrambled-files-all.csv")
SI_ZERO = "b2:salem-data/server-archives/casebible-pg-si/si_zero_hash/si_zero_hash.parquet"
REF_ZERO = "b2:salem-data/propria/unity/ref/zero_hash.parquet"
SCRAMBLED_FOLDER = "archive/_quarantine/scrambled-"
INTEGRITY = "s3://salem-data/propria/unity/integrity"


def _fetch(src, dest, s3=None):
    """Copy one B2 object to scratch, using the caller's S3 client when supplied."""
    if s3 is not None:
        from botocore.exceptions import ClientError

        bucket, key = src.removeprefix("b2:").split("/", 1)
        try:
            s3.download_file(bucket, key, dest)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return True
    r = subprocess.run(["rclone", "copyto", src, dest], capture_output=True, text=True)
    return r.returncode == 0 and os.path.exists(dest)


def zero_hashes(sizes):
    """Yield (size, md5, sha1) of an all-zero file for each size, one pass over the largest size."""
    md5, sha1 = hashlib.md5(), hashlib.sha1()
    block = bytes(8 << 20)
    done = 0
    for size in sorted(set(sizes)):
        while done < size:
            n = min(len(block), size - done)
            chunk = block if n == len(block) else block[:n]
            md5.update(chunk)
            sha1.update(chunk)
            done += n
        yield size, md5.copy().hexdigest(), sha1.copy().hexdigest()


def load_inputs(con, work, src, prev, opts, log=print, dry=False, *, s3=None):
    """Load the quality inputs into DuckDB tables q_scr, q_folder, q_zero, q_verified.

    *src* is the table about to be written (needs provider, key, size, sha1, md5); *prev* the previous files table
    (file_id, sha1, and copy_quality when it has it). The zero-hash reference is extended for sizes in *src* it lacks
    and, unless *dry*, saved back to REF_ZERO for the next run. Workers pass their configured S3 client.
    """
    csv = os.path.join(work, "scrambled.csv")
    if not _fetch(SCRAMBLED_CSV, csv, s3):
        raise SystemExit(f"cannot read the scrambled survey {SCRAMBLED_CSV}")
    con.execute(f"""CREATE OR REPLACE TABLE q_scr AS
      SELECT lower(sha1) sha1, CAST(size AS BIGINT) size, min(left(category, 1)) cat,
             any_value(lower(nullif(intact_twin_sha1, ''))) FILTER (WHERE left(category, 1) = 'A') twin
      FROM read_csv('{csv}', header=true, all_varchar=true) WHERE sha1 <> '' GROUP BY 1, 2""")
    os.remove(csv)
    con.execute(f"""CREATE OR REPLACE TABLE q_folder AS
      SELECT DISTINCT lower(sha1) sha1 FROM {src}
      WHERE provider = 'b2' AND starts_with("key", '{SCRAMBLED_FOLDER}') AND sha1 IS NOT NULL""")

    zfile = os.path.join(work, "zero_hash.parquet")
    basis = "ref"
    if not _fetch(REF_ZERO, zfile, s3):
        basis = "si archive"
        if not _fetch(SI_ZERO, zfile, s3):
            raise SystemExit("cannot read the zero-hash reference")
    con.execute(f"CREATE OR REPLACE TABLE q_zero AS SELECT CAST(size AS BIGINT) size, lower(md5) md5, lower(sha1) sha1 "
                f"FROM '{zfile}'")
    missing = [r[0] for r in con.execute(
        f"SELECT DISTINCT size FROM {src} WHERE size > 0 AND size NOT IN (SELECT size FROM q_zero)").fetchall()]
    log(f"zero-hash reference ({basis}): {con.execute('SELECT count(*) FROM q_zero').fetchall()[0][0]} sizes; "
        f"computing {len(missing)} more (largest {max(missing) if missing else 0} bytes)")
    rows = list(zero_hashes(missing))
    if rows:
        con.register("zx", pa.table({"size": [r[0] for r in rows], "md5": [r[1] for r in rows],
                                     "sha1": [r[2] for r in rows]}))
        con.execute("INSERT INTO q_zero SELECT * FROM zx")
        con.unregister("zx")
        if not dry:
            con.execute(f"COPY (SELECT * FROM q_zero ORDER BY size) TO '{zfile}' (FORMAT parquet)")
            if s3 is None:
                subprocess.run(["rclone", "copyto", zfile, REF_ZERO], check=True)
            else:
                bucket, key = REF_ZERO.removeprefix("b2:").split("/", 1)
                s3.upload_file(zfile, bucket, key)
            log(f"zero-hash reference saved to {REF_ZERO}")
    os.remove(zfile)

    ids = DeltaTable(INTEGRITY, storage_options=opts).to_pyarrow_dataset().to_table(columns=["file_id", "status"])
    con.register("ig", ids)
    prev_cols = {r[0] for r in con.execute(f"DESCRIBE {prev}").fetchall()}
    carried = (f"UNION SELECT lower(sha1) FROM {prev} WHERE copy_quality = 'verified_good' AND sha1 IS NOT NULL"
               if "copy_quality" in prev_cols else "")
    con.execute(f"""CREATE OR REPLACE TABLE q_verified AS
      SELECT lower(p.sha1) sha1 FROM {prev} p JOIN ig ON ig.file_id = p.file_id
      WHERE ig.status = 'verified_good' AND p.sha1 IS NOT NULL {carried}""")
    con.unregister("ig")


def stamp_sql(src):
    """SELECT over *src* that replaces any old quality columns with freshly computed ones (row count unchanged)."""
    cols = {"copy_quality", "quality_basis", "good_copy_sha1"}
    scr = "s.cat IN ('A', 'B') OR f.sha1 IS NOT NULL"
    zero = "(z1.size IS NOT NULL OR z2.size IS NOT NULL) AND v.sha1 IS NULL"
    return f"""SELECT t.* EXCLUDE ({', '.join(sorted(cols))}),
      CASE WHEN t.size = 0 THEN 'empty' WHEN {scr} THEN 'scrambled' WHEN {zero} THEN 'zero_filled'
           WHEN s.cat = 'C' THEN 'scrambled_suspect' WHEN v.sha1 IS NOT NULL THEN 'verified_good' END copy_quality,
      CASE WHEN t.size = 0 THEN 'size 0'
           WHEN s.cat IN ('A', 'B') THEN 'scrambled survey 2026-10-02 category ' || s.cat
           WHEN f.sha1 IS NOT NULL THEN 'same sha1 as a copy under {SCRAMBLED_FOLDER}*'
           WHEN {zero} THEN 'all-zero hash of its size (' || CASE WHEN z1.size IS NOT NULL THEN 'sha1' ELSE 'md5' END || ')'
           WHEN s.cat = 'C' THEN 'scrambled survey 2026-10-02 category C (suspect, never excluded)'
           WHEN v.sha1 IS NOT NULL THEN 'si_integrity verified_good' END quality_basis,
      CASE WHEN t.size <> 0 AND ({scr}) THEN s.twin END good_copy_sha1
    FROM {src} t
    LEFT JOIN q_scr s ON s.sha1 = lower(t.sha1) AND s.size = t.size
    LEFT JOIN q_folder f ON f.sha1 = lower(t.sha1)
    LEFT JOIN q_zero z1 ON z1.size = t.size AND z1.sha1 = lower(t.sha1)
    LEFT JOIN q_zero z2 ON z2.size = t.size AND z2.md5 = lower(t.md5)
    LEFT JOIN (SELECT DISTINCT sha1 FROM q_verified) v ON v.sha1 = lower(t.sha1)"""


def stamp(con, src, out, log=print):
    """Create table *out* = *src* with quality columns; refuse when the row count changed; print counts and timings."""
    t0 = time.monotonic()
    con.execute(f"CREATE OR REPLACE TABLE {out}_q AS {stamp_sql(src)}")
    log(f"quality marks: {time.monotonic() - t0:.0f} s")
    # The one good copy of a damaged file without a surveyed twin: same file name and size, exactly one good content.
    # Only the names and sizes of damaged files are looked up (tens of thousands), never the whole table grouped.
    t0 = time.monotonic()
    con.execute(f"""CREATE OR REPLACE TABLE q_damaged_names AS
      SELECT DISTINCT regexp_extract("key", '[^/]+$') fname, size FROM {out}_q
      WHERE copy_quality IN ('scrambled', 'zero_filled') AND good_copy_sha1 IS NULL""")
    con.execute(f"""CREATE OR REPLACE TABLE q_good_by_name AS
      SELECT c.fname, c.size, min(c.sha1) sha1 FROM (
        SELECT regexp_extract("key", '[^/]+$') fname, size, lower(sha1) sha1 FROM {out}_q
        WHERE (copy_quality IS NULL OR copy_quality = 'verified_good') AND sha1 IS NOT NULL
          AND size IN (SELECT DISTINCT size FROM q_damaged_names)) c
      JOIN q_damaged_names d ON d.fname = c.fname AND d.size = c.size
      GROUP BY 1, 2 HAVING count(DISTINCT c.sha1) = 1""")
    con.execute(f"""CREATE OR REPLACE TABLE {out} AS
      SELECT t.* EXCLUDE (good_copy_sha1, quality_basis, fname),
             CASE WHEN g.sha1 IS NOT NULL THEN t.quality_basis || '; good copy by same file name and size'
                  ELSE t.quality_basis END quality_basis,
             coalesce(t.good_copy_sha1, g.sha1) good_copy_sha1
      FROM (SELECT *, CASE WHEN copy_quality IN ('scrambled', 'zero_filled') AND good_copy_sha1 IS NULL
                           THEN regexp_extract("key", '[^/]+$') END fname FROM {out}_q) t
      LEFT JOIN q_good_by_name g ON g.fname = t.fname AND g.size = t.size""")
    con.execute(f"DROP TABLE {out}_q")
    log(f"good copies by file name and size: {time.monotonic() - t0:.0f} s")
    a = con.execute(f"SELECT count(*) FROM {src}").fetchall()[0][0]
    b = con.execute(f"SELECT count(*) FROM {out}").fetchall()[0][0]
    if a != b:
        raise SystemExit(f"quality stamp changed the row count {a} -> {b}; nothing written")
    for r in con.execute(f"SELECT copy_quality, count(*), count(good_copy_sha1) FROM {out} "
                         "WHERE copy_quality IN ('scrambled', 'zero_filled') GROUP BY 1").fetchall():
        log(f"   {r[0]}: {r[1]} rows, {r[2]} with a good copy")
    log("copy_quality by provider:")
    for r in con.execute(f"SELECT provider, coalesce(copy_quality, '(unchecked)'), count(*), sum(size) FROM {out} "
                         "GROUP BY ALL ORDER BY 1, 3 DESC").fetchall():
        log(f"   {r}")
