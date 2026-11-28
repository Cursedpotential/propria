# Byline: Claude Code · Sonnet (agent) · 2026-07-19 (MCP door migration + Graphiti pane wiring 2026-07-23)
# Byline: Claude Code · Opus 5.5 · 2026-09-27 (DF-24: Graphiti settings removed; Graphiti is retired, D-070)
# Byline: Codex · GPT-5 · 2026-08-16 (Portkey-routed neutral chat settings)
# Byline: Codex · GPT-5 · 2026-08-18 (owner-only evidence-search capability)
# Byline: Codex · GPT-5 · 2026-08-29 (runtime-read Platform API bearer file)
# Byline: Claude Code · Opus 5.5 · 2026-09-28 (DF-30: machine-client JWT settings)
# Byline: Claude Code · Sonnet · 2026-10-02 (mobile Imported view: read-only platform login + search settings)
# Byline: Claude Code · Opus 5.5 · 2026-11-11 (Keycloak cutover: oauth2-proxy identity headers, Keycloak SA tokens)
"""Workbench settings for the fixed Case Bible source and governed Platform services.

Env var names are the pydantic-settings default (uppercase of the field name)
and must match compose.workbench.yaml exactly — see that file for the deployed
defaults and the Coolify env-literal-rendering gotcha.
"""

from __future__ import annotations

import ipaddress
import json
import logging
import os

from pydantic_settings import BaseSettings, SettingsConfigDict

