### D-05 — Schema style

**Status: RESOLVED**

Use schema-full records for material analytical objects wherever the deployed SurrealDB version supports the required constraints.

Required families:

```text
ctx_source
ctx_source_version
ctx_locator
ctx_content_unit
ctx_source_family
ctx_transformation
ctx_import_run
ctx_validation_result
ctx_import_failure
ctx_entity
ctx_entity_mention
ctx_identity_assertion
ctx_statement
ctx_proposition
ctx_event_account
ctx_event_cluster
ctx_relationship_assertion
ana_observation
ana_pattern_instance
ana_hypothesis
ana_alternative_explanation
ana_missing_context
ana_finding
ana_finding_revision
ana_review
legal_authority
legal_element
legal_theory
legal_argument
legal_vulnerability
handoff_candidate
handoff_authorization
handoff_workflow_ref
completed_artifact_ref
```

Do not use one universal confidence value. Store extraction, identity, temporal, source-independence, and interpretation uncertainty separately.

