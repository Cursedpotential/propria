# Memory Bridge Module for Propria Engram-to-Memsearch Indexing

"""Narrow Propria Engram-to-Memsearch indexing integration.

This module provides the Engram-to-Memsearch indexing bridge, enabling
conversation data from the Engram API to be indexed into the Memsearch/Milvus
system for semantic search and retrieval. Supports pagination, incremental
upserts, revision refresh, and full conversation deletion reconciliation.

Usage:
    python -m memory_bridge.cli --help
    python -m memory_bridge.cli --dry-run
"""

__version__ = "0.1.0"
