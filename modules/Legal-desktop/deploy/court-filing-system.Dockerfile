FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN pip install --no-cache-dir mcp==1.26.0 PyMuPDF==1.28.2
WORKDIR /app
COPY court-filing-system-mcp.py /app/server.py
COPY court-filing-system-index.html /app/documents.html
USER 65534:65534
ENTRYPOINT ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
