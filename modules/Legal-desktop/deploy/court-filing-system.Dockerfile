FROM python:3.12-slim
RUN pip install --no-cache-dir mcp==1.26.0 PyMuPDF==1.28.2
WORKDIR /app
COPY court-filing-system-mcp.py /app/server.py
COPY court-filing-system-index.html /app/documents.html
USER 65534:65534
ENTRYPOINT ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
