"""chat-rag CLI: schema, ingest, query, purge-test-data.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

import typer
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from .catalog import identify
from .config import Config
from .embeddings import RemoteEmbeddings
from .graph import extract_and_link
from .llm import make_llm
from .loaders import load
from .retrieve import HybridRetriever
from .schema import statements
from .store import apply_schema, connect, ingest_session, purge_run, run, vector_store

app = typer.Typer(no_args_is_help=True, help="AI-chat corpus -> SurrealDB multi-model RAG")


@app.command("print-schema")
def print_schema() -> None:
    """Print the SurrealQL DEFINE statements for the configured embedding dimension (no connection)."""
    typer.echo(statements(Config.load().embedding_dimensions))


@app.command()
def ingest(
    paths: list[str] = typer.Argument(..., help="Chat files: Claude Code/Codex .jsonl, claude.ai/ChatGPT export .json"),
    graph: bool = typer.Option(True, help="Extract entities with the LLM and write mentions edges"),
    limit_turns: int = typer.Option(0, help="Keep only the first N turns of each session (0 = all)"),
) -> None:
    cfg = Config.load()
    conn = connect(cfg)
    apply_schema(conn, cfg)
    vs = vector_store(conn, cfg, RemoteEmbeddings(cfg))
    total = {"sessions": 0, "chunks": 0, "entities": 0, "mentions": 0}
    for path in paths:
        ident = identify(path, cfg.si_dsn)
        for session in load(path, cfg.probata_root):
            if limit_turns:
                session.turns = session.turns[:limit_turns]
            if not session.turns:
                continue
            res, docs = ingest_session(conn, vs, cfg, session, ident)
            total["sessions"] += res.sessions
            total["chunks"] += res.chunks
            if graph:
                g = extract_and_link(conn, cfg, docs)
                total["entities"] += g.entities
                total["mentions"] += g.mentions
            typer.echo(
                f"{session.platform} {session.session_id}: {len(session.turns)} turns, {res.chunks} chunks"
                f" (si_copy_id={ident.si_copy_id})"
            )
    typer.echo(f"done {total}")


@app.command()
def query(
    text: str,
    k: int = typer.Option(8, help="Fused hits"),
    answer: bool = typer.Option(False, help="Also answer from the retrieved context with the LLM"),
    platform: str = typer.Option("", help="Filter: claude-code | codex | claude-ai | chatgpt"),
) -> None:
    cfg = Config.load()
    conn = connect(cfg)
    retriever = HybridRetriever(conn=conn, embeddings=RemoteEmbeddings(cfg), k=k, filter_platform=platform or None)
    docs = retriever.invoke(text)
    for d in docs:
        m = d.metadata
        typer.echo(f"[{m['via']}] {m['platform']} {m['session_id']} #{m['seq']} {m['role']} {m.get('ts')}\n    {d.page_content[:220]!r}")
    if answer:
        context = "\n\n".join(f"({d.metadata['role']}, {d.metadata.get('ts')}) {d.page_content}" for d in docs)
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", "Answer from the chat excerpts only; say when they do not contain the answer. These are AI chats: context, never evidence."),
                ("user", "Excerpts:\n{context}\n\nQuestion: {question}"),
            ]
        )
        typer.echo("\nANSWER:\n" + (prompt | make_llm(cfg) | StrOutputParser()).invoke({"context": context, "question": text}))


@app.command("purge-test-data")
def purge_test_data(tag: str = typer.Option("", help="Run tag to purge; defaults to CHAT_RAG_RUN_TAG")) -> None:
    """Delete every row created under a run tag. Refuses the tag 'prod'."""
    cfg = Config.load()
    tag = tag or cfg.run_tag
    if tag == "prod":
        raise typer.BadParameter("refusing to purge run tag 'prod'; set CHAT_RAG_RUN_TAG to the test tag")
    conn = connect(cfg)
    typer.echo(f"purged {purge_run(conn, tag)}")
    for table in ("source", "session", "chunk", "entity", "has_chunk", "mentions"):
        n = run(conn, f"SELECT count() FROM {table} GROUP ALL")[0]
        typer.echo(f"remaining {table}: {n[0]['count'] if n else 0}")


if __name__ == "__main__":
    app()
