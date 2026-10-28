"""Exercise real authenticated placement, workspace retry/reopen and exact original return.

Inputs: retained synthetic registration plus existing machine-client credential file.
Outputs: exclusive-create receipt containing refs, byte hashes and actual HTTP outcomes.
Effects: writes only the separately assigned fixture database/B2 prefix/workspace through
real application APIs. No HTTP substitutions, extraction, legal adoption or production claim.
"""

import hashlib
import json
import time
from pathlib import Path
from urllib.parse import quote

import httpx

ROOT = Path("/var/tmp/propria-pivot-20261028/coexistence")
BASE = "http://127.0.0.1:18800"
CALLS = []
PROGRESS = {}


def run():
    """Run one bounded synthetic journey with the existing signed machine identity.

    Inputs: exact fixture files. Output: retained JSON receipt. Effects: authenticated API
    calls only; run once after reviewed runner admission, never against a production URL.
    """
    started = time.monotonic()
    values = {}
    for line in Path("/data/probata/secrets/devbox/authentik-machine.env").read_text().splitlines():
        name, separator, value = line.partition("=")
        if separator and name.startswith("AUTHENTIK_"):
            values[name] = value.strip().strip('"').strip("'")
    with httpx.Client(timeout=10, follow_redirects=False) as auth:
        response = auth.post(
            values["AUTHENTIK_TOKEN_URL"],
            data={
                "grant_type": "client_credentials",
                "client_id": values["AUTHENTIK_CLIENT_ID"],
                "username": values["AUTHENTIK_USERNAME"],
                "password": values["AUTHENTIK_APP_PASSWORD"],
                "scope": "openid profile",
            },
        )
        if response.status_code != 200:
            raise RuntimeError("fixture machine authentication unavailable")
        token = response.json()["access_token"]
    calls = CALLS
    with httpx.Client(
        base_url=BASE,
        headers={"Authorization": "Bearer " + token},
        timeout=70,
        follow_redirects=False,
    ) as client:

        def call(method, path, body=None, statuses=(200,)):
            if time.monotonic() - started > 600:
                raise RuntimeError("fixture journey deadline reached")
            response = client.request(method, path, **({"json": body} if body is not None else {}))
            entry = {"method": method, "path": path, "status": response.status_code}
            calls.append(entry)
            if response.status_code not in statuses:
                # Fixture API responses only: never record the identity-provider token response.
                entry["error_response"] = response.text[:4096]
                raise RuntimeError(f"fixture API {method} {path} returned {response.status_code}")
            return response

        raw = json.loads((ROOT / "registration.json").read_text())
        raw.pop(
            "identity_verified", None
        )  # Server determines this; RegisterUnit forbids caller assertions.
        unit = call("POST", "/api/proffer/placement/units", raw, (201,)).json()
        PROGRESS["registered_unit"] = unit
        assert unit["identity_verified"] is True and isinstance(unit["revision"], str)
        operation = "pivot-fixture-689b-operation-v1"
        plan = {
            "operation_id": operation,
            "unit_id": unit["unit_id"],
            "content_version": unit["content_version"],
            "member_revision": unit["member_revision"],
            "expected_revision": unit["revision"],
        }
        PROGRESS["plan"] = call("POST", "/api/proffer/placement/plans", plan, (201,)).json()
        PROGRESS["dispatch"] = call("POST", f"/api/proffer/placement/operations/{operation}/execute").json()
        deadline = time.monotonic() + 240
        while True:
            status = call("GET", f"/api/proffer/placement/operations/{operation}").json()
            PROGRESS["operation"] = status
            if status.get("receipt_id"):
                break
            if time.monotonic() > deadline:
                raise RuntimeError("fixture placement did not finalize before deadline")
            time.sleep(1)
        receipt_id = status["receipt_id"]
        receipt = call("GET", f"/api/proffer/placement/receipts/{receipt_id}").json()
        PROGRESS["receipt"] = receipt
        unit = call("GET", f"/api/proffer/placement/units/{unit['unit_id']}").json()
        path = f"/api/proffer/workspaces/units/{unit['unit_id']}/revisions/{unit['revision']}"
        query = f"receipt_id={quote(receipt_id, safe='')}&mode=LIVE"
        workspace = call("POST", path + "?" + query).json()
        PROGRESS["workspace"] = workspace
        reopened = call("GET", path + "?" + query).json()
        retried = call("POST", path + "?" + query).json()
        assert workspace == reopened == retried
        originals = []
        for member in raw["members"]:
            original_path = (
                path + "/original?" + query + "&member_id=" + quote(member["member_id"], safe="")
            )
            response = call("GET", original_path)
            digest = hashlib.sha256(response.content).hexdigest()
            assert digest == member["sha256"] and len(response.content) == member["bytes"]
            partial = client.get(original_path, headers={"Range": "bytes=0-9"})
            calls.append({"method": "GET", "path": original_path, "range": "bytes=0-9",
                          "status": partial.status_code, "content_range": partial.headers.get("content-range")})
            assert partial.status_code == 206 and partial.content == response.content[:10]
            originals.append(
                {
                    "member_id": member["member_id"],
                    "sha256": digest,
                    "bytes": len(response.content),
                    "range_status": partial.status_code,
                }
            )
        call(
            "POST",
            path + "?receipt_id=" + quote(receipt_id, safe="") + "&mode=DEV",
            statuses=(409,),
        )
        result = {
            "scope": "real placement and workspace only; extraction/adoption/browser not claimed",
            "unit": unit,
            "receipt": receipt,
            "workspace": workspace,
            "originals": originals,
            "calls": calls,
            "progress": PROGRESS,
            "duration_seconds": time.monotonic() - started,
        }
        return result


if __name__ == "__main__":
    # Reserve the unique receipt before authentication or any mutation; never overwrite a run.
    with (ROOT / "api-journey-receipt.json").open("x", encoding="utf-8") as stream:
        try:
            result = run()
        except Exception as error:
            json.dump(
                {"status": "failed", "error_type": type(error).__name__, "message": str(error)[:2048],
                 "calls": CALLS, "progress": PROGRESS},
                stream,
                indent=2,
            )
            print("fixture journey failed; safe receipt and originals retained")
            raise SystemExit(1) from None
        json.dump({"status": "passed", **result}, stream, indent=2)
        print("real fixture API journey passed; retained receipt written")
