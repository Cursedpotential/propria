FROM ghcr.io/astral-sh/uv:0.9.7-python3.12-bookworm-slim
RUN uv pip install --python /usr/local/bin/python "duckdb==2.0.0" "tantivy==0.27.0" "PyYAML==6.0.3" "pytz==2025.2" "lxml==6.1.3" "boto3==1.43.98" \
    && useradd --system --create-home --uid 10001 platform
WORKDIR /app
COPY server.py sms_xml_threads.py holdings_http.py holdings_plan.py holdings_provider.py templates.json operation_templates.json ./
COPY holdings ./holdings
RUN install -d -o 10001 -g 10001 /data/duckdb-elt /home/platform/.duckdb
USER 10001:10001
ENV HOME=/home/platform PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Install for the resolved DuckDB build and the same user that opens worker sessions.
RUN python -c "import duckdb; db = duckdb.connect(); db.execute('INSTALL delta; INSTALL unity_catalog; INSTALL httpfs; INSTALL ducklake; INSTALL postgres')"
EXPOSE 9494 9495
CMD ["python", "/app/server.py"]
