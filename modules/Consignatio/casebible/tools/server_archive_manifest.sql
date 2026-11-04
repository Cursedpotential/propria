-- server_archive_manifest.sql — catalog table for files moved off a server into object storage.
--
-- Byline: Claude Code · Opus 5.5 · 2026-11-04.
-- Owner, 2026-11-03 23:31 EST: rollback and archive copies belong in the object-store buckets, not on
-- the servers. Approved the first move (ovh-files, about 19 GB) at 23:37 EST.
--
-- One row per file per archive job. The row is written BEFORE upload (path, size, mtime, sha256 from
-- the server), then updated when the B2 copy is verified and when the server copy is removed. A file
-- is removed from the server only after verified_at is set. Loaded by server_archive_manifest_load.py.
-- Additive; no existing catalog table is changed.

\set ON_ERROR_STOP 1
BEGIN;
CREATE TABLE IF NOT EXISTS si.si_server_archive_manifest (
    job_id          text        NOT NULL,   -- e.g. archive-ovh-files-20261104
    host            text        NOT NULL,   -- e.g. ovh-files
    path            text        NOT NULL,   -- absolute path on the host
    size            bigint      NOT NULL,
    mtime           timestamptz,
    sha256          text        NOT NULL,   -- computed on the host before upload
    archive_bucket  text        NOT NULL,   -- e.g. b2:salem-data
    archive_key     text        NOT NULL,   -- object key in that bucket
    verified_at     timestamptz,            -- set when the bucket copy matched (rclone check)
    removed_at      timestamptz,            -- set when the host copy was removed, only after verified_at
    recorded_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, host, path),
    CONSTRAINT removed_only_after_verified CHECK (removed_at IS NULL OR verified_at IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS si_server_archive_manifest_sha256 ON si.si_server_archive_manifest (sha256);
CREATE INDEX IF NOT EXISTS si_server_archive_manifest_key ON si.si_server_archive_manifest (archive_bucket, archive_key);
COMMENT ON TABLE si.si_server_archive_manifest IS
    'Files archived from a server to object storage: host manifest, bucket key, verification and removal state. server_archive_manifest.sql (2026-11-04).';
COMMIT;
