# After changing project.LITELLM_API_KEY in Coolify, deploy the MCP runtime
# and run this from an authorized administrator workstation. No key argument.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$GatewayHost,
    [Parameter(Mandatory)][string]$WorkerHost,
    [Parameter(Mandatory)][string]$IdentityFile,
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
$sshArgs = @('-T','-o','BatchMode=yes','-i',$IdentityFile)
$mode = if ($Check) { 'check' } else { 'apply' }
$providerUrl = @'
from mcpgateway.db import SessionLocal, LLMProvider
from urllib.parse import urlsplit
with SessionLocal() as db:
    url = db.query(LLMProvider).filter_by(name="LiteLLM").one().api_base
    endpoint = urlsplit(url)
    if endpoint.hostname != "litellm" or endpoint.path.rstrip("/") != "/v1" or endpoint.username:
        raise SystemExit("Check the gateway private network alias")
    print(url)
'@
$internal = $providerUrl | ssh @sshArgs $GatewayHost 'docker exec -i ry33x0nfx2xqetjtd4b91yut-contextforge-1 python -'
if ($LASTEXITCODE -or $internal -isnot [string] -or $internal -notmatch '^https?://litellm(:[0-9]+)?/v1/?$') {
    throw 'Invalid internal provider URL'
}
# Only accept the deployed inference variable. Validate the key against the
# private proxy before distributing it to services with file/DB-only readers.
$read = @'
import os, json, urllib.request
key = os.environ["LITELLM_WORKSPACE_KEY"]
req = urllib.request.Request("__PRIVATE_URL__".rstrip("/").removesuffix("/v1") + "/key/info", headers={"Authorization": "Bearer " + key})
with urllib.request.urlopen(req, timeout=10) as r:
    info = json.load(r)["info"]
if info["key_alias"] != "propria-inference" or not info["models"] or info.get("blocked"):
    raise SystemExit("Expected the scoped inference key")
print(key)
'@
$secret = $read.Replace('__PRIVATE_URL__',$internal) | ssh @sshArgs $GatewayHost 'docker exec -i 9vibbp7vxp3azn3kk3xqdzm1-mcp-runtime-1 python3 -'
if ($LASTEXITCODE -or $secret -isnot [string] -or $secret -notmatch '^sk-[\w-]+$') {
    throw 'Cannot verify the deployed Coolify reference'
}
function Sync-InferenceConsumer([string]$Remote,[string]$Command,[string]$Code) {
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Code.Replace('__PRIVATE_URL__',$internal)))
    $secret | ssh @sshArgs $Remote "$Command -c 'import base64;exec(base64.b64decode(`"$encoded`"))' $mode"
    if ($LASTEXITCODE) { throw "Inference configuration failed on $Remote" }
}
try {
    Sync-InferenceConsumer $GatewayHost 'docker exec -i ry33x0nfx2xqetjtd4b91yut-contextforge-1 python' @'
import sys, os, httpx
from mcpgateway.db import SessionLocal, LLMProvider
from mcpgateway.utils.services_auth import decode_auth
key = sys.stdin.readline().strip()
def mismatches():
    with SessionLocal() as db:
        rows = db.query(LLMProvider).filter(LLMProvider.name.in_(["LiteLLM", "Nvidia"])).all()
        if len(rows) != 2 or any(p.api_base != "__PRIVATE_URL__" for p in rows):
            raise SystemExit("Check the two private provider URLs")
        return [p.id for p in rows if decode_auth(p.api_key)["api_key"] != key]
changed = mismatches()
if changed and sys.argv[1] == "apply":
    with httpx.Client(base_url="http://127.0.0.1:4444/v1/", timeout=20) as api:
        auth = api.post("auth/login", json={"email": os.environ["PLATFORM_ADMIN_EMAIL"],
                                           "password": os.environ["PLATFORM_ADMIN_PASSWORD"]})
        auth.raise_for_status()
        api.headers["Authorization"] = "Bearer " + auth.json()["access_token"]
        for provider in changed:
            api.patch(f"llm/providers/{provider}", json={"api_key":key}).raise_for_status()
if mismatches():
    raise SystemExit("Provider credential mismatch")
print("ContextForge providers verified")
'@
    Sync-InferenceConsumer $WorkerHost 'python3' @'
import os, sys, stat, json, subprocess
from pathlib import Path
from urllib.parse import urlsplit
key = sys.stdin.buffer.readline().strip()
home = Path("/data/probata/volumes/devbox/home")
url = subprocess.check_output(["docker", "exec", "propria-platform-api", "printenv", "LITELLM_BASE_URL"]).strip()
target = urlsplit(url.decode())
if target.scheme != "https" or not target.hostname or target.path.rstrip("/") != "/v1":
    raise SystemExit("Expected the project's private LiteLLM HTTPS URL")
for output in [Path("/data/probata/volumes/devbox/root/.local/libexec/litellm-url"),
               home / ".config/propria/litellm-url"]:
    if sys.argv[1] == "apply" and (not output.exists() or output.read_bytes().strip() != url):
        with os.fdopen(os.open(output, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), "wb") as stream:
            if home in output.parents:
                user = home.stat()
                os.fchown(stream.fileno(), user.st_uid, user.st_gid)
            stream.write(url + b"\n")
    if output.read_bytes().strip() != url:
        raise SystemExit("Devbox URL mismatch")
paths = [Path("/data/probata/secrets/search/litellm-key"),
         Path("/data/probata/secrets/intake-engine/litellm-api-key"),
         home / ".codex/litellm-gateway.key"]
for path in paths:
    if not stat.S_ISREG(path.lstat().st_mode):
        raise SystemExit("Expected existing regular credential files")
for path in paths:
    if sys.argv[1] == "apply":
        # A bind mount stays on its existing inode. Preserve its service owner.
        with path.open("r+b", buffering=0) as stream:
            os.fchmod(stream.fileno(), 0o600)
            if stream.read().strip() != key:
                stream.seek(0)
                stream.write(key + b"\n")
                stream.truncate()
                os.fsync(stream.fileno())
    if path.read_bytes().strip() != key or stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise SystemExit("File credential mismatch")
print("Platform API, Proffer and devbox readers verified")
auth = home / ".local/share/opencode-worker/data/opencode/auth.json"
def worker_matches():
    return json.loads(auth.read_text())["propria"]["key"].encode() == key
if not worker_matches() and sys.argv[1] == "apply":
    # The installed supervisor refreshes its own auth cache from the shared file.
    subprocess.run(["systemctl", "restart", "propria-opencode-worker.service"], check=True)
    import time
    for attempt in range(30):
        if worker_matches():
            break
        time.sleep(1)
if not worker_matches():
    raise SystemExit("OpenCode worker must reload its inference key")
print("OpenCode worker credential verified")
'@
} finally {
    Remove-Variable secret -ErrorAction SilentlyContinue
}
