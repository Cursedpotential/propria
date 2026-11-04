FROM apache/superset:latest

USER root

# Copy config file into image
COPY superset_config.py /app/pythonpath/superset_config.py

# Ensure pythonpath directory exists
RUN mkdir -p /app/pythonpath

USER superset