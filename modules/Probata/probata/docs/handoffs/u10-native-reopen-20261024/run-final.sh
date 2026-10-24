#!/usr/bin/env bash
# Rerun the final fixture in a fresh isolated database, preserving the first run.
set -euo pipefail
box=devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857
pg=u10-pg-native-edit-20261024
base=/home/kasm-user/wb-u10-native-edit-20261024
host=/tmp/u10-native-edit-results-reader_final5-20261024
mkdir -p "$host"
docker cp "$box:$base/postgres-u10-reader_final5.test" "$host/postgres-u10-reader_final5.test"
docker cp "$host/postgres-u10-reader_final5.test" "$pg:/u10/postgres-u10-reader_final5.test"
docker exec "$pg" createdb -U postgres backend_package_review_u10_20261024_reader_final5
docker inspect "$pg" --format '{{.HostConfig.NetworkMode}} {{json .HostConfig.PortBindings}}' > "$host/isolation.txt"
sha256sum "$host/postgres-u10-reader_final5.test" > "$host/test-binary.sha256"
set +e
docker exec -e PACKAGE_REVIEW_TEST_DSN=postgres://postgres@127.0.0.1/backend_package_review_u10_20261024_reader_final5?sslmode=disable -e AI_NATIVE_REPAIR_TEST_ROOT=/u10/retained -w /u10 "$pg" /u10/postgres-u10-reader_final5.test -test.v -test.timeout=90s -test.run='Test(PackageReviewDurableTransitions|PackageCandidateEditPreservesNativePins|NativeCandidateRead|ListNativeCandidates|NativeCandidateHTTPRead)' > "$host/tests.log" 2>&1
status=$?
set -e
printf 'test_exit=%s\n' "$status"
tail -25 "$host/tests.log"
docker cp "$host/tests.log" "$box:$base/reopen-receipts/tests-final.log"
docker cp "$host/isolation.txt" "$box:$base/reopen-receipts/isolation-final.txt"
docker cp "$host/test-binary.sha256" "$box:$base/reopen-receipts/test-binary-final.sha256"
exit "$status"
