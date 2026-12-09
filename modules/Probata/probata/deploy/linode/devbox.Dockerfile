FROM golang:1.26.6-bookworm AS go-toolchain
FROM node:22-bookworm-slim AS node-toolchain
FROM ghcr.io/astral-sh/uv:0.9.17 AS uv-toolchain

FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive \
    PATH=/opt/venv/bin:/usr/local/go/bin:$PATH \
    UV_PYTHON_DOWNLOADS=never

COPY --from=go-toolchain /usr/local/go /usr/local/go
COPY --from=node-toolchain /usr/local /usr/local
COPY --from=uv-toolchain /uv /uvx /usr/local/bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash build-essential ca-certificates curl fd-find file git git-lfs jq less \
        libffi-dev libsqlite3-dev libssl-dev openssh-client pkg-config postgresql-client \
        python3 python3-venv ripgrep rsync sqlite3 tmux unzip xz-utils zip \
        exiv2 ffmpeg imagemagick ocrmypdf pandoc poppler-utils qpdf redis-tools rclone \
    && ln -s /usr/bin/fdfind /usr/local/bin/fd \
    && rm -rf /var/lib/apt/lists/*

RUN uv venv --python /usr/bin/python3 /opt/venv \
    && uv pip install --python /opt/venv/bin/python duckdb httpx pikepdf pyarrow pypdf pypdfium2 pytz \
    && npm install -g @anthropic-ai/claude-code @openai/codex opencode-ai pnpm \
    && npm cache clean --force

RUN if id ubuntu >/dev/null 2>&1; then userdel ubuntu; fi \
    && useradd --create-home --shell /bin/bash --uid 1000 kasm-user \
    && install -d -o 1000 -g 1000 /home/kasm-user/work

# The existing remote worker creates an isolated loopback network and scoped
# mount namespace. Its inner PATH deliberately contains only /usr/bin:/bin.
RUN apt-get update \
    && apt-get install -y --no-install-recommends iproute2 socat \
    && if [ ! -e /usr/bin/node ]; then ln -s /usr/local/bin/node /usr/bin/node; fi \
    && if [ ! -e /usr/bin/codex ]; then ln -s /usr/local/bin/codex /usr/bin/codex; fi \
    && rm -rf /var/lib/apt/lists/*

ENV HOME=/home/kasm-user
USER 1000:1000
WORKDIR /home/kasm-user/work
CMD ["sleep", "infinity"]
