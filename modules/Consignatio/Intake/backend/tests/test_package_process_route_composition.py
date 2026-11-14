"""Exercise the actual package-progress route's host-request and failure boundary."""

import httpx
from fastapi import FastAPI

from casebible_index.investigation.package_process import router


def test_progress_uses_host_request_and_names_missing_studio_reader():
    """Missing real host composition is a clear service error, not a worker-URL lookup or500."""
    import asyncio

    app = FastAPI()
    app.include_router(router)
    operation = app.openapi()["paths"]["/context/packages/{package_id}/process/{workflow_id}"][
        "get"
    ]
    assert {item["name"] for item in operation["parameters"]} == {"package_id", "workflow_id"}

    async def read():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://devbox",
        ) as client:
            return await client.get(
                "/context/packages/pkg_fixture/process/package-process-fixture",
                headers={
                    "X-Propria-Subject": "fixture-component-check",
                    "X-Propria-Matter-Id": "fixture-matter",
                },
            )

    response = asyncio.run(read())
    assert response.status_code == 503
    assert "Container Studio processing input" in response.json()["detail"]
