FROM python:3.12-slim

WORKDIR /app

# Install MCP server + SurrealDB + httpx for LiteLLM
RUN pip install --no-cache-dir mcp surrealdb httpx

COPY server.py /app/server.py

CMD ["python", "server.py"]
