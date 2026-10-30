"""Manage fresh datasets through the existing hosted SurrealFS application.

Inputs: authenticated dataset selections and original references. Outputs: durable
dataset revisions, documents, chunks and retrieval results. Effects: explicit
derived-app writes only; original storage/catalog and evidence remain independent.
"""
