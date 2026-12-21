"""Direct OpenRouter Decisions SDK adapter. Credentials are isolated from chat."""
import os
from pathlib import Path


def request_decisions(model, state, questions, timeout):
    from openrouter import OpenRouter
    from server.core.llm import LLMError

    location = os.getenv("DECISION_API_KEY_FILE", "").strip()
    try:
        key = (Path(location).read_text(encoding="utf-8") if location
               else os.getenv("DECISION_API_KEY", "")).strip()
    except OSError:
        raise LLMError("Decision credential file unavailable") from None
    if not key or not model:
        raise LLMError("Missing decision model or credential")
    try:
        with OpenRouter(api_key=key) as client:
            result = client.decisions.create(
                model=model, state=state, questions=questions, retries=None,
                timeout_ms=int(timeout * 1000) if timeout else None,
            ).model_dump(mode="json", exclude_none=True)
    except Exception as exc:
        # SDK exceptions may contain source data or upstream request headers.
        status = getattr(exc, "status_code", None)
        raise LLMError(f"OpenRouter decisions {type(exc).__name__} {status}") from None
    if set(result.get("answers", {})) != set(questions):
        raise LLMError("Decision response did not cover the requested questions")
    for name, spec in questions.items():
        if spec["type"] == "choice" and result["answers"][name].get("choice") not in spec["criteria"]:
            raise LLMError("Decision response contained an invalid choice")
    return result
