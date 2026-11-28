# Safety / provenance controls

- **No source writes from scan:** `LocalStorage.list/stat/open`, Drive, and catalog readers are read-only in discovery; `--write-sidecars` requires an explicit output outside the original source directory.
- **No source deletion, no candidate copy:** Container Studio has no command or library call that copies, moves or deletes an original. The former `promote-local` copy and the unused `remove_verified` delete primitive were removed (2026-11-17, Claude Code · Opus); bytes move only through placement of a container Matt created, started by him.
- **No implicit account/person merge:** names, phone numbers and same file sizes are signals, not source-of-truth identity. Candidate duplicate media remain separate occurrences.
- **Path safety:** reject absolute, traversal, `..`, NUL, Windows drive-prefixed or symlink-based local source keys; inspect ZIP central directory without extracting; ZIP text-member length bounded.
- **Large files:** local ZIP header inspection uses seekable files; remote S3 reads bounded ranges; Drive content reads reject objects above configured text limit. Some giant JSON parser paths currently stop with an explicit warning rather than silently truncate.
- **Secrets:** SDK runtime credentials only; no keys in config/examples or transfer receipts. Do not log full original message content by default.
- **Record integrity:** a CRC or ETag is not SHA-256. Only actual bytes hashed with SHA-256 can support exact byte-equality claims. Transfer receipt includes both successful verified copy status and source/destination URIs.
- **Untrusted HTML:** parse tags and attributes using Python HTMLParser; no browser scripting or arbitrary execution.
- **Rules:** external provider loading is operator-allowlisted; proposed detector rules are drafts until reviewed. No automatic global activation.
- **Privacy:** test fixtures are synthetic and never bundled from personal Google Drive or court-case correspondence.
