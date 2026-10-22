set -u
cd /home/kasm-user/wb-u01-final-20261021
tar -xzf engine-base.tar.gz
tar -xf overlay.tar
cd modules/Probata/probata/modules/engine
export GOCACHE=/home/kasm-user/wb-u01-final-20261021/go-cache
export GOMAXPROCS=2
export GOFLAGS=-mod=vendor
go test -p 2 -json ./extraction/flow > /home/kasm-user/wb-u01-final-20261021/schedule-go.jsonl 2>&1
printf 'go_exit=%s\n' "$?"
cd ../..
export UV_CACHE_DIR=/home/kasm-user/wb-u01-final-20261021/uv-cache
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests
uv run --no-project --with temporalio --with sqlalchemy --with jsonschema --with ruff --with pytest --with langextract==1.7.0 --with openai==2.53.0 python -m unittest discover -s tests -p test_retained_extraction.py -v > /home/kasm-user/wb-u01-final-20261021/schedule-python.log 2>&1
printf 'python_exit=%s\n' "$?"
uv run --no-project --with temporalio --with sqlalchemy --with jsonschema --with ruff --with pytest --with langextract==1.7.0 --with openai==2.53.0 ruff check tests/test_retained_extraction.py > /home/kasm-user/wb-u01-final-20261021/schedule-lint.log 2>&1
printf 'lint_exit=%s\n' "$?"
tail -n 5 /home/kasm-user/wb-u01-final-20261021/schedule-go.jsonl /home/kasm-user/wb-u01-final-20261021/schedule-python.log /home/kasm-user/wb-u01-final-20261021/schedule-lint.log
