FROM python:3.12-slim

WORKDIR /app

# Install MCP server + SurrealDB + httpx for LiteLLM
RUN pip install --no-cache-dir mcp surrealdb httpx PyYAML

COPY server/core/llm.py /app/server/core/llm.py
COPY server/core/embedding_model.py /app/server/core/embedding_model.py
COPY registry/embedding.yaml /app/registry/embedding.yaml
COPY plugins/memory-mcp/server.py /app/plugins/memory-mcp/server.py

CMD ["python", "plugins/memory-mcp/server.py"]
