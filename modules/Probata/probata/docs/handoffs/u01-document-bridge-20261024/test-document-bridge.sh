#!/bin/sh
set -eu
runner=/home/kasm-user/wb-u01-transport-20261023
export GOMAXPROCS=2 GOFLAGS=-mod=vendor
export U01_TEST_RETAIN_ROOT="$runner"
export U01_DOCUMENT_PYTHON_RUNNER="$runner/run-document-python.sh"
cd "$runner/modules/Probata/probata/modules/engine"
go test -race -p 2 -json ./proffer -run '^TestDocumentV2RecordedPythonBridge$' -count=1 > "$runner/tests-document-python-bridge.jsonl" 2>&1
