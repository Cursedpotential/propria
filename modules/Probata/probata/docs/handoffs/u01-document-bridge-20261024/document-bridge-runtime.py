"""Read installed fixture dependency versions; inputs environment, output JSON, no service calls."""
import importlib.metadata
import json
import platform

print(json.dumps({"python": platform.python_version(), "packages": {
    name: importlib.metadata.version(name)
    for name in ("temporalio", "jsonschema", "chonkie", "httpx", "boto3")
}}, indent=2))
