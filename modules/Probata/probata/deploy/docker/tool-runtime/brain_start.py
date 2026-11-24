"""Launch the complete Brain service only with an explicit Propria profile.

Two hosts use this launcher:
- the standalone Brain app on ovh-files (`deploy/brain.yaml`, owner 2026-11-11 13:11). It starts as root,
  reads its mounted secret files in memory (`load_secret_files`), drops to the `brain` user and listens on
  `BRAIN_LISTEN_HOST` inside its own container;
- the older tool-runtime image on ovh-app, where supervisord already runs it as `brain` on loopback.
"""
import ipaddress
import hashlib
import json
import os
import re
import signal
import sys
from urllib.parse import urlparse

# Namespaces that hold other stores on surreal-case (docs/receipts/2026-11-09-surrealdb-layout.md, 2026-11-10 cleanup).
RESERVED_NAMESPACES = frozenset({
    "analysis", "consignatio", "container_studio", "court_filing_system", "evidence", "intake",
    "main", "probata", "probata_memory", "propria",
})
# LiteLLM route names the Brain may call (owner 2026-11-11 13:57, option B): `brain-extract` is the Brain's own
# route alias (Nemotron 3 Ultra since 2026-11-12, a LiteLLM database route); `default` stays allowed. Anything else is refused.
ALLOWED_MODEL_ROUTES = frozenset({"default", "brain-extract"})
# The process listens on loopback behind the tool-runtime facade, or on every interface inside its own container.
ALLOWED_LISTEN_HOSTS = frozenset({"127.0.0.1", "0.0.0.0"})
# Scopes per bundle key, as the tool-runtime deployment granted them (owner key and operator agents).
BUNDLE_KEYS = (("admin_key", "Propria owner", ["brain:read", "brain:write", "brain:admin", "brain:read_pii",
                                                 "brain:read_media"]),
               ("agent_key", "Propria operator agents", ["brain:read", "brain:write"]))


def enabled(env):
    """Return True when BRAIN_RUNTIME_ENABLED is `true`; refuse any value other than true/false."""
    value = env.get("BRAIN_RUNTIME_ENABLED", "false").lower()
    if value not in {"true", "false"}:
        raise ValueError("BRAIN_RUNTIME_ENABLED must be true or false")
    return value == "true"


def _read_secret(path):
    """Return a secret file's stripped text; raise if it is missing, a directory or empty (never echo it)."""
    if not os.path.isfile(path):
        raise ValueError(f"Secret file {path} is missing or not a regular file")
    with open(path, encoding="utf-8") as stream:
        value = stream.read().strip()
    if not value:
        raise ValueError(f"Secret file {path} is empty")
    return value


def _assign(env, key, value):
    """Set env[key] from a secret file; refuse a different value already set in the environment."""
    if env.get(key, "").strip() and env[key] != value:
        raise ValueError(f"{key} is set both in the environment and by a secret file; keep one source")
    env[key] = value


