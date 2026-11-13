"""Overwrite a Delta table on B2 from a stream of record batches with bounded memory (one Parquet file at a time).

Why: with deltalake 0.22.3 both writer engines held far more than the data in memory on ovh-files (whose RAM is shared):
the rust engine collects the whole reader, and the pyarrow engine's dataset writer queues up to 64M rows before it
applies backpressure; a 5.3M-row write of casevault.index.files passed 3.2-4.4 GB RSS (2026-11-13). This does what the
pyarrow engine does (Parquet files through DeltaStorageHandler, file statistics, one overwrite commit) but writes one
file of at most ``rows_per_file`` rows at a time, so memory is one file's worth of rows.
Row groups are large (250k rows): readers on B2 pay one ranged GET per column chunk, and 50k-row groups made an
unfiltered scan of casevault.index.files take 32 s instead of about 7 s (2026-11-13).

Inputs: table URI, an iterable of pyarrow RecordBatches, the pyarrow schema, storage options.
Output: one Delta commit (overwrite, or creation when the table does not exist yet); returns the new version.
Side effects: Parquet files under the table location, then the commit. A failure before the commit leaves only
  unreferenced Parquet files (never part of any version). One writer per table, as everywhere on B2.
Used by: unity_index_port.py and unity_files_refresh_b2.py (both import it from this folder).
Byline: Claude Code · Opus 5.5 · 2026-11-13
"""

import json
import uuid
from datetime import datetime, timezone

import pyarrow as pa
import pyarrow.fs as pa_fs
import pyarrow.parquet as pq
from deltalake import DeltaTable
from deltalake._internal import (
    DeltaFileSystemHandler as _Handler,  # noqa: F401 (import check only)
)
from deltalake.exceptions import TableNotFoundError
from deltalake.writer import (
    AddAction,
    DeltaJSONEncoder,
    DeltaStorageHandler,
    get_file_stats_from_metadata,
    get_num_idx_cols_and_stats_columns,
    write_deltalake_pyarrow,
)


def overwrite(
    uri, batches, schema, storage_options, rows_per_file=500_000, rows_per_group=250_000
):
    """Write *batches* (cast to *schema*) as the whole new content of the Delta table at *uri*; return the version."""
    try:
        table = DeltaTable(uri, storage_options=storage_options)
    except TableNotFoundError:
        table = None
    if table is not None:
        handler = DeltaStorageHandler.from_table(
            table=table._table, options=storage_options
        )
        version = table.version()
    else:
        handler = DeltaStorageHandler(uri, options=storage_options)
        version = -1
    fs = pa_fs.PyFileSystem(handler)
    num_cols, stats_cols = get_num_idx_cols_and_stats_columns(
        table._table if table is not None else None, None
    )
    stem = f"{version + 1}-{uuid.uuid4()}"
    actions, pending, pending_rows, index = [], [], 0, 0

    def flush():
        nonlocal pending, pending_rows, index
        if not pending:
            return
        path = f"{stem}-{index}.parquet"
        collector = []
        with fs.open_output_stream(path) as sink:
            pq.write_table(
                pa.Table.from_batches(pending, schema=schema),
                sink,
                row_group_size=rows_per_group,
                metadata_collector=collector,
                use_compliant_nested_type=False,
            )
        metadata = collector[0]
        stats = get_file_stats_from_metadata(
            metadata, num_indexed_cols=num_cols, columns_to_collect_stats=stats_cols
        )
        size = fs.get_file_info(path).size
        actions.append(
            AddAction(
                path,
                size,
                {},
                int(datetime.now(timezone.utc).timestamp() * 1000),
                True,
                json.dumps(stats, cls=DeltaJSONEncoder),
            )
        )
        pending, pending_rows, index = [], 0, index + 1

    for batch in batches:
        batch = pa.Table.from_batches([batch]).cast(schema)
        for piece in batch.to_batches():
            pending.append(piece)
            pending_rows += piece.num_rows
            if pending_rows >= rows_per_file:
                flush()
    flush()
    if table is None:
        write_deltalake_pyarrow(
            uri, schema, actions, "error", [], None, None, None, storage_options, None
        )
    else:
        table._table.create_write_transaction(actions, "overwrite", [], schema, None)
    return DeltaTable(uri, storage_options=storage_options).version()
