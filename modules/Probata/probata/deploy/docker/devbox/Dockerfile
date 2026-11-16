# =============================================================================
# devbox — Kasm Workspaces desktop sandbox on the VPS where agents (Claude Code, OpenCode)
# run INSTEAD OF the owner's desktop. Owner orders 2026-09-07 16:18-16:24: "spin up a
# sandbox on the VPS … I'll move you there", "not agno" (-> ovh-files, not the Agno box),
# "custom environment", "just add kasm" (Ubuntu, not Arch), "install claude and opencode",
# "mirror our local skills out there", file link (Syncthing) + backup access (xrdp),
# "sync the ssh keys also".
#
# Byline: Claude Code · Fable 5.1 · 2026-09-07
#
# Base: Kasm's Ubuntu Noble desktop image (KasmVNC streamed to the browser on :6901, HTTPS,
# basic auth user `kasm_user` / VNC_PW). Layered: Node 22 (glibc), Python 3 + uv, git, gh,
# ripgrep, fd, jq, tmux, build-essential, DuckDB CLI, VS Code, Claude Code CLI, OpenCode,
# xrdp (backup access :3389), Syncthing (file link :8384/:22000). Kasm images run as uid
# 1000 `kasm-user`; /home/kasm-user is a persistent bind mount (deploy/devbox.yaml). No
# platform secrets in the image. Skills, plugins and ~/.ssh are mirrored into the persistent
# home by scripts/devbox_mirror_skills.sh, not baked in.
# BUILD CONTEXT = repository root (Coolify runs compose with --project-directory <root>).
# =============================================================================
# Base switched 2026-09-08 11:04 (owner: "kasmweb/claude-code, then add opencode on top"): Kasm's own Claude Code
# workspace image (Ubuntu desktop + Claude Code preinstalled). We layer OpenCode, the toolchain, xrdp, Syncthing.
# Base switched AGAIN 2026-09-08 11:46 (owner: lean base — claude-code/ubuntu-desktop images ship LibreOffice,
# Chrome, Signal, Sublime, etc. we don't want). kasmweb/core-ubuntu-noble:1.17.0 = Kasm's core desktop
# image (XFCE + KasmVNC only, tag verified present on Docker Hub 2026-09-08). Claude Code no longer ships
# in the base — reinstated via npm below.
#
# Byline: Claude Code · Sonnet 5 · 2026-09-08 (devbox v2 — full toolchain per plan
# "rosy-wibbling-cosmos", owner-approved 12:10 EDT: Python/Node/Go/Rust dev stack, Docker CLI,
# surreal/ccc/tauri-cli, network+monitoring tools, documents/PDF/image apps, LibreOffice,
# Obsidian, pgAdmin, Surrealist, codex, ollama, terminals (kitty/ghostty), Homebrew via a
# second mapped volume, Playwright browsers. Correction of the "lean base, add exactly the
# tools we use" framing above: that governs the BASE IMAGE choice (Kasm core, not a bloated
# desktop image) — it does not mean a minimal toolchain; the toolchain list below IS "exactly
# the tools we use", just a long list of them.)
# Byline: Claude Code · Sonnet 5 · 2026-09-08 (fifth live build iteration: SurrealDB CLI install
# path fixed twice, pinta dropped for lack of an apt candidate/PPA/Linux binary on Noble).
# LEAN REBUILD 2026-11-04 (owner: "no reason for it to be that"): dropped VS Code, LibreOffice, GIMP, Obsidian,
# pgAdmin, Surrealist, ghostwriter/qpdfview, kitty/ghostty, synaptic, syncthing, Ollama (models go through LiteLLM),
# Rust/Tauri build stack, Playwright firefox+webkit, glances (OpenObserve replaces it) and OpenCode (deleted).
# Anything needed back is one apt line; older history comments below describe what used to be here.
FROM kasmweb/core-ubuntu-noble:1.17.0

USER root
ENV DEBIAN_FRONTEND=noninteractive

# System tooling (xfce4-terminal explicit: core-ubuntu-noble is XFCE+KasmVNC only, don't assume a
# terminal emulator ships — our desktop launchers below invoke it directly)
RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl ca-certificates gnupg ripgrep fd-find jq tmux build-essential pkg-config \
        python3 python3-venv python3-pip unzip less openssh-client rclone fuse3 xfce4-terminal \
    && ln -sf /usr/bin/fdfind /usr/local/bin/fd \
    && apt-get clean && rm -r /var/lib/apt/lists

