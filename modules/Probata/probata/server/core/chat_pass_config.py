"""Validation and defaults for owner-configured chat extraction passes."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Provider = Literal["litellm", "direct", "openrouter_decisions"]
PassKind = Literal["sentiment", "extraction", "classification", "attribution"]
SettingsID = Annotated[str, StringConstraints(pattern=r"^[a-z0-9](?:[a-z0-9_-]{0,62}[a-z0-9])?$")]
Variable = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")]
StopString = Annotated[str, StringConstraints(min_length=1, max_length=256)]
StopList = Annotated[list[StopString], Field(min_length=1, max_length=4)]
_SLOT = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]{0,63})\}\}")
_STAGE: dict[PassKind, int] = {"sentiment": 0, "extraction": 1, "classification": 2, "attribution": 2}
_MODE_LIMIT_BYTES = 128 * 1024


def render_prompt(template: str, variables: dict[str, str]) -> str:
    """Substitute declared variables once, leaving inserted content literal."""
    literal = _SLOT.sub("", template)
    if "{{" in literal:
        raise ValueError("Use {{name}} for prompt variables")
    size = len(literal.encode("utf-8"))

    def substitute(match: re.Match[str]) -> str:
        nonlocal size
        name = match[1]
        if name not in variables:
            raise ValueError(f"Declare prompt variable {name}")
        value = variables[name]
        size += len(value.encode("utf-8"))
        if size >= _MODE_LIMIT_BYTES:
            raise ValueError("Keep each rendered prompt under 128 KiB")
        return value

    return _SLOT.sub(substitute, template)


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
    system: str = Field(max_length=16_000)
    prompt: str = Field(max_length=16_000)
    variables: dict[Variable, Annotated[str, Field(max_length=4_000)]] = Field(max_length=32)
    parameters: dict[str, Any]
    timeout_seconds: float = Field(ge=1, le=180, strict=True)

    @model_validator(mode="after")
    def validate_configuration(self) -> ChatPass:
        render_prompt(self.system, self.variables)
        render_prompt(self.prompt, self.variables)
        if any(value is None for value in self.parameters.values()):
            raise ValueError("Omit unset generation parameters")
        _Tuning.model_validate(self.parameters)
        return self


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
        rendered = self.model_copy(
            update={
                "passes": [
                    item.model_copy(
                        update={
                            "system": render_prompt(item.system, item.variables),
                            "prompt": render_prompt(item.prompt, item.variables),
                            "variables": {},
                        }
                    )
                    for item in self.passes
                ]
            }
        )
        if len(rendered.model_dump_json().encode("utf-8")) >= _MODE_LIMIT_BYTES:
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
    return ChatPassModes.model_validate_json(path.read_text(encoding="utf-8"))
