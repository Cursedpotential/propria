"""Launch the complete Brain service only with an explicit Propria profile."""
import ipaddress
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


def enabled(env):
    value = env.get("BRAIN_RUNTIME_ENABLED", "false").lower()
    if value not in {"true", "false"}:
        raise ValueError("BRAIN_RUNTIME_ENABLED must be true or false")
    return value == "true"


def runtime_env(source):
    env = dict(source)
    required = ["BRAIN_RUNTIME_PROFILE", "BRAIN_SCHEMA_BOOTSTRAP_ENABLED", "SURREALDB_URL",
                "SURREALDB_NAMESPACE", "SURREALDB_SYSTEM_DATABASE", "SURREALDB_TENANT_PREFIX",
                "SURREALDB_USERNAME", "SURREALDB_PASSWORD", "SURREALDB_SCOPED_USER",
                "SURREALDB_SCOPED_PASS", "FORGET_HMAC_KEY", "BRAIN_API_KEYS", "OPENAI_API_KEY", "OPENAI_BASE_URL",
                "OPENAI_CHAT_MODEL", "NVIDIA_API_KEY", "NVIDIA_BASE_URL", "EMBEDDER_PROVIDER", "EVIDENCE_STORAGE_SCHEME",
                "EVIDENCE_SURREALFS_DAV_URL", "EVIDENCE_SURREALFS_DAV_PASSWORD"]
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
    # Model calls go through the LiteLLM proxy (owner 2026-10-31); callers name the route `default`.
    llm = urlparse(env["OPENAI_BASE_URL"])
    if (llm.scheme not in {"http", "https"} or not llm.hostname or llm.username or llm.password
            or llm.query or llm.fragment or llm.path.rstrip("/") != "/v1"):
        raise ValueError("OPENAI_BASE_URL must be the LiteLLM proxy's explicit http(s) /v1 endpoint")
    model = env["OPENAI_CHAT_MODEL"]
    if model != "default":
        raise ValueError("Name the LiteLLM route `default`; the proxy chooses the provider model")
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
    if env["EVIDENCE_STORAGE_SCHEME"] != "surrealfs":
        raise ValueError("Propria evidence storage must use surrealfs")
    dav = urlparse(env["EVIDENCE_SURREALFS_DAV_URL"])
    if (dav.scheme not in {"http", "https"} or not dav.hostname or dav.username or dav.password
            or dav.query or dav.fragment or dav.path.rstrip("/") != "/surrealfs-dav"):
        raise ValueError("SurrealFS DAV URL must be an explicit http(s) /surrealfs-dav endpoint")
    if any(char in env["EVIDENCE_SURREALFS_DAV_PASSWORD"] for char in "\r\n"):
        raise ValueError("Invalid SurrealFS DAV password")
    keys = json.loads(env["BRAIN_API_KEYS"])
    if not isinstance(keys, list) or not keys:
        raise ValueError("BRAIN_API_KEYS must explicitly configure at least one authenticated caller")
    # Keep the native HTTP service responsive while background processing is deferred.
    # API role retains HTTP ingestion routes; queued jobs wait until an explicit worker is resumed.
    env.update(HOST="127.0.0.1", PORT="8091", NODE_ENV="production",
               PROCESS_ROLE="api", WORKER_LOOP_ENABLED="0",
               JOB_WORKER_POOL_SIZE="0", JOBS_QUEUE_MODE="enqueue",
               EMBEDDING_SPACE_TRACKING="1",
               # Owner rules: no redaction (2026-11-01); claims accumulate, never deleted (ADR-0052/D-054).
               PII_REDACTION_ENABLED="0", CANDIDATE_RETENTION_DAYS="0",
               # No in-process local NLI model on the shared host.
               CHAT_ROUTE_NLI_ENABLED="false",
               SURREALDB_AUTH_LEVEL="namespace", TRANSFORMERS_CACHE="/opt/brain/.cache",
               HF_HOME="/opt/brain/.cache", XDG_CACHE_HOME="/opt/brain/.cache")
    return env


def main():
    try:
        if not enabled(os.environ):
            print("Brain disabled (BRAIN_RUNTIME_ENABLED=false)", flush=True)
            signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
            while True:
                signal.pause()
        env = runtime_env(os.environ)
    except (ValueError, TypeError) as exc:
        print("Brain configuration rejected: " + str(exc), file=sys.stderr, flush=True)
        return 78
    os.execve("/usr/local/bin/node", ["node", "/opt/brain/dist/main.js"], env)


if __name__ == "__main__":
    sys.exit(main())
