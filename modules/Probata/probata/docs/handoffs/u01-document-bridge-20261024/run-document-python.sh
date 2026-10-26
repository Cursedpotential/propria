#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1
export UV_CACHE_DIR=/home/kasm-user/wb-u01-transport-20261023/uv-cache
export PYTHONPATH=/home/kasm-user/wb-u01-transport-20261023/modules/Probata/probata
exec uv run --no-project --with temporalio==1.34.0 --with jsonschema==4.26.0 --with chonkie==1.7.0 --with httpx==0.28.1 --with boto3==1.43.118 python "$PYTHONPATH/scripts/document_v2_fixture.py" --root "$U01_DOCUMENT_BRIDGE_ROOT" --stage "$1"
