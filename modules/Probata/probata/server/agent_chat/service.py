"""One durable streamed chat completion; browser tool execution stays in the browser."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import anyio

from server.agent_chat.protocol import ChatInputError, merge_snapshot, model_messages, pending_calls, sse
from server.agent_chat.store import ChatStore, SessionConflict, now
from server.core.llm import LLMError, stream_chat

log = logging.getLogger(__name__)


def configured_model() -> str:
    """Return the explicit chat alias or the proxy's verified default alias; no effects.

    The existing production proxy advertised ``default`` on 2026-11-13. Override
    AGENT_CHAT_MODEL to select another registered tool-capable proxy alias.
    """
    return os.environ.get("AGENT_CHAT_MODEL", "").strip() or "default"


def proxy_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate AG-UI browser tool declarations and convert to OpenAI functions; no effects."""
    output = []
    names: set[str] = set()
    for tool in tools:
        name = tool.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or name in names:
            raise ChatInputError("Browser tools need distinct names using 1-64 letters, digits, underscores or hyphens")
        if not isinstance(tool.get("parameters"), dict):
            raise ChatInputError(f"Browser tool {name} requires a JSON Schema parameters object")
        names.add(name)
        output.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": str(tool.get("description") or ""),
                    "parameters": tool["parameters"],
                },
            }
        )
    return output


async def prepare_run(store: ChatStore, owner: str, body: dict[str, Any]) -> dict[str, Any]:
    """Validate a full client snapshot, then claim/persist it before any model request.

    Inputs: open store, authenticated subject and AG-UI RunAgentInput. Output:
    claimed session row. Effects: one owner-scoped read and one CAS write. A stale
    tab cannot truncate or rewrite retained history, including failed drafts.
    """
    row = await store.get(owner, body["threadId"])
    if await store.recover_expired(row):
        raise SessionConflict(
            "Previous response lease expired. Its partial conversation is saved as interrupted; "
            "reload saved chat, then retry your message"
        )
    forwarded = body.get("forwardedProps") or {}
    context = forwarded.get("context", row.get("context", {}))
    if not isinstance(context, dict):
        raise ChatInputError("forwardedProps.context must be a JSON object")
    messages = merge_snapshot(row["messages"], body["messages"])
    proxy_tools(body.get("tools") or [])
    if pending_calls(messages):
        raise ChatInputError("A browser tool is still awaiting its result; finish or cancel it before continuing")
    return await store.claim(row, body["runId"], messages, context)


def completion_events(assistant: dict[str, Any]) -> list[str]:
    """End streamed text, then expose complete browser calls in canonical message order.

    Inputs: validated completed assistant wire row. Output: AG-UI text-end and
    tool events, no effects. Deferring tool events ensures text arriving after an
    upstream tool delta still serializes as one text-then-tools TanStack anchor.
    """
    events = [sse("TEXT_MESSAGE_END", messageId=assistant["id"])]
    for call in assistant.get("toolCalls", []):
        events.extend(
            [
                sse(
                    "TOOL_CALL_START",
                    toolCallId=call["id"],
                    toolCallName=call["function"]["name"],
                    parentMessageId=assistant["id"],
                ),
                sse("TOOL_CALL_ARGS", toolCallId=call["id"], delta=call["function"]["arguments"]),
                sse("TOOL_CALL_END", toolCallId=call["id"]),
            ]
        )
    return events


def apply_proxy_delta(
    assistant: dict[str, Any], call_state: dict[int, dict[str, Any]], allowed: set[str], delta: dict[str, Any]
) -> list[str]:
    """Accumulate an actual proxy delta and return only immediately streamable text events.

    Inputs: mutable assistant/call accumulator, allowed browser names and proxy
    delta. Output: text SSE frames. Effects: in-memory accumulation only; complete
    tool events are emitted by completion_events after upstream success/readback.
    """
    events: list[str] = []
    if delta.get("content"):
        assistant["content"] += delta["content"]
        events.append(sse("TEXT_MESSAGE_CONTENT", messageId=assistant["id"], delta=delta["content"]))
    for item in delta.get("tool_calls") or []:
        index = item.get("index", 0)
        state = call_state.setdefault(index, {"id": "", "name": "", "args": "", "started": False})
        function = item.get("function") or {}
        if item.get("id"):
            state["id"] = item["id"]
        state["name"] += function.get("name") or ""
        state["args"] += function.get("arguments") or ""
        if state["id"] and state["name"] in allowed and not state["started"]:
            state["started"] = True
            state["call"] = {
                "id": state["id"],
                "type": "function",
                "function": {
                    "name": state["name"],
                    "arguments": state["args"],
                },
            }
            assistant.setdefault("toolCalls", []).append(state["call"])
        if state["started"]:
            if state["name"] != state["call"]["function"]["name"]:
                raise LLMError("LiteLLM changed a tool name after starting its call")
            state["call"]["function"]["arguments"] = state["args"]
    return events


