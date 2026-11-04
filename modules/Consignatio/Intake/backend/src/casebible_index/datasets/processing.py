"""Provide source-preserving parser and Chonkie units for dataset Activities.

Inputs: one pinned original's bytes or retained parser records. Outputs: exact
native records and source-located chunk slices. Effects: local CPU only; source
fetch, publication, retries and orchestration belong to their separate Activities.
"""

import io
from importlib.metadata import version

from ..context.models import SourceVersion
from .store import DatasetError


def parse_document(source: dict, parser_id: str, raw: bytes, generation_id: str) -> dict:
    """Parse one explicitly selected native format while retaining structural locators.

    Inputs: immutable source pin, parser ID, bounded bytes and generation. Outputs:
    records, parser identity and warnings. Effects: CPU only; no source/database
    writes, implicit OCR, model calls or evidence promotion.
    """
    records, warnings = [], []
    if parser_id in {"plain_text", "markdown", "utf8-text"}:
        text = raw.decode("utf-8-sig", errors="strict")
        records = [
            {
                "native_id": "text",
                "ordinal": 0,
                "kind": "document_text",
                "content": text,
                "locator": {
                    "kind": "decoded_text",
                    "encoding": "utf-8",
                    "char_start": 0,
                    "char_end": len(text),
                    "span_unit": "unicode_codepoint",
                },
                "native": {},
            }
        ]
        parser_version = "utf8-exact-v1"
    elif parser_id == "pdf":
        from pypdf import PdfReader

        document = PdfReader(io.BytesIO(raw))
        if len(document.pages) > 5000:
            raise DatasetError("PDF page count exceeds explicit parser bound", 413)
        for index, page in enumerate(document.pages):
            text = page.extract_text() or ""
            records.append(
                {
                    "native_id": f"page-{index + 1}",
                    "ordinal": index,
                    "kind": "pdf_page",
                    "content": text,
                    "locator": {
                        "page": index + 1,
                        "kind": "pdf_text_layer",
                        "span_unit": "unicode_codepoint",
                    },
                    "native": {"mediabox": [str(item) for item in page.mediabox]},
                }
            )
            if not text.strip():
                warnings.append(f"Page {index + 1} has no text layer; OCR was not run")
        parser_version = "pypdf-" + version("pypdf")
    elif parser_id == "docx":
        from docx import Document

        document = Document(io.BytesIO(raw))
        # iter_inner_content preserves interleaving of tables and paragraphs.
        from docx.table import Table

        for block_index, block in enumerate(document.iter_inner_content()):
            if isinstance(block, Table):
                for row_index, row in enumerate(block.rows):
                    for column, cell in enumerate(row.cells):
                        records.append(
                            {
                                "native_id": f"table-{block_index}-{row_index}-{column}",
                                "ordinal": len(records),
                                "kind": "table_cell",
                                "content": cell.text,
                                "locator": {
                                    "kind": "docx_cell",
                                    "block": block_index,
                                    "row": row_index,
                                    "column": column,
                                },
                                "native": {},
                            }
                        )
            else:
                records.append(
                    {
                        "native_id": f"paragraph-{block_index}",
                        "ordinal": len(records),
                        "kind": "paragraph",
                        "content": block.text,
                        "locator": {"kind": "docx_paragraph", "block": block_index},
                        "native": {"style": block.style.name if block.style else None},
                    }
                )
        parser_version = "python-docx-" + version("python-docx")
    else:
        from ..context.imports import PROFILES, NativeImport, decode_import

        if parser_id not in PROFILES:
            raise DatasetError("Selected native parser is not registered", 422)
        request = NativeImport(
            source=SourceVersion.model_validate(source),
            generation_id=generation_id,
            profile=parser_id,
        )
        batch = decode_import(request, raw)
        records = [record.model_dump(mode="json") for record in batch.records]
        parser_version = batch.generation.parser_version
        warnings = batch.generation.metadata.get("warnings", [])
    if source["source_kind"] == "ai_conversation" and parser_id in {
        "plain_text",
        "markdown",
        "utf8-text",
        "pdf",
        "docx",
    }:
        raise DatasetError("AI conversations require an attributed native conversation parser", 422)
    if len(records) > 20000:
        raise DatasetError("Parser record count exceeds explicit generation bound", 413)
    return {
        "generation_id": generation_id,
        "parser_id": parser_id,
        "parser_version": parser_version,
        "source": source,
        "records": records,
        "warnings": warnings,
    }


