"""Print legacy candidate fields for byte comparison across worker revisions."""
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from server.analysis.semantica_contracts import ExtractionBatch
from server.analysis.semantica_worker import SemanticaPatternWorker

fixture = json.loads((root / "tests/fixtures/semantica_phase1_batch.json").read_text())
fixture.pop("_byline")
result = SemanticaPatternWorker().extract(ExtractionBatch.model_validate(fixture))
payload = result.model_dump(mode="json")
for family in ("events", "rejections"):
    for item in payload[family]:
        item.pop("source_support", None)
print(json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2))
