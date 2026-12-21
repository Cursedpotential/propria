"""Resolve Workbench task choices once, before dispatch, from one settings revision."""
import os

from fastapi import HTTPException

from server.core.llm import decision_model, decision_provider

DECISIONS = {"shared-decision", "search-decision", "sms-decision", "search-verify", "search-span"}
CHAT = {"search-plan", "search-synthesis", "sms-segmentation"}


def validate_provider(task, provider):
    if task in DECISIONS and provider not in {"openrouter_decisions", "litellm"}:
        raise HTTPException(422, f"{task} requires a decision provider")
    if task in CHAT and provider == "openrouter_decisions":
        raise HTTPException(422, f"{task} requires a chat provider")


def effective_routes(tasks):
    def route(task, fallback):
        if task not in tasks:
            return fallback
        sel = tasks[task]
        validate_provider(task, sel.provider)
        return {"model": sel.model, "provider": sel.provider}

    default = decision_provider()
    shared = route("shared-decision", {
        "provider": "openrouter_decisions" if default == "openrouter" else default,
        "model": decision_model(),
    })
    search = route("search-decision", shared)
    utility = os.getenv("NVIDIA_MODEL_ID", "")
    reasoning = {"provider": os.getenv("BEHAVIORAL_REASONING_PROVIDER") or "litellm",
                 "model": os.getenv("BEHAVIORAL_REASONING_MODEL") or utility}
    verify = os.getenv("DECISION_VERIFY_CHEAP_MODEL") or os.getenv("VERIFY_CHEAP_MODEL")
    return {
        "shared-decision": shared,
        "search-decision": search,
        "sms-decision": route("sms-decision", shared),
        "search-span": route("search-span", search),
        "search-verify": route("search-verify", {"provider": shared["provider"], "model": verify} if verify else None),
        "search-plan": route("search-plan", reasoning),
        "search-synthesis": route("search-synthesis", reasoning),
        "sms-segmentation": route("sms-segmentation", {"provider": "litellm", "model": utility}),
    }


async def resolve_tasks(*names):
    from server.api.chat_model_settings import load_settings, ChatStoreError, _catalog

    try:
        settings = await load_settings()
    except ChatStoreError:
        raise HTTPException(503, "Cannot load saved task routes. No model was called.") from None
    effective = effective_routes(settings.tasks)
    selected = {name: effective[name] for name in names}
    checked = {}
    for name, choice in selected.items():
        if choice is None:
            continue
        model, provider = choice["model"], choice["provider"]
        if not model:
            raise HTTPException(503, f"Choose a model for {name} in Model settings.")
        if provider in {"openrouter_decisions", "openrouter_chat"}:
            if provider not in checked:
                checked[provider] = await _catalog(provider)
            catalog = checked[provider]
            if model not in catalog.models and model not in catalog.aliases:
                raise HTTPException(409, f"{name} is no longer listed. Refresh Model settings.")
            if model.endswith(":free") and model not in catalog.free_models:
                raise HTTPException(409, f"Free pricing could not be verified for {name}. Choose another route.")
    return settings.revision, selected
