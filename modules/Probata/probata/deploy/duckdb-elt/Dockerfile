FROM ghcr.io/astral-sh/uv:0.9.7-python3.12-bookworm-slim
RUN uv pip install --python /usr/local/bin/python "duckdb>=2.0.0" \
    && useradd --system --create-home --uid 10001 platform
WORKDIR /app
COPY server.py templates.json operation_templates.json ./
RUN install -d -o 10001 -g 10001 /data/duckdb-elt /home/platform/.duckdb
USER 10001:10001
ENV HOME=/home/platform PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Install for the resolved DuckDB build and the same user that opens worker sessions.
RUN python -c "import duckdb; db = duckdb.connect(); db.execute('INSTALL delta'); db.execute('INSTALL unity_catalog')"
EXPOSE 9494 9495
CMD ["python", "/app/server.py"]
