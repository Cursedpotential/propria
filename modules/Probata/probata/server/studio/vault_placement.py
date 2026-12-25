"""Temporal file-host placement using the existing receipt-backed mover."""
import argparse
import asyncio
import json
import os
import sys

import httpx

from server.studio.seafile_client import VaultClient
from server.studio.vault_transfer import stage


async def place(request):
    operation = request.get("operation_id")
    if operation is not None:
        profiles = json.loads(os.environ["PROPRIA_VAULT_PLACEMENT_PROFILES"])
        concurrency = int(os.environ["PROPRIA_VAULT_PLACEMENT_CONCURRENCY"])
        if not operation or not operation.isalnum() or concurrency < 1:
            raise ValueError("Invalid approved vault placement request")
        common = dict(operation_id=operation,
                      profile=profiles, concurrency=concurrency, inspect_cell=False, retained_sms=False,
                      publish_manifest=True, retire_manifest=None)
        async with httpx.AsyncClient(timeout=None) as client, VaultClient.from_env() as vault:
            await stage(argparse.Namespace(**common, move_at_revision=None), vault, client)
        return
    revision = request["revision"]
    profiles = json.loads(os.environ["PROPRIA_VAULT_PLACEMENT_PROFILES"])
    concurrency = int(os.environ["PROPRIA_VAULT_PLACEMENT_CONCURRENCY"])
    if type(revision) is not int or revision < 1 or not request["packages"] or concurrency < 1:
        raise ValueError("Invalid approved vault placement request")
    common = dict(cell=request["cell"], actor=request["actor"], expected_revision=revision,
                  profile=profiles, concurrency=concurrency, inspect_cell=False, retained_sms=False,
                  publish_manifest=False, retire_manifest=None)
    async with httpx.AsyncClient(timeout=None) as client, VaultClient.from_env() as vault:
        await stage(argparse.Namespace(**common, package=None, move_at_revision=None), vault, client)
        for package in request["packages"]:
            await stage(argparse.Namespace(**common, package=package, move_at_revision=revision),
                        vault, client)


if __name__ == "__main__":
    asyncio.run(place(json.load(sys.stdin)))