# Node 22 LTS (NodeSource, glibc build required by the Claude Code native binary)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs && apt-get clean && rm -r /var/lib/apt/lists

# gh CLI + VS Code (vendor apt repos)
RUN curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg -o /usr/share/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" > /etc/apt/sources.list.d/github-cli.list \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/packages.microsoft.gpg \
    && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/packages.microsoft.gpg] https://packages.microsoft.com/repos/code stable main" > /etc/apt/sources.list.d/vscode.list \
    && apt-get update && apt-get install -y --no-install-recommends gh && apt-get clean && rm -r /var/lib/apt/lists

# xrdp (backup access via Windows mstsc over the tailnet) + Syncthing (two-way file link)
RUN curl -fsSL https://syncthing.net/release-key.gpg | gpg --dearmor -o /usr/share/keyrings/syncthing-archive-keyring.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/syncthing-archive-keyring.gpg] https://apt.syncthing.net/ syncthing stable" > /etc/apt/sources.list.d/syncthing.list \
    && apt-get update && apt-get install -y --no-install-recommends xrdp xorgxrdp dbus-x11 \
    && apt-get clean && rm -r /var/lib/apt/lists \
    && adduser xrdp ssl-cert \
    && echo 'startxfce4' > /home/kasm-user/.xsession && chown 1000:1000 /home/kasm-user/.xsession

# DuckDB CLI (owner's preferred bulk-scan engine) — direct release zip into /usr/local/bin
# (the install.duckdb.org script ignores --install-dir and drops into $HOME, which is a runtime mount)
# DuckDB 2.0 ships the CLI as a .tar.gz (the old latest/duckdb_cli-linux-amd64.zip URL now 404s); pinned.
RUN curl -fsSL https://github.com/duckdb/duckdb/releases/download/v2.0.0/duckdb-cli-linux-amd64.tar.gz -o /tmp/duckdb.tgz \
    && tar -xzf /tmp/duckdb.tgz -C /usr/local/bin duckdb && chmod +x /usr/local/bin/duckdb && rm /tmp/duckdb.tgz \
    && duckdb --version

# uv system-wide (uv-managed Python everywhere, never bare pip); installed as root because
# /home/kasm-user is not writable at build time and is overlaid at runtime anyway
RUN curl -LsSf https://astral.sh/uv/install.sh | UV_INSTALL_DIR=/usr/local/bin sh

# memsearch and cocoindex-code (ccc) are NOT installed here (owner, 2026-11-04: "remove PyPI"). The PyPI builds
# drop the private forks' fixes; agents reach memsearch through ContextForge, and ccc's home is being planned there.

# Same tool set as sprisa/opencode-server (owner 17:24 "add the same programs as described"):
# apt for ruby/wget/vim/nano, mise (system config) for the lazy github/core-backed tools.
RUN apt-get update && apt-get install -y --no-install-recommends ruby-full wget vim nano \
    && apt-get clean && rm -r /var/lib/apt/lists \
    && curl -fsSL https://mise.run | MISE_INSTALL_PATH=/usr/local/bin/mise sh \
    && mkdir -p /etc/mise && printf '[ -n "$BASH_VERSION" ] && eval "$(/usr/local/bin/mise activate bash)"\n' > /etc/profile.d/mise.sh
# /etc/profile.d is sourced by every login shell, including kasm-user's /bin/sh (dash) under
# `su -`; the bash-only activation broke the Homebrew step below with "eval: Syntax error: "(""
# (devbox deploy spe2blc2, 2026-09-28). Claude Code · Opus 5.5 · 2026-09-28.
COPY deploy/docker/devbox/mise-config.toml /etc/mise/config.toml

