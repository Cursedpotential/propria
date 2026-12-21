"""Validation and defaults for owner-configured chat extraction passes."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Provider = Literal["litellm", "direct", "openrouter_chat", "openrouter_decisions"]
PassKind = Literal["sentiment", "extraction", "classification", "attribution"]
PassTrigger = Literal[
    "uncovered", "composite", "time", "quantity", "negation", "question", "attribution", "invalid", "disagreement"
]
SettingsID = Annotated[str, StringConstraints(pattern=r"^[a-z0-9](?:[a-z0-9_-]{0,62}[a-z0-9])?$")]
Variable = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")]
StopString = Annotated[str, StringConstraints(min_length=1, max_length=256)]
StopList = Annotated[list[StopString], Field(min_length=1, max_length=4)]
_SLOT = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]{0,63})\}\}")
_STAGE: dict[PassKind, int] = {"sentiment": 0, "extraction": 1, "classification": 2, "attribution": 2}
_MODE_LIMIT_BYTES = 128 * 1024
_PROMPTS = Path(__file__).with_name("chat_prompts")
_PROMPT_REF = r"^[a-z0-9][a-z0-9_-]{0,62}@v[1-9][0-9]{0,5}$"
PromptRef = Annotated[str, StringConstraints(pattern=_PROMPT_REF)]
_PROMPT_ENV = "CHAT_PROMPT_"
_SOURCE_VARIABLES = frozenset({
    "target_text", "preceding_context", "following_context", "original_speaker", "statement_timestamp",
    "conversation_branch", "existing_observations", "uncovered_source_spans", "detected_entities",
    "detected_time_expressions", "detected_quantities",
})
_RUNTIME_VARIABLES = _SOURCE_VARIABLES | {
    "pass_id", "pass_kind", "task", "window_index", "window_count", "window_resolution", "output_schema",
}


def render_prompt(template: str, variables: dict[str, str], *, deferred: frozenset[str] = frozenset()) -> str:
    """Substitute declared variables once, leaving inserted content literal."""
    literal = _SLOT.sub("", template)
    if "{{" in literal:
        raise ValueError("Use {{name}} for prompt variables")
    size = len(literal.encode("utf-8"))
    if size >= _MODE_LIMIT_BYTES:
        raise ValueError("Keep each rendered prompt under 128 KiB")

    def substitute(match: re.Match[str]) -> str:
        nonlocal size
        name = match[1]
        if name in deferred:
            return match[0]
        if name not in variables:
            raise ValueError(f"Declare prompt variable {name}")
        value = variables[name]
        size += len(value.encode("utf-8"))
        if size >= _MODE_LIMIT_BYTES:
            raise ValueError("Keep each rendered prompt under 128 KiB")
        return value

    return _SLOT.sub(substitute, template)


class ChatPrompt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: PromptRef
    name: str = Field(min_length=1, max_length=120)
    kind: PassKind
    notes: str = Field(min_length=1, max_length=4000)
    system: str = Field(max_length=16_000)
    prompt: str = Field(max_length=16_000)
    variables: dict[Variable, Annotated[str, Field(max_length=4000)]] = Field(default_factory=dict, max_length=32)
    runtime_variables: list[Variable] = Field(default_factory=list, max_length=len(_RUNTIME_VARIABLES))

    @model_validator(mode="after")
    def validate_variables(self) -> ChatPrompt:
        runtime = frozenset(self.runtime_variables)
        system_slots = set(_SLOT.findall(self.system))
        slots = system_slots | set(_SLOT.findall(self.prompt))
        if runtime - _RUNTIME_VARIABLES or runtime & self.variables.keys() or not runtime <= slots:
            raise ValueError("Declare only supported runtime variables present in the prompt")
        if runtime & system_slots & _SOURCE_VARIABLES:
            raise ValueError("Source runtime variables belong in the user prompt")
        render_prompt(self.system, self.variables, deferred=runtime)
        render_prompt(self.prompt, self.variables, deferred=runtime)
        return self


class ChatPromptCatalog(BaseModel):
    prompts: list[ChatPrompt]
    task_defaults: dict[str, PromptRef]


def _read_prompt(ref: str) -> ChatPrompt:
    if not re.fullmatch(_PROMPT_REF, ref):
        raise ValueError(f"Invalid prompt reference {ref!r}")
    name, version = ref.split("@")
    try:
        prompt = ChatPrompt.model_validate_json((_PROMPTS / name / f"{version}.json").read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"Prompt {ref} could not be read") from error
    if prompt.ref != ref:
        raise ValueError(f"Prompt file must declare its own reference {ref}")
    return prompt


def _env_prompt(kind: PassKind, task: str) -> ChatPrompt | None:
    task_key = task.upper().replace("-", "_")
    specific = os.getenv(f"{_PROMPT_ENV}{kind.upper()}_{task_key}", "").strip()
    generic = os.getenv(f"{_PROMPT_ENV}{task_key}", "").strip()
    if not (specific or generic):
        return None
    prompt = _read_prompt(specific or generic)
    if prompt.kind == kind:
        return prompt
    if specific:
        raise ValueError(f"Prompt {prompt.ref} does not support {kind} passes")
    return None


def load_prompt_catalog() -> ChatPromptCatalog:
    prompts = [_read_prompt(f"{path.parent.name}@{path.stem}") for path in sorted(_PROMPTS.glob("*/v*.json"))]
    return ChatPromptCatalog(
        prompts=prompts,
        task_defaults={
            key.removeprefix(_PROMPT_ENV).lower(): value.strip()
            for key, value in os.environ.items()
            if key.startswith(_PROMPT_ENV) and value.strip()
        },
    )


class ChatPassWindow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    resolution: Literal["selection", "turn", "paragraph", "sentence", "clause", "characters"] = "selection"
    target_size: int = Field(default=1, ge=1, le=12_000)
    overlap: int = Field(default=0, ge=0)
    before: int = Field(default=0, ge=0, le=8000)
    after: int = Field(default=0, ge=0, le=8000)
    neighbors: int = Field(default=2, ge=0, le=8)
    context_chars: int = Field(default=1100, ge=0, le=8000)
    max_batches: int = Field(default=8, ge=1, le=64)

    @model_validator(mode="after")
    def validate_overlap(self) -> ChatPassWindow:
        if self.overlap >= self.target_size:
            raise ValueError("Window overlap must be smaller than target size")
        return self


class _ChatTemplateOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    enable_thinking: bool


class _Tuning(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    temperature: float | None = Field(default=None, ge=0, le=2)
    top_p: float | None = Field(default=None, ge=0, le=1)
    max_tokens: int | None = Field(default=None, ge=1, le=32_768)
    presence_penalty: float | None = Field(default=None, ge=-2, le=2)
    frequency_penalty: float | None = Field(default=None, ge=-2, le=2)
    seed: int | None = Field(default=None, ge=-(2**31), le=2**31 - 1)
    stop: StopString | StopList | None = None
    top_k: int | None = Field(default=None, ge=0, le=1_000)
    reasoning_effort: Literal["none", "minimal", "low", "medium", "high", "xhigh"] | None = None
    chat_template_kwargs: _ChatTemplateOptions | None = None


class ModelSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Provider
    model: str = Field(min_length=1, pattern=r"\S")


class ChatPass(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: SettingsID
    kind: PassKind
    task: SettingsID
    enabled: bool = Field(strict=True)
    system: str = Field(default="", max_length=16_000)
    prompt: str = Field(default="", max_length=16_000)
    variables: dict[Variable, Annotated[str, Field(max_length=4_000)]] = Field(default_factory=dict, max_length=32)
    prompt_ref: PromptRef | None = None
    parameters: dict[str, Any]
    timeout_seconds: float = Field(ge=1, le=180, strict=True)
    window: ChatPassWindow = Field(default_factory=ChatPassWindow)
    when: list[PassTrigger] = Field(default_factory=list, max_length=9)
    include_prior: bool = Field(default=False, strict=True)
    repair_json: bool = Field(default=True, strict=True)

    @model_validator(mode="after")
    def validate_configuration(self) -> ChatPass:
        if any(value is None for value in self.parameters.values()):
            raise ValueError("Omit unset generation parameters")
        _Tuning.model_validate(self.parameters)
        return self


def resolve_pass(step: ChatPass) -> dict:
    """Freeze effective templates and bindings before a workflow is started."""
    definition = _read_prompt(step.prompt_ref) if step.prompt_ref else _env_prompt(step.kind, step.task)
    if definition and definition.kind != step.kind:
        raise ValueError(f"Prompt {definition.ref} does not support {step.kind} passes")
    if definition:
        system, prompt = definition.system, definition.prompt
        overrides = {
            key: value for key, value in step.variables.items() if key in definition.variables
        }
        variables = {**definition.variables, **overrides}
        runtime = sorted(definition.runtime_variables)
    else:
        system, prompt, variables = step.system, step.prompt, step.variables
        runtime = []
    identity = {
        "prompt_ref": definition.ref if definition else None,
        "system_template": system,
        "prompt_template": prompt,
        "variables": variables,
        "runtime_variables": runtime,
    }
    deferred = frozenset(runtime)
    return {
        **step.model_dump(mode="json"),
        **identity,
        "system": render_prompt(system, variables, deferred=deferred),
        "prompt": render_prompt(prompt, variables, deferred=deferred),
        "prompt_hash": hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
    }


def pass_from_snapshot(snapshot: dict) -> ChatPass:
    """Read the typed pass controls without loading prompt files or environment."""
    values = {key: value for key, value in snapshot.items() if key in ChatPass.model_fields}
    for field in ("system", "prompt"):
        if f"{field}_template" in snapshot:
            values[field] = snapshot[f"{field}_template"]
    return ChatPass.model_validate(values)


def render_pass_runtime(snapshot: dict, runtime: dict[str, str]) -> dict[str, str]:
    """Render with per-batch metadata against the templates captured at submission."""
    if runtime.keys() - _RUNTIME_VARIABLES:
        raise ValueError("Unsupported runtime prompt variable")
    declared = frozenset(snapshot.get("runtime_variables", ()))
    if declared - _RUNTIME_VARIABLES:
        raise ValueError("Unsupported runtime prompt variable in saved pass")
    variables = {**snapshot.get("variables", {}), **{name: runtime[name] for name in declared & runtime.keys()}}
    return {
        field: render_prompt(snapshot.get(f"{field}_template", snapshot.get(field, "")), variables)
        for field in ("system", "prompt")
    }


class ChatMode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: SettingsID
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    passes: list[ChatPass] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_passes(self) -> ChatMode:
        if len({item.id for item in self.passes}) != len(self.passes):
            raise ValueError("Pass IDs must be unique within a mode")
        order = [_STAGE[item.kind] for item in self.passes]
        if order != sorted(order):
            raise ValueError("Order sentiment before extraction and extraction before checks")
        if not any(item.enabled and item.kind == "extraction" for item in self.passes):
            raise ValueError("Each mode needs an enabled extraction pass")
        if len(self.model_dump_json().encode("utf-8")) >= _MODE_LIMIT_BYTES:
            raise ValueError("Keep each mode under 128 KiB")
        rendered = [resolve_pass(item) for item in self.passes]
        if len(json.dumps(rendered, ensure_ascii=False).encode("utf-8")) >= _MODE_LIMIT_BYTES:
            raise ValueError("Keep each mode's rendered prompts under 128 KiB")
        return self


class ChatPassModes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    modes: list[ChatMode] = Field(min_length=1)
    active_mode: SettingsID

    @model_validator(mode="after")
    def validate_modes(self) -> ChatPassModes:
        ids = {mode.id for mode in self.modes}
        if len(ids) != len(self.modes):
            raise ValueError("Mode IDs must be unique")
        if self.active_mode not in ids:
            raise ValueError("Select an active mode from the configured modes")
        return self

    def validate_tasks(self, tasks: dict[str, ModelSelection], *, require_all_enabled: bool) -> None:
        for mode in self.modes:
            for item in mode.passes:
                if not item.enabled:
                    continue
                selection = tasks.get(item.task)
                if selection is None:
                    if require_all_enabled:
                        raise ValueError(f"Select a model for task {item.task} in mode {mode.id}")
                    continue
                if selection.provider == "openrouter_decisions" and (
                    item.kind not in ("classification", "attribution") or item.parameters
                ):
                    raise ValueError(
                        f"Pass {mode.id}/{item.id} cannot use OpenRouter Decisions with its kind or parameters"
                    )


def load_pass_defaults() -> ChatPassModes:
    """Load the versioned defaults distributed with the server."""
    path = Path(__file__).with_name("chat_pass_defaults.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    for mode in data["modes"]:
        for step in mode["passes"]:
            override = _env_prompt(step["kind"], step["task"])
            if override:
                step["prompt_ref"] = override.ref
    return ChatPassModes.model_validate(data)
