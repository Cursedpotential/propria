"""Install and verify the exact seven reviewed Brain packs; no model or corpus calls.

Run remotely as authorized root via sudo python3 - --pack-dir /home/ubuntu/<pack-input>
with this script supplied on STDIN. Parent copies the seven JSON files into that
explicit directory. Files are pinned by SHA-256 below. Secrets stay on ovh-files.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

BASE = "http://100.72.169.40:8090/brain"
CREDENTIALS = Path("/data/probata/secrets/brain-runtime/credentials.json")
EXPECTED = [{'file': 'chat-memory.pack.json', 'id': 'chat_memory', 'version': '0.1.1', 'predicateCount': 159, 'fileSha256': '002b9c77be037f7ba3eef77a2cf32f5cffb7ffaf5d5bf4a0144d5fb7b5c13d39', 'checksum': '07492d6fc5573d1701f0e9d02baed0eff19c820707f876f27e43a5d80e03ca75'}, {'file': 'file-memory.pack.json', 'id': 'file_memory', 'version': '0.4.1', 'predicateCount': 5, 'fileSha256': 'f569610d3faa148e3142a737bb04805c073fab8a2792337792c1806401a47e96', 'checksum': '35fd3858528cdcee4ff6cff7ccdde81ccaebe3c06b8a24659b44d29a6724afda'}, {'file': 'legal.pack.json', 'id': 'legal', 'version': '0.4.1', 'predicateCount': 5, 'fileSha256': 'c3e6af7c052446650640504fc2687b09a2d7d034214431c7a049c54b44b8863c', 'checksum': 'ec0b6b81de47b69dcc4df50baae5644bc4f65c4d60aba8f02326a134d04584d1'}, {'file': 'mail-memory.pack.json', 'id': 'mail_memory', 'version': '0.1.1', 'predicateCount': 5, 'fileSha256': '557f095e5cb6e5bc2bbef1d6ee0f8b96ede321beda01ba4abb1d481fbce639c8', 'checksum': 'df60c975732617d699844060d47c65eb813c38a97abce1e06b6fd02f9f9c7fc0'}, {'file': 'relationship.pack.json', 'id': 'relationship', 'version': '0.2.1', 'predicateCount': 118, 'fileSha256': '643dc40855fff93a5169521a145871d0487bfa16f16cf67b29bc392a69a0eac1', 'checksum': '30ac04bfe48bfd254566f8e5aa0e280fec711a8c664c01e1614a50ed5392cd1e'}, {'file': 'web-memory.pack.json', 'id': 'web_memory', 'version': '0.3.1', 'predicateCount': 5, 'fileSha256': '61c6ac97b709deb8425ac9e489bd9c3931f0266d69c16b12d2e5a8594c90a8ce', 'checksum': '1c0701a89085be59afff226ea2c3206820d66c20e59b02ee6512a49dcd062b85'}, {'file': 'ai-chat.pack.json', 'id': 'ai_chat', 'version': '0.1.0', 'predicateCount': 17, 'fileSha256': '982f0a3b917b98f6c184e4aa998ad12f86e75c7239a659f7492917ceb283e8d6', 'checksum': 'e2433a6c888c204c2a598322469aa4ff06fb58905ada0dae8273439e9e95551b'}]

class SafeFailure(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SafeFailure("Brain redirect refused")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", required=True, type=Path)
    args = parser.parse_args()
    directory = args.pack_dir.resolve(strict=True)
    if not directory.is_dir():
        raise SafeFailure("Pack input must be an existing directory")
    # Validate ALL inputs before performing the first write.
    manifests = []
    for entry in EXPECTED:
        path = (directory / entry["file"]).resolve(strict=True)
        if path.parent != directory:
            raise SafeFailure("Pack input escaped the declared directory")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["fileSha256"]:
            raise SafeFailure("Reviewed pack input checksum mismatch: " + entry["id"])
        manifest = json.loads(raw)
        if manifest.get("id") != entry["id"] or manifest.get("version") != entry["version"]:
            raise SafeFailure("Pack identity/version mismatch")
        manifests.append(manifest)
    if CREDENTIALS.is_symlink() or not CREDENTIALS.is_file():
        raise SafeFailure("Protected credential file is absent or a symlink")
    if stat.S_IMODE(CREDENTIALS.stat().st_mode) & 0o077:
        raise SafeFailure("Credential file has group/world permissions")
    key = json.loads(CREDENTIALS.read_text())["admin_key"]
    if not isinstance(key, str) or not key or any(c in key for c in "\r\n"):
        raise SafeFailure("Invalid protected Brain admin credential")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    def request(method, payload=None):
        body = None if payload is None else json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        req = Request(BASE + "/v1/admin/packs", data=body, method=method,
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with opener.open(req, timeout=60) as response:
                result = json.load(response)
        except HTTPError as exc:
            status = exc.code
            exc.close()
            raise SafeFailure("Brain pack request failed HTTP " + str(status)) from None
        except (URLError, TimeoutError, OSError):
            raise SafeFailure("Brain pack endpoint is unavailable") from None
        if not isinstance(result, dict):
            raise SafeFailure("Brain returned an unexpected response shape")
        return result
    for entry, manifest in zip(EXPECTED, manifests):
        response = request("POST", {"manifest": manifest, "expectedChecksum": entry["checksum"],
                                   "acceptSources": True, "acceptModalities": True})
        if any(response.get(k) != entry[k] for k in ("version", "checksum")) or response.get("packId") != entry["id"]:
            raise SafeFailure("Native install identity/checksum mismatch: " + entry["id"])
        # Deliberately allowlist public output: never print webhookSecret or full native bodies.
        print(json.dumps({"phase": "installed", "packId": response["packId"], "version": response["version"],
                          "checksum": response["checksum"], "predicatesSeeded": response.get("predicatesSeeded")}), flush=True)
    response = request("GET")
    installed = response.get("installed")
    if not isinstance(installed, list):
        raise SafeFailure("Native installed-pack list is missing")
    for entry in EXPECTED:
        matches = [row for row in installed if row.get("packId") == entry["id"]]
        if len(matches) != 1 or any(matches[0].get(k) != entry[k] for k in ("version", "checksum", "predicateCount")):
            raise SafeFailure("Installed pack readback mismatch: " + entry["id"])
        print(json.dumps({"phase": "verified", **{k: matches[0][k] for k in ("packId", "version", "checksum", "predicateCount")}}), flush=True)
    print(json.dumps({"status": "PASS", "packsVerified": 7, "corpusImportPerformed": False}), flush=True)

if __name__ == "__main__":
    try:
        main()
    except SafeFailure as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}), file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        # Credential/body/path content is never rendered through a traceback.
        print(json.dumps({"status": "FAIL", "errorType": type(exc).__name__}), file=sys.stderr)
        sys.exit(1)
