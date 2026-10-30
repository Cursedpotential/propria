"""Verify canonical reader routes against existing hosted context and object storage.

Run on an existing VPS/backend container with an explicitly authorized existing
fixture selection. No mocks, dependency overrides, fixture writes, schema creation,
deletion or new services are used. Printed evidence contains counts/digests only.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from casebible_index.context.sources import PinnedSourceReader
from casebible_index.investigation.context_reader import canonical_selection


def digest(value) -> str:
    """Hash actual verification values without printing private source content.

    Inputs: native JSON or provider bytes. Outputs: SHA-256. Effects: none;
    choose for compact verification evidence instead of logging source bodies.
    """
    raw = (
        value
        if isinstance(value, bytes)
        else json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    )
    return hashlib.sha256(raw).hexdigest()


def check(condition: bool, label: str) -> None:
    """Fail one live verification check without leaking compared private values.

    Inputs: actual predicate and safe label. Outputs: none. Effects: raises a
    concise assertion on failure; no assertion is converted into successful proof.
    """
    if not condition:
        raise AssertionError(label)


async def verify(args) -> dict:
    """Read the actual HTTP routes and independently compare their canonical storage.

    Inputs: existing service URL/token file and authorized exact fixture refs.
    Outputs: bounded check names/counts/digests. Effects: existing DB/HTTP/object
    reads only; no processing, admission, mutation, schema or test infrastructure.
    """
    parsed = urlsplit(args.url)
    check(
        parsed.scheme in {"http", "https"}
        and parsed.hostname is not None
        and not parsed.username
        and not parsed.password
        and not parsed.query
        and not parsed.fragment,
        "credential-free existing reader URL required",
    )
    path = Path(args.token_file)
    check(
        path.is_absolute() and path.is_file() and path.stat().st_size <= 4098,
        "existing mounted service credential required",
    )
    token = path.read_text().rstrip("\r\n")
    check(len(token) >= 32, "existing service credential is invalid")
    headers = {
        "Authorization": "Bearer " + token,
        "X-Propria-Subject": args.subject,
        "X-Propria-Matter-Id": args.matter,
        "X-Propria-Operating-Mode": "LIVE",
    }
    selection = {
        "unit_id": args.unit,
        "occurrence_id": args.occurrence,
        "version_id": args.version,
        "generation_id": args.generation,
    }
    results = {"checks": [], "selection_sha256": digest(selection), "records": 0, "pages": 0}
    async with (
        httpx.AsyncClient(headers=headers, timeout=60, follow_redirects=False) as client,
        canonical_selection(
            args.subject, args.matter, args.unit, args.occurrence, args.version, args.generation
        ) as (store, source, _, receipt),
    ):
        expected_source = source.model_dump(mode="json")
        generation = await store.get_generation(
            args.matter, args.occurrence, args.version, args.generation
        )
        check(generation is not None, "existing fixture generation must actually exist")
        source_response = await client.get(args.url.rstrip("/") + "/source", params=selection)
        check(source_response.status_code == 200, "live source endpoint must return 200")
        source_body = source_response.json()
        check(
            source_body["source"] == expected_source,
            "HTTP SourceVersion differs from canonical DB",
        )
        check(source_body["selection"] == selection, "HTTP selection differs")
        check(
            source_body["catalog"]["membership_complete"] is None,
            "logical projection must not invent package-membership completeness",
        )
        check(
            source_body["catalog"]["membership_state"] == receipt["catalog"]["membership_state"],
            "membership uncertainty must match actual source metadata",
        )
        results["checks"].append("canonical_source_and_membership_uncertainty")
        results["source_sha256"] = digest(expected_source)
        generation_response = await client.get(
            args.url.rstrip("/") + "/generation", params=selection
        )
        check(generation_response.status_code == 200, "live generation endpoint must return 200")
        check(
            generation_response.json()["generation"] == generation.model_dump(mode="json"),
            "HTTP Generation differs from canonical DB",
        )
        results["checks"].append("canonical_generation")
        after, seen, page_digests = -1, set(), []
        for _ in range(args.max_pages):
            params = selection | {"limit": args.limit, "after_ordinal": after}
            response = await client.get(args.url.rstrip("/") + "/records", params=params)
            check(response.status_code == 200, "live records endpoint must return 200")
            body = response.json()
            expected = await store.list_records(
                args.matter,
                args.occurrence,
                args.version,
                args.generation,
                after_ordinal=after,
                limit=args.limit,
            )
            check(
                body["source"] == expected_source and body["selection"] == selection,
                "paged source/selection must stay exact",
            )
            check(
                body["items"] == expected["items"]
                and body["next_after_ordinal"] == expected["next_after_ordinal"],
                "HTTP raw records/cursor differ from canonical DB",
            )
            for record in body["items"]:
                check(
                    record["ordinal"] > after and record["native_id"] not in seen,
                    "record pagination must remain ordered and nonduplicating",
                )
                seen.add(record["native_id"])
            results["records"] += len(body["items"])
            results["pages"] += 1
            page_digests.append(digest(body["items"]))
            next_after = body["next_after_ordinal"]
            if next_after is None:
                break
            check(next_after > after, "record continuation must advance")
            after = next_after
        else:
            raise AssertionError("fixture exceeds explicit verification page bound")
        check(results["records"] > 0, "live record proof requires actual stored records")
        results["records_sha256"] = digest(page_digests)
        results["checks"].append("lossless_native_records_and_pagination")
        negative = "reader-isolation-" + results["selection_sha256"][:20]
        cases = [
            ("other_actor", selection, {"X-Propria-Subject": negative}, 404),
            ("other_matter", selection, {"X-Propria-Matter-Id": negative}, 404),
            ("other_unit", selection | {"unit_id": negative}, {}, 404),
            ("other_occurrence", selection | {"occurrence_id": negative}, {}, 404),
            ("other_version", selection | {"version_id": negative}, {}, 404),
            ("other_generation", selection | {"generation_id": negative}, {}, 404),
            ("matter_override", selection | {"matter_id": args.matter}, {}, 422),
            ("provider_override", selection | {"provider_version_id": negative}, {}, 422),
            ("page_bound", selection | {"limit": 501}, {}, 422),
            ("cursor_bound", selection | {"after_ordinal": -2}, {}, 422),
        ]
        for name, params, overrides, expected_status in cases:
            response = await client.get(
                args.url.rstrip("/") + "/records", params=params, headers=overrides
            )
            check(response.status_code == expected_status, "live rejection failed: " + name)
            results["checks"].append(name)
        original_response = await client.get(
            args.url.rstrip("/") + "/original",
            params=selection,
            headers={"Range": "bytes=0-31"},
        )
        if args.expect_original_unavailable:
            check(
                original_response.status_code in {403, 404, 409, 503},
                "synthetic absent original must return an explicit source failure",
            )
            results["original_status"] = "unavailable_explicitly_not_a_pass_for_bytes"
            results["original_http_status"] = original_response.status_code
        else:
            check(
                original_response.status_code == 206,
                "real pinned original range must return 206",
            )
            async with httpx.AsyncClient(timeout=60) as provider_client:
                reader = PinnedSourceReader.configured(provider_client)
                async with reader.open(source, byte_range="bytes=0-31") as expected_response:
                    expected_bytes = await expected_response.aread()
                    check(
                        original_response.content == expected_bytes,
                        "reader bytes differ from exact provider range",
                    )
                    check(
                        original_response.headers.get("content-range")
                        == expected_response.headers.get("content-range"),
                        "reader Content-Range differs from pinned provider",
                    )
            check(
                original_response.headers.get("x-content-type-options") == "nosniff"
                and "sandbox" in original_response.headers.get("content-security-policy", ""),
                "original response must constrain active source content",
            )
            results["original_status"] = "verified_exact_provider_range"
            results["original_range_sha256"] = digest(original_response.content)
            results["checks"].append("original_bytes_range_and_security_headers")
    return results


def main() -> None:
    """Run explicit existing-fixture verification and print content-free evidence.

    Inputs: CLI refs and mounted credential path. Outputs: JSON verification
    receipt. Effects: read-only existing service calls; run on the VPS only.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Existing reader URL ending /context/reader")
    parser.add_argument(
        "--token-file", default=os.getenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", "")
    )
    for name in ("subject", "matter", "unit", "occurrence", "version", "generation"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--limit", type=int, default=2, choices=range(1, 501))
    parser.add_argument("--max-pages", type=int, default=50, choices=range(1, 501))
    parser.add_argument(
        "--expect-original-unavailable",
        action="store_true",
        help="Record synthetic missing bytes as unavailable, never verified",
    )
    print(json.dumps(asyncio.run(verify(parser.parse_args())), sort_keys=True))


if __name__ == "__main__":
    main()