def load_secret_files(source):
    """Return a copy of `source` with values filled from mounted secret files named by *_FILE settings.

    Inputs (each optional): BRAIN_CREDENTIALS_FILE (bundle written by scripts/brain_runtime_bootstrap.py:
    deployer/caller passwords, admin/agent keys, forget HMAC; needs BRAIN_COMPANY_ID for the API keys),
    BRAIN_B2_CREDENTIALS_FILE (JSON with access_key_id, secret_access_key, endpoint_url, region),
    BRAIN_LITELLM_KEY_FILE, BRAIN_NVIDIA_KEY_FILE. Output: the filled environment. No side effects; values are
    never printed. Pick this over Coolify env values so secrets stay in host files (CHAT-INFRA DoD).
    """
    env = dict(source)
    bundle_path = env.get("BRAIN_CREDENTIALS_FILE", "").strip()
    if bundle_path:
        bundle = json.loads(_read_secret(bundle_path))
        company = env.get("BRAIN_COMPANY_ID", "").strip()
        if not re.fullmatch(r"[a-z0-9_]+", company):
            raise ValueError("BRAIN_COMPANY_ID must be a lowercase safe identifier when BRAIN_CREDENTIALS_FILE is set")
        _assign(env, "SURREALDB_PASSWORD", bundle["deployer_password"])
        _assign(env, "SURREALDB_SCOPED_PASS", bundle["caller_password"])
        _assign(env, "FORGET_HMAC_KEY", bundle["forget_hmac"])
        keys = [{"keyHash": "sha256:" + hashlib.sha256(bundle[field].encode()).hexdigest(), "companyId": company,
                 "name": name, "scopes": scopes} for field, name, scopes in BUNDLE_KEYS]
        # A marked test tenant (Matt 2026-11-24 07:44-07:45: "Get it tested" / "make sure it's all reversible.
        # Don't delete anything."): its own company, so a test never writes into BRAIN_COMPANY_ID's graph. Off
        # unless both BRAIN_TEST_COMPANY_ID and the bundle's test_key are set; removing either turns it off again.
        test_company = env.get("BRAIN_TEST_COMPANY_ID", "").strip()
        if test_company and bundle.get("test_key"):
            if not re.fullmatch(r"[a-z0-9_]*test[a-z0-9_]*", test_company) or test_company == company:
                raise ValueError("BRAIN_TEST_COMPANY_ID must contain 'test' and differ from BRAIN_COMPANY_ID")
            keys.append({"keyHash": "sha256:" + hashlib.sha256(bundle["test_key"].encode()).hexdigest(),
                         "companyId": test_company, "name": "Propria test tenant",
                         "scopes": ["brain:read", "brain:write", "brain:admin", "brain:read_pii"]})
        _assign(env, "BRAIN_API_KEYS", json.dumps(keys))
    b2_path = env.get("BRAIN_B2_CREDENTIALS_FILE", "").strip()
    if b2_path:
        b2 = json.loads(_read_secret(b2_path))
        _assign(env, "EVIDENCE_S3_ACCESS_KEY_ID", b2["access_key_id"])
        _assign(env, "EVIDENCE_S3_SECRET_ACCESS_KEY", b2["secret_access_key"])
        _assign(env, "EVIDENCE_S3_ENDPOINT", b2["endpoint_url"])
        _assign(env, "EVIDENCE_S3_REGION", b2["region"])
    for setting, key in (("BRAIN_LITELLM_KEY_FILE", "OPENAI_API_KEY"), ("BRAIN_NVIDIA_KEY_FILE", "NVIDIA_API_KEY")):
        path = env.get(setting, "").strip()
        if path:
            _assign(env, key, _read_secret(path))
    return env


def _storage_env(env):
    """Validate the Brain's blob-store settings: S3-compatible (B2) or the SurrealFS DAV bridge; never local disk."""
    scheme = env.get("EVIDENCE_STORAGE_SCHEME", "")
    if scheme == "s3":
        # Owner 2026-11-11: files the Brain stores go to B2 under vault/propria-containers/.brain, not server disk.
        missing = [key for key in ("EVIDENCE_S3_BUCKET", "EVIDENCE_S3_PREFIX", "EVIDENCE_S3_ENDPOINT", "EVIDENCE_S3_REGION",
                                   "EVIDENCE_S3_ACCESS_KEY_ID", "EVIDENCE_S3_SECRET_ACCESS_KEY")
                   if not env.get(key, "").strip()]
        if missing:
            raise ValueError("Brain S3 storage configuration missing: " + ", ".join(missing))
        prefix = env["EVIDENCE_S3_PREFIX"]
        if (not re.fullmatch(r"[A-Za-z0-9._/-]+", prefix) or prefix.startswith("/") or prefix.endswith("/")
                or ".." in prefix.split("/") or "" in prefix.split("/")):
            raise ValueError("EVIDENCE_S3_PREFIX must be a relative key prefix such as vault/propria-containers/.brain")
        endpoint = urlparse(env["EVIDENCE_S3_ENDPOINT"])
        if endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or endpoint.password:
            raise ValueError("EVIDENCE_S3_ENDPOINT must be an explicit https endpoint without credentials")
        return
    if scheme == "surrealfs":
        for key in ("EVIDENCE_SURREALFS_DAV_URL", "EVIDENCE_SURREALFS_DAV_PASSWORD"):
            if not env.get(key, "").strip():
                raise ValueError("Brain explicit configuration missing: " + key)
        dav = urlparse(env["EVIDENCE_SURREALFS_DAV_URL"])
        if (dav.scheme not in {"http", "https"} or not dav.hostname or dav.username or dav.password
                or dav.query or dav.fragment or dav.path.rstrip("/") != "/surrealfs-dav"):
            raise ValueError("SurrealFS DAV URL must be an explicit http(s) /surrealfs-dav endpoint")
        if any(char in env["EVIDENCE_SURREALFS_DAV_PASSWORD"] for char in "\r\n"):
            raise ValueError("Invalid SurrealFS DAV password")
        return
    raise ValueError("Brain storage must be s3 (B2) or surrealfs; local disk is refused")


