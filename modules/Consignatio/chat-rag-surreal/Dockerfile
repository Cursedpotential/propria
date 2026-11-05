# Byline: Claude Code · Sonnet 5.5 · 2026-11-04
# Build context is the Propria repository root (the loaders import the Probata parsers in place):
#   docker build -f modules/Consignatio/chat-rag-surreal/Dockerfile -t chat-rag-surreal .
FROM python:3.12-slim
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY modules/Probata/probata/server /app/modules/Probata/probata/server
COPY modules/Consignatio/chat-rag-surreal /app/modules/Consignatio/chat-rag-surreal
WORKDIR /app/modules/Consignatio/chat-rag-surreal
RUN uv pip install --system --no-cache ".[catalog]"
ENV PROBATA_ROOT=/app/modules/Probata/probata
ENTRYPOINT ["chat-rag"]
