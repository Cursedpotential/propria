#!/usr/bin/env bash
# Byline: Claude Code · Sonnet 5.5 · 2026-11-15; paths made relative by Claude Code · Opus 5.5 · 2026-11-15.
# Check generated Go routes, SBV format coverage and uniqueness of registry IDs and aliases. Read-only.
# Usage: bash registry/check_formats.sh   (run from anywhere; exits 0 on PASS, 1 on FAIL)
P=$(cd "$(dirname "$0")/.." && pwd)
Y=$P/registry/formats.yaml
PO=$P/modules/forks/sbv/pkg/parseonly/parseonly.go
(
  cd "$P/modules/engine" &&
    go run ./cmd/formatregistry -check -registry ../../registry/formats.yaml -output packageprocess/routes_generated.go
) || exit 1
ids=$(grep -E '^\s+Format\w+\s*=\s*"' "$PO" | sed -E 's/.*"([a-z_0-9]+)".*/\1/' | sort -u)
if [ -z "$ids" ]; then echo "FAIL no SBV format IDs found in $PO"; exit 1; fi
fail=0; n=0
for id in $ids; do
  n=$((n+1))
  c=$(grep -cE "^\s+- (id|alias): ${id}\s*$" "$Y")
  if [ "$c" != 1 ]; then echo "FAIL $id appears $c times"; fail=1; fi
done
dups=$(grep -E '^\s+- (id|alias|unplaced): ' "$Y" | sed -E 's/^\s+- (id|alias|unplaced): //' | sort | uniq -d)
if [ -n "$dups" ]; then echo "FAIL duplicated id/alias values: $dups"; fail=1; fi
echo "checked $n distinct format IDs; entries=$(grep -cE '^  - id: ' "$Y") aliases=$(grep -cE '^\s+- alias: ' "$Y") unplaced=$(grep -cE '^  - unplaced: ' "$Y")"
if [ $fail = 0 ]; then echo PASS; else echo FAILED; fi
exit $fail