def chunk_document(
    parsed: dict, artifact_id: str, config: dict, *, maximum_chunks: int = 4096
) -> dict:
    """Chunk retained parser text with Chonkie and validate every source-coordinate slice.

    Inputs: actual parser artifact, explicit chunker settings and bounds. Outputs:
    generation-scoped chunk bodies/record spans. Effects: local CPU only; AI chats
    require their dedicated scan/tag/split adapter instead of message-level results.
    """
    if parsed["source"]["source_kind"] == "ai_conversation":
        raise DatasetError(
            "AI dataset processing requires the existing scan/tag and topic-split Activities", 503
        )
    if config.get("chunker_id", "chonkie") not in {"chonkie", "recursive"}:
        raise DatasetError(
            "Selected dataset chunker has no registered Activity implementation", 422
        )
    from chonkie import RecursiveChunker

    options = config.get("chunker_config", {})
    if set(options) - {"chunk_size"}:
        raise DatasetError("Recursive dataset chunker supports only explicit chunk_size", 422)
    size = options.get("chunk_size", 1000)
    if type(size) is not int or not 64 <= size <= 12000:
        raise DatasetError("Character chunk_size must be between 64 and 12000", 422)
    chunker = RecursiveChunker(tokenizer="character", chunk_size=size, min_characters_per_chunk=1)
    records = parsed["records"]
    pieces, spans, position = [], [], 0
    for record in records:
        text = record.get("content") or ""
        if not isinstance(text, str):
            raise DatasetError("Native parser produced non-text chunk content", 422)
        pieces.append(text)
        spans.append((position, position + len(text), record))
        position += len(text) + 1
    full = "\n".join(pieces)
    if not full.strip():
        raise DatasetError(
            "No text is available to chunk; inspect parser warnings or choose OCR", 422
        )
    output = []
    covered_end = 0
    for chunk in chunker.chunk(full):
        start, end = chunk.start_index, chunk.end_index
        if not (
            isinstance(start, int)
            and isinstance(end, int)
            and 0 <= start < end <= len(full)
            and chunk.text == full[start:end]
        ):
            raise DatasetError("Chonkie source offsets did not match the retained parser text", 503)
        if start < covered_end or full[covered_end:start].strip():
            raise DatasetError("Chonkie output overlaps or omits non-whitespace parser text", 503)
        covered_end = end
        source_records = []
        for low, high, record in spans:
            if high > start and low < end:
                source_records.append(
                    {
                        "native_id": record["native_id"],
                        "kind": record["kind"],
                        "role": record.get("role"),
                        "branch_id": record.get("branch_id"),
                        "locator": record["locator"],
                        "record_char_start": max(0, start - low),
                        "record_char_end": min(high, end) - low,
                    }
                )
        output.append(
            {
                "content": chunk.text,
                "ordinal": len(output),
                "locator": {
                    "parse_artifact_id": artifact_id,
                    "span_unit": "unicode_codepoint",
                    "char_start": start,
                    "char_end": end,
                    "records": source_records,
                },
                "metadata": {
                    "parser_id": parsed["parser_id"],
                    "parser_version": parsed["parser_version"],
                    "chunker_id": "chonkie-recursive",
                    "chunker_version": version("chonkie"),
                    "chunker_config": {"tokenizer": "character", "chunk_size": size},
                },
                "keywords": [],
            }
        )
        if len(output) > maximum_chunks:
            raise DatasetError("Chunk generation exceeds the explicit workflow chunk bound", 413)
    if not output:
        raise DatasetError("Chunker produced no chunks for nonempty parser text", 503)
    if full[covered_end:].strip():
        raise DatasetError("Chonkie output omitted trailing parser text", 503)
    return {
        "generation_id": parsed["generation_id"],
        "chunks": output,
        "chunker_id": "chonkie-recursive",
        "chunker_version": version("chonkie"),
    }
