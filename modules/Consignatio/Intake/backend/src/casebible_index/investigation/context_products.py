"""Publish source-created works as an independent operation in the existing Go/Temporal workflow."""

from __future__ import annotations

import asyncio
from contextlib import suppress
import os
from urllib.parse import urlsplit

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError


@activity.defn(name="package_recover_context_products_activity")
async def recover_context_products(request: dict) -> dict:
    """Recover exact tangible works from a verified retained AI generation.

    Inputs: trusted Go workflow actor/case/package and occurrence/version/generation
    references. Output: durable publication refs and counts, never message text.
    Effects: one private Platform call; heartbeat while it performs bounded native
    context publication. No original fetch, local file, model or evidence write.
    """
    base = os.environ.get("PROPRIA_PLACEMENT_PLATFORM_URL", "").strip().rstrip("/")
    origin = urlsplit(base)
    if (
        origin.scheme not in {"http", "https"}
        or not origin.hostname
        or origin.username
        or origin.password
        or origin.path.strip("/")
        or origin.query
        or origin.fragment
    ):
        raise ApplicationError(
            "Set PROPRIA_PLACEMENT_PLATFORM_URL to the existing private Platform origin",
            non_retryable=True,
        )

    async def heartbeat():
        while True:
            if activity.in_activity():
                activity.heartbeat(
                    {
                        "stage": "recovering_context_products",
                        "generation_id": request["generation_id"],
                    }
                )
            await asyncio.sleep(15)

    beat = asyncio.create_task(heartbeat())
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(900, connect=10), follow_redirects=False
        ) as client:
            response = await client.post(
                base + "/v1/intermediate/context-products", json=request
            )
        if response.status_code != 200:
            try:
                detail = response.json().get("detail")
            except (ValueError, AttributeError):
                detail = None
            raise ApplicationError(
                str(
                    detail
                    or f"Context-products publication returned HTTP {response.status_code}"
                ),
                non_retryable=400 <= response.status_code < 500,
            )
        data = response.json()
        if data.get("contract") != "retained-context-products/v1" or any(
            data.get(key) != request[key]
            for key in ("package_id", "occurrence_id", "version_id", "generation_id")
        ):
            raise ApplicationError(
                "Context-products receipt does not match its verified source generation",
                non_retryable=True,
            )
        return data
    except httpx.RequestError as error:
        raise ApplicationError(
            "Context-products Platform request failed: " + type(error).__name__
        ) from error
    finally:
        beat.cancel()
        with suppress(asyncio.CancelledError):
            await beat