from server.core.embedding_model import embedding_settings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    # --- Object store: runtime credentials; fixed buckets live in the repo adapter ---
    object_store_prefix: str = "workbench/staging"

    # --- Proffer decoded-media resolution ---
    # Current default for app.service.proffer_media_prefix.derived_media_prefix:
    # decoded media lives beside the source object at "<base>.derived/media/".
    # This is the ONE tunable pair for that layout; see the function's docstring
    # for the planned move to a separate top-level vault directory.
    proffer_derived_media_suffix: str = ".derived"
    proffer_derived_media_dirname: str = "media"

    # --- LanceDB local whole-file staging store (no S3, no AWS env vars) ---
    lancedb_path: str = "/data/lancedb"

    # --- Existing platform ingestion API (the promote target + the run spine) ---
    platform_api_url: str = "http://100.72.169.40:8000"
    # Non-secret location only. The Platform API bearer itself is read
    # from this mounted file for every outbound Platform API request so rotation
    # does not require a Workbench restart or redeployment.
    platform_api_bearer_secret_file: str = "/run/secrets/platform-api-bearer"
    # Non-secret path to the runtime-read Cloudflare R2 credentials document.
    # Buckets are fixed in the adapter: ``casebible-sorted`` for source reads
    # and ``nexus`` for new Workbench staging writes.
    casebible_r2_config_path: str = "/run/secrets/casebible-r2.json"
    # Object stores and source roots are configuration: OBJECT_STORES_JSON and
    # SOURCE_ROOTS_JSON, read by app.types.source_roots (shared with the Go engine).
    # Direct-tailnet Proffer starter boundary; blank values fail closed in the adapter.
    proffer_starter_url: str = ""
    # One authoritative case for both operational modes. REAL names are
    # rollout fallbacks only; old TEST identities never select another case.
    proffer_matter_id: str = ""
    proffer_court_case_id: str = ""
    proffer_test_matter_id: str = ""
    proffer_real_matter_id: str = ""
    proffer_test_court_case_id: str = ""
    proffer_real_court_case_id: str = ""
    # Optional absolute root containing immutable per-attempt proposal bundles.
    # The adapter discovers only canonical ``bundle-manifest.json`` envelopes
    # and opens their DuckDB databases read-only after complete digest checks.
    proffer_proposal_root: str = ""
    # Separate runtime-read operator capability. Only the Workbench receives
    # the mounted file; bounded agent tasks use Temporal-provided walk context.
    evidence_operator_bearer_secret_file: str = "/run/secrets/evidence-operator-security-key"

    # --- MCP tool servers (Tool Explorer) ---
    # ContextForge virtual servers are the one MCP client door. The proposed
    # Portkey MCP publication was never built in this self-hosted installation;
    # Portkey serves LLM traffic. Default empty exposes no tools. Each
    # entry may carry its own literal "token" (bearer), or a "token_env" —
    # the NAME of an env var holding the bearer, resolved at read time via
    # mcp_servers_parsed (never baked into the JSON literal itself, so the
    # actual secret value lives only in the process env / Coolify env editor,
    # never in this file or compose.workbench.yaml's MCP_SERVERS string).
    # Each normal entry declares gateway:"contextforge" and names a hosted
    # ContextForge /servers/<uuid>/mcp route. Direct upstream URLs are refused.
    mcp_servers: str = "[]"
    # Temporary diagnostics may explicitly opt into a direct door. This must
    # never become the production default or an automatic failure fallback.
    mcp_direct_bypass_allowed: bool = False
    # Back-compat only: used to fill the "contextforge" entry's token when
    # that entry carries neither "token" nor a resolvable "token_env" (a
    # pre-C4 MCP_SERVERS literal that hasn't been migrated to the token_env
    # convention above yet) — see mcp_servers_parsed.
    contextforge_token: str | None = None

    # --- OpenCode headless server (Ops Copilot, C2.5) ---
    # Basic auth is native to `opencode serve` via these two env names — see
    # compose.gateway.yaml (OPENCODE_SERVER_USERNAME/OPENCODE_SERVER_PASSWORD,
    # the C2.5 build's key-leak fix: GET /provider returns plaintext provider
    # keys unauth'd). When opencode_password is empty, no Authorization
    # header is sent — matches the pre-redeploy, still-unauthenticated
    # tailnet state (see app/repo/opencode_client.py).
    opencode_url: str = "http://100.72.169.40:4096"
    opencode_username: str = "opencode"
    opencode_password: str | None = None
    # provider/model, e.g. "groq/llama-3.3-70b-versatile" — overridable per request
    opencode_model: str = "groq/llama-3.3-70b-versatile"
    # SINGLE shared session-workspace directory for ALL copilot sessions (not
    # per-session) — the workbench container can't mkdir on the gateway host,
    # so isolation comes from opencode's own session model, not per-session
    # dirs. See app/repo/opencode_client.py module docstring + the
    # compose.gateway.yaml HOST-PREP comment (bind mount + one-time mkdir).
    opencode_workspace_dir: str = "/workspace/copilot"

    # --- Model calls: the LiteLLM proxy (OpenAI-compatible), the one route for every model feature ---
    # The URL is the proxy's /v1 base. The key file is optional, mounted, and re-read on every call.
    litellm_base_url: str = ""
    litellm_api_key_file: str = ""

    # --- Search (Find-5): the one search function over the two stores ---
    # Vectors: the LiteLLM embedding route plus SurrealDB's fn::vector_search (namespace propria, database index).
    # Names: the Unity Catalog table casevault.index.files, a Delta table on B2 read with the b2 key file.
    search_surreal_url: str = ""  # e.g. http://100.91.190.107:8471
    search_surreal_ns: str = "propria"
    search_surreal_db: str = "index"
    search_studio_ns: str = "container_studio"  # Platform search scope (2026-11-16): Container Studio's placement
    search_studio_db: str = "workspace"  # publications (cs_audit), on the same SurrealDB as search_surreal_url
    search_surreal_user: str = "root"
    search_surreal_pass_file: str = ""
    search_unity_url: str = ""  # e.g. http://100.91.190.107:8078/api/2.1/unity-catalog
    holdings_api_url: str = ""
    holdings_workbench_token_file: str = ""
    search_b2_key_file: str = ""  # rclone-style ini with the b2 account/key
    search_cache_dir: str = "/var/cache/propria-search"  # local DuckDB copy of the Unity catalog tables (a rebuildable cache)
    # Off (2026-11-13): an in-process cache build is the likely cause of platform-api dying on ovh-app; the owner is
    # choosing where the cache gets built. Off means name/copies/path lookups read the Delta tables directly.
    search_cache_build: bool = False

    # --- Copilot preset prompts (optional JSON override, merged over
    # in-code defaults — see app/service/copilot_presets.py) ---
    copilot_presets_path: str = "/data/copilot/presets.json"

    # --- Hand-marked source units (Sources screen). The catalog's own
    # si.si_atomic_units stays read-only; marks the owner makes by hand are
    # Workbench-owned state in this data-volume file (2026-09-22). ---
    source_unit_marks_path: str = "/data/sources/unit-marks.json"

    # --- Authentication: Traefik forward-auth (oauth2-proxy/Keycloak) trusted-proxy ingress ---
    # Comma-separated CIDRs of trusted proxies (e.g., Traefik). Empty/fail-closed.
    # Only socket peers inside these CIDRs are accepted for protected routes.
    # Invalid/empty config denies all protected traffic — no silent trust.
    trusted_auth_proxy_cidrs: str = ""
    # Explicit testing feature flag. When enabled, a request forwarded by the
    # trusted Traefik peer may authenticate from a configured Tailscale CIDR
    # without the forward-auth login. The flag is off by default in application code.
    tailnet_auth_bypass_enabled: bool = False
    tailnet_auth_bypass_cidrs: str = "100.64.0.0/10"
    # Exact local proxy addresses used by Tailscale Serve's direct loopback
    # mapping. Every entry must be a single-host /32 or /128 network.
    trusted_tailscale_serve_proxy_cidrs: str = ""
    # Explicit Serve app-capability grant for tagged devices. Empty disables
    # device access. Never trust this header outside the exact Serve peer.
    tailscale_device_capability: str = ""
    # Forward-auth header family (one honoured).
    trusted_proxy_identity: str = "authentik"
    # Logto Bearer tokens for machine clients on the Serve or Traefik door. All four settings are required.
    logto_jwt_issuer: str = ""
    logto_jwt_jwks_url: str = ""
    logto_jwt_audience: str = ""
    # JSON object keyed by allowlisted Logto app ID. Each entry carries the existing client_id and subject.
    logto_jwt_client_principals: str = ""

    # --- Imported view (mobile /m): read-only reads of what has been imported ---
    # Its own SELECT-only login (sql/bootstrap/workbench_reader_20261002.sql). Non-secret
    # location only; the password is read from the mounted file on every connection.
    imported_pg_host: str = "100.91.190.107"
    imported_pg_port: int = 5432
    imported_pg_database: str = "platform"
    imported_pg_user: str = "workbench_reader"
    imported_pg_password_file: str = "/run/secrets/workbench-pg-reader"

    # --- App ---
    app_port: int = 8020
    static_dir: str = "/app/static"
    # Compatibility read only: older local .env files may contain this key.
    # The Workbench boundary does not consult or deploy it.
    workbench_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="allow")

    @property
    def search_embed_model(self) -> str:
        return embedding_settings().litellm_model

    @property
    def search_embed_input_type(self) -> str:
        return embedding_settings().input_type("query")

    @property
    def mcp_servers_parsed(self) -> list[dict]:
        """Parse MCP_SERVERS (json) into [{key, label, url, token?}, ...].

        Token resolution order per entry:
        1. A literal "token" already on the entry wins as-is (rare — mostly
           a manual override).
        2. "token_env": the name of an env var holding the bearer, resolved
           via `os.environ` at read time so the raw secret never has to be
           embedded in the MCP_SERVERS JSON literal itself.
        3. Back-compat: the bare CONTEXTFORGE_TOKEN env fills in the
           "contextforge"-keyed entry specifically, when it has neither of
           the above (a pre-C4 MCP_SERVERS literal that predates the
           token_env convention).

        Malformed/non-list JSON degrades to an empty list rather than
        raising. Only ContextForge virtual-server URLs are admitted unless
        the explicit diagnostic bypass is enabled.
        """
        try:
            servers = json.loads(self.mcp_servers)
        except (TypeError, ValueError):
            return []
        if not isinstance(servers, list):
            return []
        from app.config.mcp_diagnostics import admitted_publication

        allowed_servers = []
        for server in servers:
            if not isinstance(server, dict):
                continue
            if not admitted_publication(server, self.mcp_direct_bypass_allowed):
                continue
            if server.get("token"):
                allowed_servers.append(server)
                continue
            token_env = server.get("token_env")
            resolved = os.environ.get(token_env) if token_env else None
            if resolved:
                server["token"] = resolved
            elif server.get("key") == "contextforge" and self.contextforge_token:
                server["token"] = self.contextforge_token
            allowed_servers.append(server)
        return allowed_servers

    @property
    def mcp_server_configuration_errors(self) -> list[dict[str, str]]:
        """Return safe MCP catalog diagnostics without making a rejected door callable."""
        from app.config.mcp_diagnostics import configuration_errors

        return configuration_errors(self.mcp_servers, self.mcp_direct_bypass_allowed)

    @property
    def trusted_auth_proxy_cidrs_parsed(self) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
        """Parse TRUSTED_AUTH_PROXY_CIDRS into a list of IP networks.

        Fail-closed: an empty setting or any malformed CIDR (logged by name) returns
        an empty list, which causes the auth middleware to deny all protected
        traffic. Blank items, trailing commas and host bits are tolerated.
        No silent trust of Docker-wide or tailnet-wide ranges.
        """
        cidrs = []
        for part in self.trusted_auth_proxy_cidrs.split(","):
            part = part.strip()
            if not part:
                continue  # a blank item or trailing comma is ignored, not a lockout
            try:
                cidrs.append(ipaddress.ip_network(part, strict=False))  # host bits (10.1.2.3/8) are masked off
            except ValueError:
                logger.error("TRUSTED_AUTH_PROXY_CIDRS item %r is not an IP network; all protected traffic is denied", part)
                return []
        return cidrs

    @property
    def tailnet_auth_bypass_cidrs_parsed(self) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
        """Parse the feature-gated tailnet testing ranges fail-closed."""
        if not self.tailnet_auth_bypass_cidrs:
            return []
        cidrs = []
        for part in self.tailnet_auth_bypass_cidrs.split(","):
            part = part.strip()
            if not part:
                return []
            try:
                network = ipaddress.ip_network(part, strict=True)
            except ValueError:
                return []
            if not network.subnet_of(ipaddress.ip_network("100.64.0.0/10")):
                return []
            cidrs.append(network)
        return cidrs

    @property
    def trusted_tailscale_serve_proxy_cidrs_parsed(
        self,
    ) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
        """Parse exact trusted Tailscale Serve proxy addresses fail-closed."""
        if not self.trusted_tailscale_serve_proxy_cidrs:
            return []
        cidrs = []
        for part in self.trusted_tailscale_serve_proxy_cidrs.split(","):
            part = part.strip()
            try:
                network = ipaddress.ip_network(part, strict=True)
            except ValueError:
                return []
            if network.num_addresses != 1:
                return []
            cidrs.append(network)
        return cidrs


settings = Settings()
