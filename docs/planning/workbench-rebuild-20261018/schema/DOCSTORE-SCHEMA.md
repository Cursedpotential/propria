# Portable content master 0.1.0: full schema and starter

Byline: Codex, 19 October 2026. Owner request in chat `01a13a49-2627-7e40-809e-7d71d43177b6` at 19:18-19:22 EDT. Tags: workbench, probata, portable-master, ai-export-consolidation. This governed record stores the full proposed schema and starter, not a claim that product adapters are implemented.

Local authoritative template: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/schema/portable-master.schema.json`. SHA-256: `c908c3dc0f7e83a054144da7ec0074c6b416ab09c4e41f59c3635b2e51962f72`. The full README below records scope, storage semantics, verification limits and next implementation mapping. Four synthetic packages and 17 negative checks passed locally. No real corpus, database, object storage, quarantine or deployment mutation occurred.

# Portable content master template, version 0.1.0

Owner request, 19 October 2026: create one complete AI-chat master, store attachments once, verify completeness, quarantine redundant exports, and make the schema transferable across platforms, media and formats. This is a proposed interchange and durable-file contract, with synthetic fixtures and an offline checker. It is not a deployed importer or a replacement for existing platform schemas.

The master exists as files in the existing durable object-storage/Case Vault route. Database records point to it and serve search, graph, timeline and review projections. A database outage or replacement must not erase the content or require the retired exports to reconstruct it. The exact production path/writer is an implementation mapping to the existing G19 artifact and placement contracts, not a new storage service.

## Start here

- [Schema](portable-master.schema.json): JSON Schema Draft 2020-12, local definitions, versioned identifier `urn:propria:portable-master:0.1.0`.
- [Blank package](examples/starter/manifest.json): the copyable starting manifest, with an empty [units file](examples/starter/records/units.jsonl). Its unknowns and pending checks are intentional. Set real IDs; do not import the sample IDs into production.
- [AI conversation](examples/ai-chat/manifest.json): two source occurrences contribute two turns and two attachment occurrences pointing to one actual stored attachment object. Source-specific metadata and a Hindsight mark remain present. Inventory mappings are illustrative and verification remains pending.
- [Human messages](examples/human-messages/manifest.json): a third-party device, an imported contact observation and an unresolved relative-time pointer; the observed name is not silently mapped to the device owner or speaker identity.
- [Documents, media and records](examples/documents-media-records/manifest.json): page text, audio offsets, image regions, structured rows, a planned event account and a candidate relation. Missing original binaries are explicitly unresolved, not replaced by OCR or transcripts.
- [Offline validator](validate_template.py) and [results](VALIDATION.json): schema, byte, path, reference and boundary checks. The checker never authorizes quarantine or claims semantic completeness.

## The shared structure

| Part | Necessary or useful information | What must survive transfer |
|---|---|---|
| Manifest | Stable master ID, generation, title, profiles, classification, file list, checks | Reopen a particular generation; preserve historical targets and distinguish draft from complete |
| Sources | Platform, format, native IDs, package membership, original name/hash when known, availability, separate clocks | Every content contribution traces to a source occurrence and exact native locator; hashes do not replace purged bytes |
| Actors | People, agents, accounts, devices, organizations and unresolved contact observations | Source-specific labels and identifiers; explicit device/account/address-book/provider roles; no inferred identity merge |
| Units | Ordered content blocks, native roles, parent/branch/revision, speaker/recipients, native fields | A turn stays a turn, a page stays a page, and a recording segment retains offsets; all can share the same envelope |
| Time | Exact point, bounded interval, relative phrase/pointer or unknown | Original wording, timezone basis and precision; independently retain source creation/export/import/discovery/revision/event clocks when actually known |
| Assets | Verified byte digest/length, media type, stable object version or portable path, occurrences | One stored object reused by many references; distinct filenames/captions/roles survive; different bytes remain different assets |
| Relations | Predicate, typed endpoints, status, sources, time | Existing vocabulary mapping, distinct accounts and disputed assertions; no new global edge taxonomy |
| Annotations | Subject and generation, author, time, notes and independent review marks | Known original, Evidence candidate, Hindsight and Send to Surreal; a selected checkbox never claims completed publication |
| Inventory and coverage | Every independently inventoried input component and its destination or unresolved state | Missing metadata, tool results, attachments, branches or native fields cannot disappear behind matching counts |
| Extensions | Namespaced provider/profile fields and typed payloads | Retain information the common fields cannot express; new platforms need adapters, not destructive flattening |

`kind`, `profiles`, named clocks and relation predicates are extensible. Example names are illustrative mappings, not additions to the canonical Propria taxonomy. A profile documents parser/version, native locator grammar, coordinate units, role/direction semantics, format-specific fields and correspondence rules. Validate profile fields as well as the common schema before promoting a complete package.

Ordered `content` blocks contain text, structured values or asset references. This supports email headers/recipients, tool-call arguments/results, table cells with exact values, PDF pages, audio/video segments, images and future types without making them all conversations. New tool/agent actors and native roles are retained. Unknown native fields go into a namespaced extension or retained payload object; they are not dropped to make validation pass.

## Files, shared bytes and versions

A logical package has `manifest.json`, `records/*.jsonl`, verification receipts and references to the shared asset pool. The examples put their one small asset under `assets/` to work offline. Production assets use the existing durable, versioned object route. No signed URL, temporary workstation path or database-only blob may be the sole durable locator. A portable download resolves and includes the needed asset closure once.

Store verified identical attachment bytes once within the applicable access domain, with one asset ID and multiple source occurrences. Content hashes identify bytes, not people, conversation identity or corroboration. Same-name/different-byte files remain distinct. Preserve an original PDF, image, audio or video file as an asset; its OCR/transcript is a separate derived unit. Do not count copying an entire original ZIP into the master as successful storage deduplication.

One logical conversation has one current master generation. A new generation references unchanged immutable record shards/assets instead of copying every full file. Keep the metadata needed to reopen generations referenced by notes, timeline/graph findings and selections. The minimal offline examples use relative paths; production-to-portable packaging must resolve shared references and produce a self-contained closure. A ZIP is an optional on-demand transfer container, not another permanent full copy beside permanent JSON, HTML and Markdown copies. Preview/render caches are disposable and should have bounded retention.

Portable content consolidation does **not** mean universal database normalization. AI conversation bodies remain outside PostgreSQL and the human-message schema, enter Weaviate as context, and remain ineligible for evidence. The portable record envelope can travel among adapters while PG retains the permitted metadata/receipts and selected structured records. Full custody stays after analysis and explicit owner approval for eligible sources. Hashes used to verify stored package bytes do not start that workflow or become a pre-search gate.

## Completeness and safe export retirement

1. Inventory each actual source package independently before creating the master, including every conversation, branch, field, attachment, tool call/result, created work, sidecar and unparsed member. Preserve native metadata and ambiguous identity rather than inventing joins.
2. Build the union of reliably matched components. Map each inventory item to exact retained units/assets or mark it unresolved. Compare content and structure, not only message counts, file counts or hashes. Conflicting versions remain variants; repeated text in different positions remains separate.
3. Verify actual object bytes, all source-to-master references, metadata/annotation continuity and the complete shared-asset dependency closure. A missing, truncated or unparsed unique component blocks retirement of its contributing export. Retained opaque content requires explicit interpretation/review; the template does not automatically declare it complete.
4. Reopen in a clean reader using **only the master files and their asset closure**, with databases and original exports unavailable. Inspect all supported content classes, branches, files and locators. Separately prove that search/extraction projections can rebuild; do not confuse reconstruction with rerunning expensive extraction.
5. Only after independent receipts pass may the existing Go/Temporal route mark redundant **AI export containers** eligible for reversible quarantine. Whole ZIPs may contain other conversations or shared attachments; every member and every dependent reference must be accounted for before the container qualifies. A transcript alone does not prove that.
6. Quarantine under the owning retention contract/`to_be_deleted` area, or by an explicit reversible catalog designation when an object-store move would imply deletion. Preserve exact before/after locators and availability states. No new permanent-delete operation is authorized. Only the owner permanently deletes quarantined files.

Quarantine still consumes storage. Report active, quarantine and temporary/cache bytes separately; do not advertise physical savings until redundant bytes have actually been removed by the owner. Do not leave an active full export and create a second unnecessary quarantine copy. After owner deletion, source receipts/hashes survive, but exact original-wrapper bytes may no longer be recoverable. A source link must say this rather than silently substitute the master as the original.

This retirement permission is specific to redundant AI exports. Reusing the schema for other sources does not authorize discarding documents, recordings, images, evidence originals or unrelated atomic packages.

## Validation and implementation boundary

Run `python validate_template.py --self-test` from this directory, or pass a package directory. Python `jsonschema` is already available in this workspace; no dependency installation was performed. The checker uses local schema definitions, explicit timestamp validation, safe relative paths, exact byte checks, ID/reference checks, AI boundaries and bounded negative fixtures. It performs no network calls and cannot make corpus or database changes. `--report` writes only the requested report path.

Structural validity allows honestly incomplete packages: unknown dates, missing binaries and pending verification remain visible and searchable. It never changes a pending check to passed. The existing environment lacked the optional default date-time checker, so this validator explicitly checks supported offset-bearing ISO timestamps; unsupported native time representations remain in `original_text` for profile handling.

Neither JSON Schema nor this offline checker proves authentic source identity, semantic completeness, OCR/transcript fidelity, all cross-conversation dependencies, safe source retirement, authorization or a deployed application. Production verification must be a separately owned bounded tool with independently read-back receipts. Adapt this template to current writers before implementation; reuse G19 artifacts, existing source/catalog identity, Go, Temporal and existing viewers. Do not delay the AI-first usable slice behind a universal schema migration.

Relevant design: [AI consolidation](../AI-EXPORT-CONSOLIDATION.md), [G19 portable artifacts](../../probata-remediation-01a1293c-20261011/G19-PORTABLE-ARTIFACTS-AND-REBUILD.md). Format references: [JSON Schema 2020-12 validation](https://json-schema.org/draft/2020-12/json-schema-validation) and [Python jsonschema validation API](https://github.com/python-jsonschema/jsonschema/blob/main/docs/validate.rst). These establish the validation mechanism, not Propria implementation status.

## Complete schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:propria:portable-master:0.1.0",
  "title": "Portable content master template 0.1.0",
  "description": "Proposed portable package with typed records and shared asset objects. Structural validity is not completeness, authenticity, authorization or deployment.",
  "type": "object",
  "properties": {
    "schema_version": {
      "const": "0.1.0"
    },
    "master_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
    },
    "generation": {
      "type": "integer",
      "minimum": 1
    },
    "previous_generation": {
      "$ref": "#/$defs/file"
    },
    "title": {
      "type": "string",
      "minLength": 1
    },
    "created_at": {
      "type": "string",
      "format": "date-time"
    },
    "state": {
      "enum": [
        "draft",
        "complete"
      ]
    },
    "profiles": {
      "type": "array",
      "items": {
        "type": "string",
        "minLength": 1
      },
      "minItems": 1,
      "uniqueItems": true
    },
    "classification": {
      "enum": [
        "ai_context",
        "source_context",
        "mixed_context"
      ]
    },
    "formal_evidence": {
      "const": "not_admitted"
    },
    "sources": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/source"
      },
      "minItems": 1
    },
    "actors": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/actor"
      }
    },
    "record_sets": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/record_set"
      },
      "minItems": 1
    },
    "assets": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/asset"
      }
    },
    "verification": {
      "type": "object",
      "properties": {
        "input_inventory": {
          "$ref": "#/$defs/verification_check"
        },
        "content_coverage": {
          "$ref": "#/$defs/verification_check"
        },
        "cold_reopen": {
          "$ref": "#/$defs/verification_check"
        }
      },
      "required": [
        "input_inventory",
        "content_coverage",
        "cold_reopen"
      ],
      "additionalProperties": false
    },
    "quarantine": {
      "type": "object",
      "properties": {
        "policy": {
          "enum": [
            "none",
            "redundant_ai_exports_only"
          ]
        },
        "state": {
          "enum": [
            "not_requested",
            "blocked",
            "eligible",
            "quarantined"
          ]
        },
        "source_ids": {
          "type": "array",
          "items": {
            "type": "string",
            "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
          },
          "uniqueItems": true
        },
        "operation_receipt": {
          "$ref": "#/$defs/file"
        }
      },
      "required": [
        "policy",
        "state",
        "source_ids"
      ],
      "additionalProperties": false
    },
    "extensions": {
      "type": "object",
      "propertyNames": {
        "pattern": "^[a-z][a-z0-9_-]*[.:][A-Za-z0-9_.:-]+$"
      },
      "additionalProperties": true,
      "description": "Namespaced native/provider data and future fields; never discard unrecognized source fields."
    }
  },
  "required": [
    "schema_version",
    "master_id",
    "generation",
    "title",
    "created_at",
    "state",
    "profiles",
    "classification",
    "formal_evidence",
    "sources",
    "actors",
    "record_sets",
    "assets",
    "verification",
    "quarantine"
  ],
  "additionalProperties": false,
  "$defs": {
    "digest": {
      "type": "object",
      "properties": {
        "algorithm": {
          "const": "sha256"
        },
        "value": {
          "type": "string",
          "pattern": "^[a-f0-9]{64}$"
        },
        "byte_length": {
          "type": "integer",
          "minimum": 0
        }
      },
      "required": [
        "algorithm",
        "value",
        "byte_length"
      ],
      "additionalProperties": false
    },
    "file": {
      "type": "object",
      "properties": {
        "path": {
          "type": "string",
          "minLength": 1
        },
        "digest": {
          "$ref": "#/$defs/digest"
        }
      },
      "required": [
        "path",
        "digest"
      ],
      "additionalProperties": false,
      "description": "Package-relative safe path and exact bytes. No absolute path, parent traversal or external symlink."
    },
    "source_ref": {
      "type": "object",
      "properties": {
        "source_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "locator": {
          "type": "string",
          "minLength": 1
        },
        "member_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "original_fragment_hash": {
          "$ref": "#/$defs/digest"
        }
      },
      "required": [
        "source_id",
        "locator"
      ],
      "additionalProperties": false,
      "description": "Exact source occurrence and native locator. A hash cannot recreate retired bytes."
    },
    "endpoint": {
      "type": "object",
      "properties": {
        "type": {
          "enum": [
            "unit",
            "actor",
            "asset",
            "source",
            "relation"
          ]
        },
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        }
      },
      "required": [
        "type",
        "id"
      ],
      "additionalProperties": false
    },
    "time": {
      "type": "object",
      "properties": {
        "kind": {
          "enum": [
            "point",
            "interval",
            "relative",
            "unknown"
          ]
        },
        "original_text": {
          "type": "string"
        },
        "instant": {
          "type": "string",
          "format": "date-time"
        },
        "earliest": {
          "type": "string",
          "format": "date-time"
        },
        "latest": {
          "type": "string",
          "format": "date-time"
        },
        "precision": {
          "enum": [
            "subsecond",
            "second",
            "minute",
            "hour",
            "day",
            "month",
            "year",
            "unknown"
          ]
        },
        "timezone_basis": {
          "type": "string",
          "minLength": 1
        },
        "anchor_unit_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "pointer_text": {
          "type": "string",
          "minLength": 1
        },
        "relation": {
          "enum": [
            "before",
            "after",
            "same_day",
            "overlaps",
            "during"
          ]
        },
        "offset_min_seconds": {
          "type": "number"
        },
        "offset_max_seconds": {
          "type": "number"
        },
        "basis_refs": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/source_ref"
          }
        },
        "derivation": {
          "type": "string",
          "minLength": 1
        }
      },
      "required": [
        "kind"
      ],
      "additionalProperties": false,
      "allOf": [
        {
          "if": {
            "properties": {
              "kind": {
                "const": "point"
              }
            }
          },
          "then": {
            "required": [
              "instant",
              "precision",
              "timezone_basis"
            ]
          }
        },
        {
          "if": {
            "properties": {
              "kind": {
                "const": "interval"
              }
            }
          },
          "then": {
            "anyOf": [
              {
                "required": [
                  "earliest"
                ]
              },
              {
                "required": [
                  "latest"
                ]
              }
            ]
          }
        },
        {
          "if": {
            "properties": {
              "kind": {
                "const": "relative"
              }
            }
          },
          "then": {
            "required": [
              "original_text",
              "relation"
            ],
            "anyOf": [
              {
                "required": [
                  "anchor_unit_id"
                ]
              },
              {
                "required": [
                  "pointer_text"
                ]
              }
            ]
          }
        },
        {
          "if": {
            "properties": {
              "kind": {
                "const": "unknown"
              }
            }
          },
          "then": {
            "not": {
              "anyOf": [
                {
                  "required": [
                    "instant"
                  ]
                },
                {
                  "required": [
                    "earliest"
                  ]
                },
                {
                  "required": [
                    "latest"
                  ]
                }
              ]
            }
          }
        }
      ],
      "description": "Keep literal time and uncertainty. Do not invent a timestamp, timezone or midpoint."
    },
    "content": {
      "oneOf": [
        {
          "type": "object",
          "properties": {
            "type": {
              "const": "text"
            },
            "text": {
              "type": "string"
            },
            "media_type": {
              "type": "string",
              "minLength": 1
            },
            "language": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": [
            "type",
            "text",
            "media_type"
          ],
          "additionalProperties": false
        },
        {
          "type": "object",
          "properties": {
            "type": {
              "const": "structured"
            },
            "value": {},
            "media_type": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": [
            "type",
            "value",
            "media_type"
          ],
          "additionalProperties": false
        },
        {
          "type": "object",
          "properties": {
            "type": {
              "const": "asset"
            },
            "asset_id": {
              "type": "string",
              "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
            },
            "role": {
              "type": "string",
              "minLength": 1
            },
            "caption": {
              "type": "string"
            }
          },
          "required": [
            "type",
            "asset_id",
            "role"
          ],
          "additionalProperties": false
        }
      ],
      "description": "Ordered blocks preserve text, tool arguments/results, structured records and file references."
    },
    "coordinates": {
      "type": "object",
      "properties": {
        "page": {
          "type": "integer",
          "minimum": 1
        },
        "char_start": {
          "type": "integer",
          "minimum": 0
        },
        "char_end": {
          "type": "integer",
          "minimum": 0
        },
        "start_seconds": {
          "type": "number",
          "minimum": 0
        },
        "end_seconds": {
          "type": "number",
          "minimum": 0
        },
        "bbox": {
          "type": "array",
          "items": {
            "type": "number"
          },
          "minItems": 4,
          "maxItems": 4
        },
        "coordinate_system": {
          "type": "string",
          "minLength": 1
        },
        "sheet": {
          "type": "string",
          "minLength": 1
        },
        "row_key": {
          "type": "string",
          "minLength": 1
        },
        "json_pointer": {
          "type": "string"
        }
      },
      "required": [],
      "additionalProperties": false,
      "description": "Profile defines units and coordinate basis; retain native locator too. End offsets are exclusive."
    },
    "actor": {
      "type": "object",
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "kind": {
          "enum": [
            "person",
            "agent",
            "account",
            "device",
            "organization",
            "unknown"
          ]
        },
        "labels": {
          "type": "array",
          "items": {
            "type": "string",
            "minLength": 1
          }
        },
        "identifiers": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "scheme": {
                "type": "string",
                "minLength": 1
              },
              "value": {
                "type": "string",
                "minLength": 1
              },
              "source_refs": {
                "type": "array",
                "items": {
                  "$ref": "#/$defs/source_ref"
                },
                "minItems": 1
              }
            },
            "required": [
              "scheme",
              "value",
              "source_refs"
            ],
            "additionalProperties": false
          }
        },
        "source_refs": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/source_ref"
          }
        },
        "extensions": {
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z][a-z0-9_-]*[.:][A-Za-z0-9_.:-]+$"
          },
          "additionalProperties": true,
          "description": "Namespaced native/provider data and future fields; never discard unrecognized source fields."
        }
      },
      "required": [
        "id",
        "kind",
        "labels"
      ],
      "additionalProperties": false,
      "description": "Contact label, device, account and person are distinct observations until explicitly resolved."
    },
    "source": {
      "type": "object",
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "kind": {
          "type": "string",
          "minLength": 1
        },
        "platform": {
          "type": "string",
          "minLength": 1
        },
        "format": {
          "type": "string",
          "minLength": 1
        },
        "classification": {
          "enum": [
            "ai_context",
            "source_context",
            "derived_context"
          ]
        },
        "original_name": {
          "type": "string",
          "minLength": 1
        },
        "original_digest": {
          "$ref": "#/$defs/digest"
        },
        "native_ids": {
          "type": "object",
          "additionalProperties": {
            "type": "string"
          }
        },
        "availability": {
          "enum": [
            "active",
            "quarantined",
            "owner_purged",
            "unknown"
          ]
        },
        "package_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "member_path": {
          "type": "string",
          "minLength": 1
        },
        "origin_uri": {
          "type": "string",
          "minLength": 1
        },
        "times": {
          "type": "object",
          "additionalProperties": {
            "$ref": "#/$defs/time"
          }
        },
        "role_bindings": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "role": {
                "enum": [
                  "device_owner",
                  "account_owner",
                  "data_provider",
                  "address_book_owner",
                  "exporter",
                  "custodian"
                ]
              },
              "actor_id": {
                "type": "string",
                "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
              },
              "basis": {
                "type": "string",
                "minLength": 1
              },
              "status": {
                "enum": [
                  "observed",
                  "owner_asserted",
                  "unresolved"
                ]
              }
            },
            "required": [
              "role",
              "actor_id",
              "basis",
              "status"
            ],
            "additionalProperties": false
          }
        },
        "extensions": {
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z][a-z0-9_-]*[.:][A-Za-z0-9_.:-]+$"
          },
          "additionalProperties": true,
          "description": "Namespaced native/provider data and future fields; never discard unrecognized source fields."
        }
      },
      "required": [
        "id",
        "kind",
        "platform",
        "format",
        "classification",
        "availability"
      ],
      "additionalProperties": false,
      "description": "Source receipt, not duplicated payload. Unknown digest is omitted; no pre-search gate. Retirement requires exact-byte source identification."
    },
    "asset": {
      "type": "object",
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "status": {
          "enum": [
            "stored",
            "unresolved"
          ]
        },
        "media_type": {
          "type": "string",
          "minLength": 1
        },
        "digest": {
          "$ref": "#/$defs/digest"
        },
        "path": {
          "type": "string",
          "minLength": 1
        },
        "object_locator": {
          "type": "object",
          "properties": {
            "store": {
              "type": "string",
              "minLength": 1
            },
            "key": {
              "type": "string",
              "minLength": 1
            },
            "version": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": [
            "store",
            "key",
            "version"
          ],
          "additionalProperties": false
        },
        "occurrences": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "source_ref": {
                "$ref": "#/$defs/source_ref"
              },
              "original_name": {
                "type": "string",
                "minLength": 1
              },
              "native_media_type": {
                "type": "string",
                "minLength": 1
              },
              "role": {
                "type": "string",
                "minLength": 1
              }
            },
            "required": [
              "source_ref",
              "role"
            ],
            "additionalProperties": false
          },
          "minItems": 1
        },
        "unresolved_reason": {
          "type": "string",
          "minLength": 1
        },
        "extensions": {
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z][a-z0-9_-]*[.:][A-Za-z0-9_.:-]+$"
          },
          "additionalProperties": true,
          "description": "Namespaced native/provider data and future fields; never discard unrecognized source fields."
        }
      },
      "required": [
        "id",
        "status",
        "media_type",
        "occurrences"
      ],
      "additionalProperties": false,
      "allOf": [
        {
          "if": {
            "properties": {
              "status": {
                "const": "stored"
              }
            }
          },
          "then": {
            "required": [
              "digest"
            ],
            "anyOf": [
              {
                "required": [
                  "path"
                ]
              },
              {
                "required": [
                  "object_locator"
                ]
              }
            ]
          }
        },
        {
          "if": {
            "properties": {
              "status": {
                "const": "unresolved"
              }
            }
          },
          "then": {
            "required": [
              "unresolved_reason"
            ]
          }
        }
      ],
      "description": "One verified digest/size object per access domain; keep distinct occurrence metadata. Offline packages need path; durable online objects have exact-version locators."
    },
    "unit": {
      "type": "object",
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "kind": {
          "type": "string",
          "minLength": 1
        },
        "classification": {
          "enum": [
            "ai_context",
            "source_context",
            "derived_context"
          ]
        },
        "content": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/content"
          },
          "minItems": 1
        },
        "source_refs": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/source_ref"
          },
          "minItems": 1
        },
        "parent_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "branch_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "revision_of": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "order": {
          "type": "integer",
          "minimum": 0
        },
        "actor_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "recipient_ids": {
          "type": "array",
          "items": {
            "type": "string",
            "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
          },
          "uniqueItems": true
        },
        "native_role": {
          "type": "string",
          "minLength": 1
        },
        "tool_call_id": {
          "type": "string",
          "minLength": 1
        },
        "times": {
          "type": "object",
          "additionalProperties": {
            "$ref": "#/$defs/time"
          }
        },
        "coordinates": {
          "$ref": "#/$defs/coordinates"
        },
        "status": {
          "enum": [
            "observed",
            "extracted",
            "owner_corrected",
            "unresolved"
          ]
        },
        "extensions": {
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z][a-z0-9_-]*[.:][A-Za-z0-9_.:-]+$"
          },
          "additionalProperties": true,
          "description": "Namespaced native/provider data and future fields; never discard unrecognized source fields."
        }
      },
      "required": [
        "id",
        "kind",
        "classification",
        "content",
        "source_refs"
      ],
      "additionalProperties": false,
      "description": "Message, page, media segment, structured record or extracted account. Kinds are profile mappings, not a replacement global taxonomy."
    },
    "relation": {
      "type": "object",
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "predicate": {
          "type": "string",
          "minLength": 1
        },
        "from": {
          "$ref": "#/$defs/endpoint"
        },
        "to": {
          "$ref": "#/$defs/endpoint"
        },
        "status": {
          "enum": [
            "observed",
            "candidate",
            "owner_asserted",
            "disputed",
            "retracted"
          ]
        },
        "source_refs": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/source_ref"
          },
          "minItems": 1
        },
        "times": {
          "type": "object",
          "additionalProperties": {
            "$ref": "#/$defs/time"
          }
        },
        "extensions": {
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z][a-z0-9_-]*[.:][A-Za-z0-9_.:-]+$"
          },
          "additionalProperties": true,
          "description": "Namespaced native/provider data and future fields; never discard unrecognized source fields."
        }
      },
      "required": [
        "id",
        "predicate",
        "from",
        "to",
        "status",
        "source_refs"
      ],
      "additionalProperties": false,
      "description": "Map existing graph vocabulary. Keep assertion/account identity and conflicts, not just accepted truth."
    },
    "annotation": {
      "type": "object",
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "subject": {
          "$ref": "#/$defs/endpoint"
        },
        "subject_generation": {
          "type": "integer",
          "minimum": 1
        },
        "author_actor_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "recorded_at": {
          "type": "string",
          "format": "date-time"
        },
        "marks": {
          "type": "object",
          "properties": {
            "known_original": {
              "type": "boolean"
            },
            "evidence_candidate": {
              "type": "boolean"
            },
            "hindsight": {
              "type": "boolean"
            },
            "send_to_surreal": {
              "type": "boolean"
            }
          },
          "required": [],
          "additionalProperties": false
        },
        "note": {
          "type": "string"
        },
        "extensions": {
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z][a-z0-9_-]*[.:][A-Za-z0-9_.:-]+$"
          },
          "additionalProperties": true,
          "description": "Namespaced native/provider data and future fields; never discard unrecognized source fields."
        }
      },
      "required": [
        "id",
        "subject",
        "subject_generation",
        "author_actor_id",
        "recorded_at",
        "marks"
      ],
      "additionalProperties": false,
      "description": "Owner overlays, not custody or completed publication. AI context is ineligible for evidence. Frozen generations stay immutable."
    },
    "inventory_item": {
      "type": "object",
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "source_ref": {
          "$ref": "#/$defs/source_ref"
        },
        "component_kind": {
          "type": "string",
          "minLength": 1
        },
        "expectation": {
          "type": "string",
          "minLength": 1
        }
      },
      "required": [
        "id",
        "source_ref",
        "component_kind",
        "expectation"
      ],
      "additionalProperties": false,
      "description": "Inventory input members/fields/branches/assets independently before consolidation, including unknowns."
    },
    "coverage": {
      "type": "object",
      "properties": {
        "inventory_id": {
          "type": "string",
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]*$"
        },
        "disposition": {
          "enum": [
            "represented",
            "retained_opaque",
            "unresolved"
          ]
        },
        "targets": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/endpoint"
          }
        },
        "explanation": {
          "type": "string",
          "minLength": 1
        }
      },
      "required": [
        "inventory_id",
        "disposition",
        "targets",
        "explanation"
      ],
      "additionalProperties": false,
      "allOf": [
        {
          "if": {
            "properties": {
              "disposition": {
                "enum": [
                  "represented",
                  "retained_opaque"
                ]
              }
            }
          },
          "then": {
            "properties": {
              "targets": {
                "minItems": 1
              }
            }
          }
        }
      ],
      "description": "Each input component has one decision. Counts alone cannot prove completeness. Opaque material blocks automatic retirement."
    },
    "record_set": {
      "type": "object",
      "properties": {
        "kind": {
          "enum": [
            "units",
            "relations",
            "annotations",
            "coverage",
            "inventory"
          ]
        },
        "path": {
          "type": "string",
          "minLength": 1
        },
        "digest": {
          "$ref": "#/$defs/digest"
        },
        "record_count": {
          "type": "integer",
          "minimum": 0
        },
        "format": {
          "const": "jsonl"
        }
      },
      "required": [
        "kind",
        "path",
        "digest",
        "record_count",
        "format"
      ],
      "additionalProperties": false
    },
    "verification_check": {
      "type": "object",
      "properties": {
        "status": {
          "enum": [
            "pending",
            "passed",
            "failed"
          ]
        },
        "receipt": {
          "$ref": "#/$defs/file"
        },
        "scope": {
          "type": "string",
          "minLength": 1
        },
        "performed_at": {
          "type": "string",
          "format": "date-time"
        }
      },
      "required": [
        "status"
      ],
      "additionalProperties": false,
      "allOf": [
        {
          "if": {
            "properties": {
              "status": {
                "const": "passed"
              }
            }
          },
          "then": {
            "required": [
              "receipt",
              "scope",
              "performed_at"
            ]
          }
        }
      ]
    }
  },
  "allOf": [
    {
      "if": {
        "properties": {
          "quarantine": {
            "properties": {
              "state": {
                "enum": [
                  "eligible",
                  "quarantined"
                ]
              }
            }
          }
        }
      },
      "then": {
        "properties": {
          "state": {
            "const": "complete"
          },
          "quarantine": {
            "properties": {
              "policy": {
                "const": "redundant_ai_exports_only"
              },
              "source_ids": {
                "minItems": 1
              }
            }
          },
          "verification": {
            "properties": {
              "input_inventory": {
                "properties": {
                  "status": {
                    "const": "passed"
                  }
                }
              },
              "content_coverage": {
                "properties": {
                  "status": {
                    "const": "passed"
                  }
                }
              },
              "cold_reopen": {
                "properties": {
                  "status": {
                    "const": "passed"
                  }
                }
              }
            }
          }
        }
      }
    }
  ]
}
```

## Minimal starter manifest

```json
{
  "schema_version": "0.1.0",
  "master_id": "master:sample-starter",
  "generation": 1,
  "title": "SYNTHETIC TEMPLATE: starter",
  "created_at": "2026-10-19T23:22:00Z",
  "state": "draft",
  "profiles": [
    "example.starter:0.1"
  ],
  "classification": "source_context",
  "formal_evidence": "not_admitted",
  "sources": [
    {
      "id": "source:replace-me",
      "kind": "unknown",
      "platform": "unknown",
      "format": "unknown",
      "classification": "source_context",
      "availability": "unknown"
    }
  ],
  "actors": [],
  "record_sets": [
    {
      "kind": "units",
      "path": "records/units.jsonl",
      "digest": {
        "algorithm": "sha256",
        "value": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "byte_length": 0
      },
      "record_count": 0,
      "format": "jsonl"
    }
  ],
  "assets": [],
  "verification": {
    "input_inventory": {
      "status": "pending"
    },
    "content_coverage": {
      "status": "pending"
    },
    "cold_reopen": {
      "status": "pending"
    }
  },
  "quarantine": {
    "policy": "none",
    "state": "not_requested",
    "source_ids": []
  },
  "extensions": {
    "example.notice": "Synthetic records only; not real case data or semantic completeness receipts."
  }
}
```

The starter also requires the empty file `records/units.jsonl` with the declared empty-file digest/length. Other examples and the offline validator remain local package artifacts. Hosted availability of this record does not prove embeddings/indexing, generic repository mirroring or Git commit/push.
