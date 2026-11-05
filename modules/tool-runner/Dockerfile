FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py domains.py oauth_bridge.py native_oauth.py discovery_metadata.py response_projection.py docstore_operations.py domain_registry.json docstore-operations.json ./
COPY check_native_oauth.py ./
# Protocol checks run on the Coolify build server, never on the owner's desktop.
RUN --mount=type=tmpfs,target=/tmp python check_native_oauth.py
COPY helper_bootstrap.py docstore_helper.py local_copy_probe.py ./
COPY think-library ./think-library
COPY family-library ./family-library
COPY static ./static
RUN mkdir -p /data/oauth /data/family-library && chown -R 65534:65534 /data
USER 65534:65534
EXPOSE 8790
CMD ["uvicorn", "helper_bootstrap:app", "--host", "0.0.0.0", "--port", "8790", "--no-access-log"]
