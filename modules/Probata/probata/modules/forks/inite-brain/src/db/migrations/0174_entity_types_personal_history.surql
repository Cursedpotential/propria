-- 0174: widen knowledge_entity.type for personal-history extraction (Propria, 2026-11-11).
-- Adds person, organization, event, document, account to the closed enum; keeps every existing value,
-- so rows written under 0001 stay valid. Must match ENTITY_TYPE_VOCABULARY in
-- src/ai/extractor-internals/types.ts. OVERWRITE so databases migrated under 0001 take the new ASSERT.
DEFINE FIELD OVERWRITE type ON knowledge_entity TYPE string
  ASSERT $value INSIDE ['customer','staff','asset','project','topic','location','person','organization','event','document','account','other'];