async def run_stream(store: ChatStore, row: dict[str, Any], tools: list[dict[str, Any]]) -> AsyncIterator[str]:
    """Persist and stream one LiteLLM completion as genuine AG-UI SSE events.

    Inputs: open existing store, claimed session and browser tool declarations.
    Output: run/text/tool events. Effects: proxy I/O and durable checkpoints before
    yielded deltas; terminal/cancelled states survive refresh. This never executes
    a browser action, processing workflow, ingestion or evidence operation.
    """
    ident, run_id = row["session_id"], row["run_id"]
    model = configured_model()
    assistant: dict[str, Any] = {
        "id": uuid4().hex,
        "role": "assistant",
        "content": "",
        "metadata": {"tanstack": {"createdAt": now(), "model": model, "runId": run_id}},
    }
    history = model_messages(row["messages"], row["context"])
    row["messages"].append(assistant)
    terminal = False
    call_state: dict[int, dict[str, Any]] = {}
    allowed = {tool["name"] for tool in tools}
    try:
        await store.save(row)
        yield sse("RUN_STARTED", threadId=ident, runId=run_id)
        yield sse("TEXT_MESSAGE_START", messageId=assistant["id"], role="assistant")
        params: dict[str, Any] = {"tools": proxy_tools(tools)} if tools else {}
        finish_reason = None
        async for chunk in stream_chat(model, history, **params):
            choices = chunk.get("choices") or []
            if not choices:
                continue
            choice = choices[0]
            delta = choice.get("delta") or {}
            events = apply_proxy_delta(assistant, call_state, allowed, delta)
            if choice.get("finish_reason"):
                finish_reason = choice["finish_reason"]
            # Retain real partial calls while withholding browser tool events.
            # Otherwise late upstream text creates native TanStack continuation
            # segments whose anchors no longer match the stored canonical row.
            if events or delta.get("tool_calls"):
                await store.save(row)
                for event in events:
                    yield event
        if not finish_reason:
            raise LLMError("LiteLLM stream had no completion finish reason; partial response retained")
        if finish_reason in {"length", "content_filter"}:
            raise LLMError(f"LiteLLM completion stopped with {finish_reason}; partial response retained")
        for state in call_state.values():
            if not state["started"]:
                raise LLMError(f"LiteLLM returned an incomplete or unavailable browser tool: {state['name']}")
            try:
                json.loads(state["args"])
            except ValueError:
                raise LLMError(f"LiteLLM returned incomplete JSON arguments for {state['name']}") from None
        if not assistant["content"].strip() and not assistant.get("toolCalls"):
            raise LLMError("LiteLLM returned no assistant text or tool call; try a tool-capable chat model")
        assistant["metadata"]["tanstack"]["finishReason"] = finish_reason
        pending = pending_calls(row["messages"])
        await store.save(row, status="awaiting_tools" if pending else "complete")
        terminal = True
        for event in completion_events(assistant):
            yield event
        fields: dict[str, Any] = {
            "threadId": ident,
            "runId": run_id,
            "metadata": {"tanstack": {"finishReason": finish_reason}},
        }
        if pending:
            fields["outcome"] = {"type": "success", "pendingToolCallIds": pending}
        yield sse("RUN_FINISHED", **fields)
    except (asyncio.CancelledError, GeneratorExit):
        assistant["metadata"]["tanstack"]["stopReason"] = "aborted"
        raise
    except Exception as error:
        assistant["metadata"]["tanstack"]["stopReason"] = "error"
        message = str(error)
        with anyio.CancelScope(shield=True):
            try:
                await store.save(row, status="error", error=message)
            except Exception as persistence_error:
                log.exception("Unable to retain failed Agent Chat run %s", ident)
                message += (
                    f"; final persistence failed: {persistence_error}. Reload to inspect the last saved checkpoint"
                )
        terminal = True
        yield sse("RUN_ERROR", message=message, code="AGENT_CHAT_RUN_FAILED")
    finally:
        if not terminal:
            assistant["metadata"]["tanstack"].setdefault("stopReason", "aborted")
            with anyio.CancelScope(shield=True):
                try:
                    await store.save(
                        row, status="cancelled", error="Response interrupted; partial conversation retained"
                    )
                except Exception:
                    log.exception("Unable to checkpoint interrupted Agent Chat session %s", ident)
