"""Search records through configured ContextForge connectors."""

from __future__ import annotations

import re
from urllib.parse import quote, urlsplit

from app.config import settings
from app.service.tools import ToolsError, call_tool
from app.types.connected_search import SearchInput, SearchItem, SearchPage, SearchSource

_MESSAGE = re.compile(r"^ {2}\d+\. Message ID: ([A-Za-z0-9_-]+)$", re.MULTILINE)
_NEXT_MESSAGE_PAGE = re.compile(r"^.*\bPAGINATION: .*page_token='([^']+)'$", re.MULTILINE)
_NOTEBOOK = re.compile(r"notebooks/([A-Za-z0-9_-]+)")


def _bindings() -> dict[str, tuple[SearchSource, str]]:
    bindings = {}
    for server in settings.mcp_servers_parsed:
        lookup = server.get("lookup")
        if not isinstance(lookup, dict) or not server.get("token"):
            continue
        kind = lookup.get("kind")
        tool = lookup.get("tool")
        label = lookup.get("label")
        if kind not in ("gmail", "notebook") or not isinstance(tool, str) or not tool or not label:
            continue
        source = SearchSource(key=server["key"], label=label, kind=kind)
        bindings[source.key] = (source, tool)
    return bindings


def search_sources() -> list[SearchSource]:
    return [source for source, _ in _bindings().values()]


def _provider_result(source: SearchSource, tool: str, arguments: dict) -> dict:
    try:
        result = call_tool(source.key, tool, arguments)
    except ToolsError:
        raise ToolsError(f"{source.label} is currently unavailable") from None
    data = result.get("structuredContent")
    if result.get("isError") or not isinstance(data, dict):
        raise ToolsError(f"{source.label} did not return search results. Check the connector authorization.")
    return data


def _gmail_page(source: SearchSource, tool: str, request: SearchInput) -> SearchPage:
    if not request.query:
        raise ToolsError("Enter a Gmail search query", 422)
    arguments = {"query": request.query, "page_size": 15, "include_headers": True}
    if request.cursor:
        arguments["page_token"] = request.cursor
    text = _provider_result(source, tool, arguments).get("result")
    if not isinstance(text, str):
        raise ToolsError("Gmail returned an unexpected response")
    if text.startswith("No messages found for query:"):
        return SearchPage(items=[])

    # The pinned Workspace connector returns plain text in structuredContent.result.
    records = text.split("\n💡 USAGE:", 1)[0]
    pieces = _MESSAGE.split(records)
    items = []
    for message_id, block in zip(pieces[1::2], pieces[2::2], strict=True):
        fields = dict(re.findall(r"^ {5}(Subject|From|Date|Snippet|Web Link): ([^\r\n]*)", block, re.MULTILINE))
        link = fields.get("Web Link", "")
        url = urlsplit(link)
        if (
            url.scheme != "https"
            or url.netloc != "mail.google.com"
            or not url.path.startswith("/mail/")
            or url.fragment.rsplit("/", 1)[-1] != message_id
        ):
            continue
        items.append(SearchItem(
            id=message_id,
            title=fields.get("Subject") or "(no subject)",
            href=link,
            byline=fields.get("From"),
            date=fields.get("Date"),
            snippet=fields.get("Snippet"),
        ))
    if not items:
        raise ToolsError("Gmail did not return a usable source link")
    next_page = _NEXT_MESSAGE_PAGE.search(text)
    return SearchPage(items=items, next_cursor=next_page.group(1) if next_page else None)


def _notebook_page(source: SearchSource, tool: str, request: SearchInput) -> SearchPage:
    query = request.query.casefold()
    cursor = request.cursor
    # Gemini Notebook lists accessible notebooks and supports owner filtering.
    # Title matching is local. Keep the next page available if more remain.
    for _ in range(4):
        arguments = {"pageSize": 50}
        if cursor:
            arguments["pageToken"] = cursor
        data = _provider_result(source, tool, arguments)
        notebooks = data.get("notebooks", [])
        if not isinstance(notebooks, list):
            raise ToolsError("Gemini Notebook returned an unexpected response")
        items = []
        for notebook in notebooks:
            if not isinstance(notebook, dict):
                continue
            name = notebook.get("name")
            title = notebook.get("displayName")
            if not isinstance(name, str) or not isinstance(title, str) or query not in title.casefold():
                continue
            match = _NOTEBOOK.fullmatch(name)
            if match:
                items.append(SearchItem(
                    id=name,
                    title=title,
                    date=notebook.get("createTime"),
                    href=f"https://notebook.google.com/notebook/{quote(match.group(1), safe='')}",
                ))
        next_cursor = data.get("nextPageToken")
        if items or not next_cursor or next_cursor == cursor:
            return SearchPage(items=items, next_cursor=next_cursor if next_cursor != cursor else None)
        cursor = next_cursor
    return SearchPage(items=[], next_cursor=cursor)


def search_connected(request: SearchInput) -> SearchPage:
    binding = _bindings().get(request.source)
    if not binding:
        raise ToolsError("This connected search source is unavailable", 404)
    source, tool = binding
    if source.kind == "gmail":
        return _gmail_page(source, tool, request)
    return _notebook_page(source, tool, request)