# Agent CLIs (owner 16:22: claude + opencode). Reinstated @anthropic-ai/claude-code 2026-09-08 11:46 —
# core-ubuntu-noble does NOT ship it (only kasmweb/claude-code did).
# Devbox v2 (2026-09-08): pnpm + bun package managers, and the rest of the "current environment"
# npm globals (owner 11:48-11:55): wrangler, codex, agent-browser, mcporter, defuddle,
# diff2html-cli, n8n-mcp, context-mode, command-code. `@opencode-ai/sdk` included per the
# execution brief's explicit npm -g list — a deviation from the plan's design-table note calling
# it a per-project dep; noted, not re-litigated (harmless as a global, still installable per-project too).
RUN npm install -g pnpm \
    && curl -fsSL https://bun.sh/install | BUN_INSTALL=/usr/local bash \
    && npm install -g @anthropic-ai/claude-code @sprisa/localhost wrangler @openai/codex \
       agent-browser mcporter defuddle diff2html-cli n8n-mcp context-mode command-code \
    && npm cache clean --force && rm -rf /root/.npm /tmp/*
# @sprisa/localhost = reserve HTTPS-on-tailnet proxy (owner 17:30: Tailscale certs are the direction; keep this as a tool)

# Go (latest stable tarball from go.dev's own JSON index — never hardcode a version)
RUN GOVER=$(curl -fsSL 'https://go.dev/dl/?mode=json' | jq -r '[.[] | select(.stable==true)][0].version') \
    && curl -fsSL "https://go.dev/dl/${GOVER}.linux-amd64.tar.gz" -o /tmp/go.tgz \
    && tar -C /usr/local -xzf /tmp/go.tgz && rm /tmp/go.tgz
ENV PATH=/usr/local/go/bin:$PATH

# Rust via rustup, system-wide install (not under a user home, which is a runtime mount), plus
# tauri-cli and its Linux GTK/WebKit deps (owner 11:51 "anything needed from the current environment")

# Docker CLI client only — no daemon/socket in this image (owner 11:48: containers are created
# through Coolify, not from inside the sandbox)
RUN install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc \
    && chmod a+r /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" > /etc/apt/sources.list.d/docker.list \
    && apt-get update && apt-get install -y --no-install-recommends docker-ce-cli docker-compose-plugin \
    && apt-get clean && rm -r /var/lib/apt/lists

# SurrealDB CLI (stable channel). Corrected TWICE by live build failures 2026-09-08: the
# install script's own INSTALL_DIR default IS /usr/local/bin (verified by reading
# install.surrealdb.com directly) — as root, that's writable, so it installs straight there
# and prints "SurrealDB successfully installed in: /usr/local/bin/surreal". No `mv` is needed
# or correct here; both earlier attempts (assuming /root/.surrealdb, then $HOME/.surrealdb)
# were chasing a staging-directory fallback that only triggers when INSTALL_DIR isn't writable.
RUN curl -sSf https://install.surrealdb.com | sh \
    && chmod +x /usr/local/bin/surreal && surreal version


# Network / TCP diagnostic tools (owner 11:52)
RUN apt-get update && apt-get install -y --no-install-recommends \
        iproute2 iputils-ping netcat-openbsd dnsutils traceroute mtr-tiny tcpdump nmap socat \
        net-tools whois openssl telnet \
    && apt-get clean && rm -r /var/lib/apt/lists

# Monitoring: btop (terminal) + glances with its web UI via uv (owner 11:52 "dashboard monitor")

# Misc CLI utilities from the desktop-parity scan (owner 11:52, 11:55) — yq has no noble apt
# package, so pull the mikefarah static binary; everything else is apt
RUN apt-get update && apt-get install -y --no-install-recommends \
        git-lfs fzf bat htop ncdu tree zip rsync p7zip-full cmake libssl-dev libffi-dev sqlite3 \
        libsqlite3-dev postgresql-client redis-tools aria2 file xdg-utils \
    && apt-get clean && rm -r /var/lib/apt/lists \
    && curl -fsSL https://github.com/mikefarah/yq/releases/latest/download/yq_linux_amd64 -o /usr/local/bin/yq \
    && chmod +x /usr/local/bin/yq

# Python extras: pipx + ocrmypdf from apt; json-repair/exifread as uv tools (owner 11:55 scan);
# ~~pymupdf~~ pypdfium2 (2026-09-24, see below)+pypdf go in a SHARED VENV, not `uv pip install --system` — Noble's system python3 is
# externally-managed (PEP 668) and refuses bare installs even with uv.
RUN apt-get update && apt-get install -y --no-install-recommends pipx ocrmypdf \
    && apt-get clean && rm -r /var/lib/apt/lists \
    && UV_TOOL_DIR=/opt/uv-tools UV_TOOL_BIN_DIR=/usr/local/bin uv tool install --python 3.12 json-repair==0.61.2 \
    && UV_TOOL_DIR=/opt/uv-tools UV_TOOL_BIN_DIR=/usr/local/bin uv tool install --python 3.12 exifread==3.5.1 \
    && chmod -R a+rX /opt/uv-tools \
    && uv venv /opt/venv --python 3.12 \
    && uv pip install --python /opt/venv/bin/python pypdfium2 pypdf duckdb httpx pyarrow pytz \
    && chmod -R a+rX /opt/venv
# ~~pymupdf~~ replaced by pypdfium2 2026-09-24 (owner 09:44 "that pdf lib was the most unreliable"): the 2026-09-11
# reader bake-off on the owner's evidence (Consignatio repair-tool-kit/FINDINGS.md) found MuPDF (`mutool`, the engine
# pymupdf wraps) the only reader that emitted a glyph corresponding to nothing; pdftotext (poppler-utils, apt below),
# pypdf and pypdfium2 recovered 33/33. This line predated that test.
# duckdb/httpx/pyarrow (+ pytz, which duckdb needs to return TIMESTAMPTZ to Python) added 2026-09-24 (Claude Code · Opus 5.5; owner 09:43 "if we use it here, it needs to be installed
# there too"): the Consignatio DuckDB ELT runner (casebible/tools/comm_timeline_mvp/elt_run.py) runs in devbox. The
# Python duckdb is unpinned like the CLI above, so both track the latest release together (1.5.5 on 2026-09-24).
# The running container (created 2026-09-08 15:04Z) predated /opt/venv; it was created in place the same day.
ENV PATH=/opt/venv/bin:$PATH

# Google Chrome (owner: Chrome/Chromium, not Firefox) — official .deb, root-safe launcher wrapper
RUN curl -fsSL https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb -o /tmp/chrome.deb \
    && apt-get update && apt-get install -y --no-install-recommends /tmp/chrome.deb \
    && apt-get clean && rm -r /var/lib/apt/lists && rm /tmp/chrome.deb \
    && printf '#!/bin/sh\nexec /opt/google/chrome/chrome --no-sandbox --disable-dev-shm-usage "$@"\n' > /usr/local/bin/google-chrome \
    && chmod +x /usr/local/bin/google-chrome \
    && sed -i 's#^Exec=.*#Exec=/usr/local/bin/google-chrome %U#' /usr/share/applications/google-chrome.desktop || true

# LibreOffice (owner 12:09 "libreoffice is fine" — OpenOffice was the thing to avoid, not this)

# Documents / PDF stack (owner additions 11:54-12:02)
RUN apt-get update && apt-get install -y --no-install-recommends pandoc qpdf poppler-utils \
    && apt-get clean && rm -r /var/lib/apt/lists

# Current pandoc and the Typst compiler, the same pinned builds as the Platform API image (root Dockerfile); they sit
# ahead of the apt pandoc on PATH. pikepdf goes into the shared venv for PDF repair, metadata and attachments (owner
# 2026-11-10: "Pike PDF should already be there… that's the tool that I'm using to repair some PDFs").
RUN apt-get update && apt-get install -y --no-install-recommends xz-utils curl \
    && apt-get clean && rm -r /var/lib/apt/lists
ARG PANDOC_VERSION=3.13
ARG PANDOC_SHA256=38aa33b325a2bc96a4c39409631212db55702f564250bcdbead180b3bf646389
ARG TYPST_VERSION=0.15.1
ARG TYPST_SHA256=a6d077d0a95eed5a2eba715b2dae06be954f624ccbf85758a03f389ded33118c
RUN set -eux; cd /tmp; \
    curl -fsSL -o pandoc.tar.gz "https://github.com/jgm/pandoc/releases/download/${PANDOC_VERSION}/pandoc-${PANDOC_VERSION}-linux-amd64.tar.gz"; \
    echo "${PANDOC_SHA256}  pandoc.tar.gz" | sha256sum -c -; \
    tar -xzf pandoc.tar.gz; install -m 0755 "pandoc-${PANDOC_VERSION}/bin/pandoc" /usr/local/bin/pandoc; \
    curl -fsSL -o typst.tar.xz "https://github.com/typst/typst/releases/download/v${TYPST_VERSION}/typst-x86_64-unknown-linux-musl.tar.xz"; \
    echo "${TYPST_SHA256}  typst.tar.xz" | sha256sum -c -; \
    tar -xJf typst.tar.xz; install -m 0755 typst-x86_64-unknown-linux-musl/typst /usr/local/bin/typst; \
    rm -rf /tmp/pandoc* /tmp/typst*; pandoc --version | head -1; typst --version
RUN if [ -x /opt/venv/bin/python3 ]; then uv pip install --python /opt/venv/bin/python3 pikepdf; fi

# EXIF / image stack (owner: exiv2, gimp, pinta replace PhotoScape — no snapd in Docker and the
# PhotoScape snap is a Wine wrapper anyway). DROPPED pinta (live build failure 2026-09-08):
# `apt-cache policy pinta` on a stock ubuntu:24.04 image shows "Candidate: (none)" — no apt
# package on Noble, the pinta-maintainers PPA 404s for noble, and upstream's own GitHub releases
# ship only Windows .exe / macOS .dmg / a source tarball, no Linux .deb or AppImage. Same
# packaging gap PhotoScape had. GIMP remains as the raster editor; owner can revisit a
# from-source Pinta build later if actually wanted.
RUN apt-get update && apt-get install -y --no-install-recommends \
        imagemagick libimage-exiftool-perl exiv2 ffmpeg tesseract-ocr tesseract-ocr-eng \
    && apt-get clean && rm -r /var/lib/apt/lists

# Obsidian — latest GitHub release THAT HAS a .deb asset (the newest tag can lag its deb build)

# pgAdmin 4 desktop

# Surrealist — latest GitHub release .deb (owner 11:51 "anything needed from the current environment")

# Terminals: kitty from apt, ghostty from the community Ubuntu .deb (noble = 24.04). ghostty uses
# OpenGL — under KasmVNC that's llvmpipe software rendering; kitty is the fallback if it won't start.

# ollama (CPU-only box, no models baked — owner: official install script is enough; no systemd in
# a container so it warns on the service unit, the /usr/local/bin/ollama binary is all we need)

# Playwright browsers under /opt so they survive being a root-owned build layer, not a user mount
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
RUN PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright npx -y playwright@latest install --with-deps chromium \
    && chmod -R a+rX /opt/ms-playwright

# Passwordless sudo for the desktop user: needed for xrdp daemons at session start; the
# container is the security boundary of this sandbox. MUST precede the Homebrew install below,
# which runs as kasm-user via sudo.
RUN echo "kasm-user ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/kasm-user && chmod 440 /etc/sudoers.d/kasm-user

# Homebrew (owner addition 11:54-12:02): refuses to run as root, so install it AS kasm-user into
# /home/linuxbrew/.linuxbrew — a SEPARATE mapped volume (deploy/devbox.yaml) so brew packages
# survive redeploys the same way /home/kasm-user does. /usr/local/bin/brew is a root-callable
# wrapper so `brew ...` works from any shell regardless of the invoking user.
# The installer writes ~/.cache/Homebrew, and the image's home is still root-owned at this point
# (the chown further down comes later), so create that one directory for kasm-user first.
# (Failed with "mkdir: cannot create directory '/home/kasm-user/.cache'", 2026-09-28.)
RUN mkdir -p /home/linuxbrew && chown 1000:1000 /home/linuxbrew \
    && install -d -o 1000 -g 0 /home/kasm-user/.cache \
    && su - kasm-user -c 'NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"' \
    && printf '#!/bin/sh\nexec sudo -u kasm-user -H /home/linuxbrew/.linuxbrew/bin/brew "$@"\n' > /usr/local/bin/brew \
    && chmod +x /usr/local/bin/brew

# ttyd web terminal (portal item P-3, owner order #3 2026-09-26 23:35 "all yes"): a one-click browser
# terminal that lands in `claude` on the devbox. Static upstream release, pinned by version AND sha256
# (the sha256 matches upstream's SHA256SUMS for 1.7.7, checked on ovh-files 2026-10-02). Started by
# custom_startup.sh as kasm-user inside tmux, so closing the browser tab does not end the Claude session.
# Byline: Claude Code · Opus 5.5 · 2026-10-02
ARG TTYD_VERSION=1.7.7
ARG TTYD_SHA256=8a217c968aba172e0dbf3f34447218dc015bc4d5e59bf51db2f2cd12b7be4f55
RUN curl -fsSL "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/ttyd.x86_64" -o /usr/local/bin/ttyd \
    && echo "${TTYD_SHA256}  /usr/local/bin/ttyd" | sha256sum -c - \
    && chmod 0755 /usr/local/bin/ttyd && ttyd --version

# xrdp inside a container (2026-10-02, P-1 Guacamole workspace): pam_systemd in common-session waits for a logind
# that does not exist here, which held every RDP login until xrdp-sesman gave up on the X server ("Timed out waiting
# for X server"); it is commented out (optional module, useless without systemd). The session itself starts from our
# own startwm (xrdp-startwm.sh): XFCE with a private ICE authority file, because root-run KasmVNC desktops share the
# home and keep rewriting ~/.ICEauthority as root. Claude Code · Opus 5.5 · 2026-10-02.
RUN sed -i '/pam_systemd.so/s/^/# devbox: no logind in a container # /' /etc/pam.d/common-session
COPY deploy/docker/devbox/xrdp-startwm.sh /etc/xrdp/startwm.sh
RUN chmod 0755 /etc/xrdp/startwm.sh

# Kasm startup hook: starts xrdp + syncthing + ttyd beside the desktop session
COPY deploy/docker/devbox/custom_startup.sh /dockerstartup/custom_startup.sh
COPY deploy/docker/devbox/claude-rc.sh /usr/local/bin/claude-rc
COPY deploy/docker/devbox/claude-terminal.sh /usr/local/bin/claude-terminal
RUN chmod +x /dockerstartup/custom_startup.sh /usr/local/bin/claude-rc /usr/local/bin/claude-terminal

# Matt's own KasmVNC login (owner 2026-11-16). The stock vnc_startup.sh deletes ~/.kasmpasswd on every start and
# recreates it with kasm_user and kasm_viewer only, so a user added by hand is lost at the next start. When the
# Coolify env sets KASM_EXTRA_USER and KASM_EXTRA_PW, that user is added with write access right after the stock
# users. Unset adds nothing. The build fails if the stock line moved, so a base-image bump cannot drop it silently.
# Byline: Claude Code · Opus 5.5 · 2026-11-16.
RUN grep -q 'kasmvncpasswd -u kasm_viewer -r' /dockerstartup/vnc_startup.sh \
 && sed -i '/kasmvncpasswd -u kasm_viewer -r/a if [ -n "${KASM_EXTRA_USER:-}" ] && [ -n "${KASM_EXTRA_PW:-}" ]; then echo -e "${KASM_EXTRA_PW}\\n${KASM_EXTRA_PW}\\n" | kasmvncpasswd -u "${KASM_EXTRA_USER}" -wo; fi' /dockerstartup/vnc_startup.sh \
 && grep -q 'kasmvncpasswd -u "${KASM_EXTRA_USER}" -wo' /dockerstartup/vnc_startup.sh

# Desktop launchers for the agent CLIs (codex added devbox v2, same pattern as claude/opencode)
RUN for a in claude codex; do printf '[Desktop Entry]\nType=Application\nName=%s\nExec=xfce4-terminal -e %s\nTerminal=false\nCategories=Development;\n' "$a" "$a" > "/usr/share/applications/$a.desktop"; done

# Desktop launcher for Synaptic (owner addition 2026-09-08 11:46): container runs as root, so no
# pkexec/PolicyKit prompt is needed or wanted — launch it directly, not via `sudo synaptic`.

# mise/uv/npm write under ~/.local and ~/.config at first use — make sure the image's home is owned by
# the desktop user (Kasm ships parts of it root-owned; seen as "tracked-configs: Permission denied")
RUN mkdir -p /home/kasm-user/.local/state /home/kasm-user/.local/share /home/kasm-user/.config \
    && chown -R 1000:0 /home/kasm-user

USER 1000
ENV PATH=/home/kasm-user/.local/bin:$PATH
WORKDIR /home/kasm-user