def runtime_env(source):
    """Return the validated environment the Brain process runs with; raise ValueError on any unsafe setting.

    Pure: no file or network access. Forces the owner rules (no redaction, keep every candidate, no local NLI
    model, API role with workers paused) and the listen address from BRAIN_LISTEN_HOST/BRAIN_LISTEN_PORT
    (defaults 127.0.0.1:8091).
    """
    env = dict(source)
    required = ["BRAIN_RUNTIME_PROFILE", "BRAIN_SCHEMA_BOOTSTRAP_ENABLED", "SURREALDB_URL",
                "SURREALDB_NAMESPACE", "SURREALDB_SYSTEM_DATABASE", "SURREALDB_TENANT_PREFIX",
                "SURREALDB_USERNAME", "SURREALDB_PASSWORD", "SURREALDB_SCOPED_USER",
                "SURREALDB_SCOPED_PASS", "FORGET_HMAC_KEY", "BRAIN_API_KEYS", "OPENAI_API_KEY", "OPENAI_BASE_URL",
                "OPENAI_CHAT_MODEL", "NVIDIA_API_KEY", "NVIDIA_BASE_URL", "EMBEDDER_PROVIDER", "EVIDENCE_STORAGE_SCHEME"]
    missing = [key for key in required if not env.get(key, "").strip()]
    if missing:
        raise ValueError("Brain explicit configuration missing: " + ", ".join(missing))
    if env["BRAIN_RUNTIME_PROFILE"] != "propria-hosted-v1":
        raise ValueError("BRAIN_RUNTIME_PROFILE must be propria-hosted-v1")
    if env["BRAIN_SCHEMA_BOOTSTRAP_ENABLED"] != "true":
        raise ValueError("Brain applies upstream migrations; BRAIN_SCHEMA_BOOTSTRAP_ENABLED must be true")
    endpoint = urlparse(env["SURREALDB_URL"])
    if endpoint.scheme not in {"http", "https", "ws", "wss"} or not endpoint.hostname or endpoint.hostname in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("SURREALDB_URL must explicitly select a hosted remote endpoint")
    try:
        address = ipaddress.ip_address(endpoint.hostname)
    except ValueError:
        address = None
    if (address is not None and (address.is_loopback or address.is_unspecified)) or endpoint.hostname.endswith(".localhost"):
        raise ValueError("SURREALDB_URL must select a remote host")
    if endpoint.username or endpoint.password:
        raise ValueError("Use separate SurrealDB credential variables")
    # The Brain owns a clean namespace of its own (owner 2026-11-11 11:07; placeholder name `brain` until the
    # Brain is renamed). Never share a namespace that holds another store's data.
    if not re.fullmatch(r"[a-zA-Z0-9_]+", env["SURREALDB_NAMESPACE"]):
        raise ValueError("SURREALDB_NAMESPACE must be a safe identifier")
    if env["SURREALDB_NAMESPACE"] in RESERVED_NAMESPACES:
        raise ValueError("The Brain needs its own namespace, not one that holds another store")
    for key in ("SURREALDB_SYSTEM_DATABASE", "SURREALDB_TENANT_PREFIX"):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", env[key]):
            raise ValueError(key + " must be a safe identifier")
    if env["SURREALDB_SYSTEM_DATABASE"] == "system" or env["SURREALDB_TENANT_PREFIX"] == "co_":
        raise ValueError("Select distinctive Brain system database and tenant prefix")
    if env["SURREALDB_SYSTEM_DATABASE"].startswith(env["SURREALDB_TENANT_PREFIX"]):
        raise ValueError("System database overlaps tenant prefix")
    if env["SURREALDB_USERNAME"].lower() == "root":
        raise ValueError("Use a namespace-scoped owner, never root credentials")
    # Model calls go through the LiteLLM proxy (owner 2026-10-31); callers name a LiteLLM route, never a provider model.
    llm = urlparse(env["OPENAI_BASE_URL"])
    if (llm.scheme not in {"http", "https"} or not llm.hostname or llm.username or llm.password
            or llm.query or llm.fragment or llm.path.rstrip("/") != "/v1"):
        raise ValueError("OPENAI_BASE_URL must be the LiteLLM proxy's explicit http(s) /v1 endpoint")
    model = env["OPENAI_CHAT_MODEL"]
    if model not in ALLOWED_MODEL_ROUTES:
        raise ValueError("Name a LiteLLM route (default or brain-extract); the proxy chooses the provider model")
    if any(env.get(key) for key in ("OPENAI_FALLBACK_API_KEY", "OPENAI_FALLBACK_BASE_URL")):
        raise ValueError("Paid/fallback OpenAI provider configuration is prohibited")
    if env["EMBEDDER_PROVIDER"] != "nvidia" or env["NVIDIA_BASE_URL"] != "https://integrate.api.nvidia.com/v1":
        raise ValueError("Configure the explicit NVIDIA embedding provider")
    for key in ("AGENT_QA_MODEL", "AGGREGATE_COMPOSER_MODEL", "ARC_COMPOSER_MODEL",
                "DREAMS_CORROBORATE_MODEL", "DREAMS_RESOLVE_MODEL",
                "DREAMS_SUMMARY_MODEL", "ENTITY_JUDGE_MODEL", "MAPPING_ASSISTANT_MODEL",
                "MULTI_HOP_PLANNER_MODEL", "PREDICATE_IDENTITY_MODEL", "PREDICATE_SEMANTICS_MODEL",
                "RETRIEVAL_VERIFIER_MODEL", "SCENES_BELIEF_MODEL", "SCENES_ENRICH_MODEL",
                "SEARCH_RERANKER_MODEL", "SYNTHESIZE_MODEL",
                "WINDOW_DERIVER_MODEL"):
        env[key] = model
    if env["SURREALDB_SCOPED_USER"] != "brain_caller":
        raise ValueError("Upstream migration owns brain_caller; verify that namespace identity before bootstrap")
    _storage_env(env)
    keys = json.loads(env["BRAIN_API_KEYS"])
    if not isinstance(keys, list) or not keys:
        raise ValueError("BRAIN_API_KEYS must explicitly configure at least one authenticated caller")
    host = env.get("BRAIN_LISTEN_HOST", "127.0.0.1")
    if host not in ALLOWED_LISTEN_HOSTS:
        raise ValueError("BRAIN_LISTEN_HOST must be 127.0.0.1 (behind a facade) or 0.0.0.0 (own container)")
    port = env.get("BRAIN_LISTEN_PORT", "8091")
    if not port.isdigit() or not 1024 <= int(port) <= 65535:
        raise ValueError("BRAIN_LISTEN_PORT must be an unprivileged TCP port")
    # Keep the native HTTP service responsive while background processing is deferred.
    # API role retains HTTP ingestion routes; queued jobs wait until an explicit worker is resumed.
    env.update(HOST=host, PORT=port, NODE_ENV="production",
               PROCESS_ROLE="api", WORKER_LOOP_ENABLED="0",
               JOB_WORKER_POOL_SIZE="0", JOBS_QUEUE_MODE="enqueue",
               EMBEDDING_SPACE_TRACKING="1",
               # Owner rules: no redaction (2026-11-01); claims accumulate, never deleted (ADR-0052/D-054).
               PII_REDACTION_ENABLED="0", CANDIDATE_RETENTION_DAYS="0",
               # Nothing reaches the graph unreviewed (owner E4, 2026-11-16; B3 hold-for-review):
               # candidates wait for POST /v1/documents/:id/review. Claude Code · Opus 5.5 · 2026-11-16.
               CANDIDATE_HOLD_FOR_REVIEW="1",
               # No in-process local NLI model on the shared host.
               CHAT_ROUTE_NLI_ENABLED="false",
               SURREALDB_AUTH_LEVEL="namespace", TRANSFORMERS_CACHE="/opt/brain/.cache",
               HF_HOME="/opt/brain/.cache", XDG_CACHE_HOME="/opt/brain/.cache")
    return env


def drop_privileges(user="brain"):
    """When running as root, switch to `user` (its uid, gid and home) before exec; no-op otherwise."""
    if os.geteuid() != 0:
        return
    import pwd  # POSIX-only; imported here so the unit tests also run on the Windows desktop

    record = pwd.getpwnam(user)
    os.setgroups([])
    os.setgid(record.pw_gid)
    os.setuid(record.pw_uid)
    os.environ["HOME"] = record.pw_dir


def main():
    """Validate settings, read secret files, drop root and exec node; idle forever when the Brain is disabled."""
    try:
        if not enabled(os.environ):
            print("Brain disabled (BRAIN_RUNTIME_ENABLED=false)", flush=True)
            signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
            while True:
                signal.pause()
        env = runtime_env(load_secret_files(os.environ))
    except (ValueError, TypeError, KeyError) as exc:
        print("Brain configuration rejected: " + str(exc), file=sys.stderr, flush=True)
        return 78
    drop_privileges()
    env["HOME"] = os.environ.get("HOME", env.get("HOME", "/opt/brain"))
    os.execve("/usr/local/bin/node", ["node", "/opt/brain/dist/main.js"], env)


if __name__ == "__main__":
    sys.exit(main())
