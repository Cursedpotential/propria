# Community tools for extraction, retrieval and review

2026-12-21 · Propria / Probata · Research register

41 links from Matt and 6 related references. Duplicate links appear once. The repository activity date is the latest push reported for the entire repository at inspection. It does not prove that a package is maintained or that its published build matches the source.

Nemo research agent using NVIDIA Nemotron 3.5 Lightning 30B A3B with Codex review. Public documentation and selected source files were read separately for each tool. The repository links pin the revisions inspected. The direct links lead to the requested pages. No private records were included in the research prompts.

Tested means a bounded local check. Inspected means a source or interface check. Inspect marks a proposed evaluation. Later and Reference are saved leads. Blocked records an observed implementation gap. An archived repository is marked separately.

## Where to start

For message extraction, compare GLiNER ONNX with the existing source-aligned pipeline on the same records. Check companion roles, generic destinations, negation and ambiguous time. For attachments, evaluate AnyDoc and PDF Inspector before OCR. Keep sentiment scores distinct from event labels.

The [message extraction handoff](../handoffs/HANDOFF-2026-12-21-contextual-search.md) records the sample limits and unresolved errors.

## Categories

- [Entities and roles](#entities-and-roles)
- [Time and schedules](#time-and-schedules)
- [Interchange](#interchange)
- [Document processing](#document-processing)
- [Retrieval evaluation](#retrieval-evaluation)
- [Sentiment](#sentiment)
- [Web collection](#web-collection)
- [Public research](#public-research)
- [Agent tooling](#agent-tooling)
- [Workspaces](#workspaces)

## Entities and roles

### [@factset/sdk-factsetner](https://www.npmjs.com/package/@factset/sdk-factsetner)

**Later · Owner link · Repo push 2026-12-17**

Extract named entities from unstructured or semi-structured text via FactSet NER API.

- Advanced NER extraction with entity type filtering.
- Offset and lookup inclusion support.
- Proxy configuration via ApiClient.

**Runtime**  TypeScript client and FactSet account.
**Data flow**  Text and entity options produce an API response with entity references.
**Evaluation**  External financial entity service. Verify entitlements and domain fit before sending any material.

[Repository 0736f9ee3](https://github.com/factset/enterprise-sdk/tree/0736f9ee35232a38e9da7da7946342ae42d0cb6c/code/typescript/FactSetNER/v2) · [README.md](https://github.com/factset/enterprise-sdk/blob/0736f9ee35232a38e9da7da7946342ae42d0cb6c/code/typescript/FactSetNER/v2/README.md) · [package.json](https://github.com/factset/enterprise-sdk/blob/0736f9ee35232a38e9da7da7946342ae42d0cb6c/code/typescript/FactSetNER/v2/package.json)

### [@lmoe/gliner-onnx](https://www.npmjs.com/package/@lmoe/gliner-onnx)

**Inspect · Owner link · Repo push 2026-08-22**

ONNX runtime for GLiNER 1 and 2 models enabling zero-shot NER and text classification in JavaScript without PyTorch.

- GLiNER2 zero-shot NER and classification.
- GLiNER1 zero-shot NER only.
- GPU acceleration via CUDA execution providers.

**Runtime**  JavaScript, ONNX Runtime, tokenizer and compatible model artifacts.
**Data flow**  Text and label list input produces entity objects with text label start end score or classification scores.
**Evaluation**  0.2.0 is experimental. Compare labels, exact offsets and memory use on a pinned model before deployment. No weights loaded in this check.

[Repository c1f2937da](https://github.com/lmoe/gliner-onnx.js/tree/c1f2937da282ab38dd61c889d1b0d54cb03c23c7) · [README.md](https://github.com/lmoe/gliner-onnx.js/blob/c1f2937da282ab38dd61c889d1b0d54cb03c23c7/README.md) · [package.json](https://github.com/lmoe/gliner-onnx.js/blob/c1f2937da282ab38dd61c889d1b0d54cb03c23c7/package.json) · [index.ts](https://github.com/lmoe/gliner-onnx.js/blob/c1f2937da282ab38dd61c889d1b0d54cb03c23c7/src/index.ts)

### [@pratikw/detect-ner](https://www.npmjs.com/package/@pratikw/detect-ner)

**Tested · Owner link · Repo push 2026-10-01**

Detect name, address and birth-date spans for a sensitive-data processing pipeline.

- Heuristic name detection with honorific filtering.
- Address pattern matching for international formats.
- DOB detection with context awareness.

**Runtime**  Node.js with optional local model.
**Data flow**  Text input returns spans with values positions and confidence scores.
**Evaluation**  0.3.0 heuristics produced zero name or address spans on 1,899 nonempty messages. The optional ONNX path was not evaluated.

[Repository 6dd17a24c](https://github.com/pratikwayal01/datacloak/tree/6dd17a24c1aaefd8a1f910f21ffaca0ee391918d/packages/ner) · [heuristic.ts](https://github.com/pratikwayal01/datacloak/blob/6dd17a24c1aaefd8a1f910f21ffaca0ee391918d/packages/ner/src/heuristic.ts) · [onnx.ts](https://github.com/pratikwayal01/datacloak/blob/6dd17a24c1aaefd8a1f910f21ffaca0ee391918d/packages/ner/src/onnx.ts) · [README.md](https://github.com/pratikwayal01/datacloak/blob/6dd17a24c1aaefd8a1f910f21ffaca0ee391918d/README.md)

### [@tailrace/recognizer-ner](https://www.npmjs.com/package/@tailrace/recognizer-ner)

**Blocked · Owner link · Repo push 2026-08-12**

Optional entity recognizer for Tailrace. The repository and published package differ.

- Constrained Viterbi decoding with BIOES tagging.
- Fail-open to Tier 0 on model failure.
- Lazy model load with local ONNX path.

**Runtime**  Node.js and a compatible local ONNX model for the repository implementation.
**Data flow**  The current repository describes text to span conversion. The published build failed before inference.
**Evaluation**  Version 0.1.3 threw NotImplementedError locally. The pinned source now describes a Privacy Filter ONNX implementation. Verify a published build and weights before adoption.

[Repository 3e0b8100f](https://github.com/TailraceHQ/tailrace/tree/3e0b8100f29e0ac0dbeadde73ba37f89a778e578/packages/recognizer-ner) · [README.md](https://github.com/TailraceHQ/tailrace/blob/3e0b8100f29e0ac0dbeadde73ba37f89a778e578/packages/recognizer-ner/README.md) · [package.json](https://github.com/TailraceHQ/tailrace/blob/3e0b8100f29e0ac0dbeadde73ba37f89a778e578/packages/recognizer-ner/package.json) · [index.ts](https://github.com/TailraceHQ/tailrace/blob/3e0b8100f29e0ac0dbeadde73ba37f89a778e578/packages/recognizer-ner/src/index.ts)

### [@textactor/ner](https://www.npmjs.com/package/@textactor/ner)

**Inspected · Owner link · Repo push 2023-05-30**

Find names using TextActor domain repositories.

- Actor lookup.
- Name lookup.
- Structured extraction results.

**Runtime**  TypeScript with actor and name repositories.
**Data flow**  Context and known names produce candidate actors.
**Evaluation**  0.3.1 expects actor and name repositories. Assess only after defining the identity reference set.

[Repository 6ffec6a65](https://github.com/textactor/ner/tree/6ffec6a651d9871d713d385fce1a003c1aed2796) · [README.md](https://github.com/textactor/ner/blob/6ffec6a651d9871d713d385fce1a003c1aed2796/README.md) · [package.json](https://github.com/textactor/ner/blob/6ffec6a651d9871d713d385fce1a003c1aed2796/package.json) · [index.ts](https://github.com/textactor/ner/blob/6ffec6a651d9871d713d385fce1a003c1aed2796/src/index.ts)

### [Google LangExtract](https://github.com/google/langextract)

**Tested · Related reference · Repo push 2026-12-16**

Extract structured data from unstructured text with precise source grounding.

- Maps extracted values to exact character spans in source text.
- Enforces consistent output schema via few-shot examples.
- Generates interactive HTML visualization of extracted entities.

**Runtime**  Python with a configured model backend.
**Data flow**  Text, extraction instructions and examples produce source-aligned annotations.
**Evaluation**  1.7.2 exact alignment confirmed 164 of 192 proposed event and role spans. 28 needed review. This measured alignment only.

[Repository 0c2cd083f](https://github.com/google/langextract/tree/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271) · [README.md](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/README.md) · [pyproject.toml](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/pyproject.toml) · [SKILL.md](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/skills/langextract-usage/SKILL.md)

### [Microsoft Azure Language NER](https://learn.microsoft.com/en-us/azure/ai-services/language-service/named-entity-recognition/overview)

**Inspected · Related reference · Repo push 2026-12-21**

Extract named entities from unstructured text using Azure Language service.

- Identify people places organizations quantities.
- Prebuilt entity categories available.
- Custom NER model training supported.

**Runtime**  Azure Language endpoint and client credentials.
**Data flow**  Text sent to the configured service yields categorized spans and confidence scores.
**Evaluation**  Review endpoint, processing boundary and source offsets before considering a hosted comparison. No private request sent.

[Repository e89daffef](https://github.com/Azure/azure-sdk-for-python/tree/e89daffef46805b93087e8b0ebf5d8406da83304/sdk/textanalytics/azure-ai-textanalytics) · [README.md](https://github.com/Azure/azure-sdk-for-python/blob/e89daffef46805b93087e8b0ebf5d8406da83304/sdk/textanalytics/azure-ai-textanalytics/README.md) · [pyproject.toml](https://github.com/Azure/azure-sdk-for-python/blob/e89daffef46805b93087e8b0ebf5d8406da83304/sdk/textanalytics/azure-ai-textanalytics/pyproject.toml)

### [NLTK](https://www.nltk.org/)

**Tested · Owner link · Repo push 2026-12-07**

Python NLP library for text processing and linguistic analysis.

- Tokenization and POS tagging.
- Named entity recognition.
- Corpus and lexical resource access.

**Runtime**  Python with separate tokenizer, tagger and chunker data.
**Data flow**  Text input, linguistic annotations output.
**Evaluation**  3.10.4 produced 16 spans over 36 texts, including capitalization errors. No automatic identity merging.

[Repository af02250e5](https://github.com/nltk/nltk/tree/af02250e57016cfacfc89cd5da6ccfd02a69ee85) · [README.md](https://github.com/nltk/nltk/blob/af02250e57016cfacfc89cd5da6ccfd02a69ee85/README.md) · [install.rst](https://github.com/nltk/nltk/blob/af02250e57016cfacfc89cd5da6ccfd02a69ee85/web/install.rst) · [cli.py](https://github.com/nltk/nltk/blob/af02250e57016cfacfc89cd5da6ccfd02a69ee85/nltk/cli.py) · [__init__.py](https://github.com/nltk/nltk/blob/af02250e57016cfacfc89cd5da6ccfd02a69ee85/nltk/chunk/__init__.py)

### [Open Semantic Search Stanford NER](https://opensemanticsearch.org/enhancer/named_entitiy_recognition/stanford_named_entity_recognizer/)

**Reference · Owner link · Repo push 2022-10-09**

Add Stanford NER annotations to indexed content for faceted search.

- Label people, organizations and locations.
- Complement a curated vocabulary with unseen names.
- Make mentions available to an indexing pipeline.

**Runtime**  Open Semantic ETL and Stanford model resources.
**Data flow**  Text becomes indexed mentions for facet navigation.
**Evaluation**  Review the facet design and how extracted names complement an existing dictionary.

[Repository f51efea6c](https://github.com/opensemanticsearch/open-semantic-etl/tree/f51efea6c18f2862328e68db4e90653fea13cb22) · [enhance_ner_stanford.py](https://github.com/opensemanticsearch/open-semantic-etl/blob/f51efea6c18f2862328e68db4e90653fea13cb22/src/opensemanticetl/enhance_ner_stanford.py)

### [Stanford CoreNLP pipeline](https://stanfordnlp.github.io/CoreNLP/pipeline.html)

**Tested · Owner link · Repo push 2026-12-17**

Java NLP pipeline for tokenization, POS, NER, parsing, coreference and sentiment analysis.

- Tokenization, part-of-speech tagging and lemmas.
- Entity and time mentions.
- Dependency parsing and coreference.

**Runtime**  Java and matching CoreNLP model artifacts.
**Data flow**  Input text file or string, output annotated document in specified format.
**Evaluation**  4.6.0 ran tokenization, POS, lemmas, NER, SUTime and dependency parsing on 36 texts. No location labels in this sample. Pronouns appeared among person labels.

[Repository e31428cdf](https://github.com/stanfordnlp/CoreNLP/tree/e31428cdf39ac13593bb99504d5cd2f8159d342b) · [README.md](https://github.com/stanfordnlp/CoreNLP/blob/e31428cdf39ac13593bb99504d5cd2f8159d342b/README.md) · [pom.xml](https://github.com/stanfordnlp/CoreNLP/blob/e31428cdf39ac13593bb99504d5cd2f8159d342b/pom.xml) · [StanfordCoreNLP.java](https://github.com/stanfordnlp/CoreNLP/blob/e31428cdf39ac13593bb99504d5cd2f8159d342b/src/edu/stanford/nlp/pipeline/StanfordCoreNLP.java)

## Time and schedules

### [Microsoft Recognizers-Text](https://github.com/microsoft/Recognizers-Text)

**Tested · Related reference · Repo push 2026-04-17**

Recognizes numbers, units, and date-time expressions across multiple languages.

- Multi-language entity recognition.
- Supports 11 languages with partial coverage.
- Package distribution via NuGet NPM PyPI.

**Runtime**  Language-specific packages for supported runtimes.
**Data flow**  Text, locale and reference time produce spans with possible normalized values.
**Evaluation**  Python 1.0.2a2 gave 15 time spans on 36 messages and preserved alternative times. The Python release is old. Check language-specific maintenance.

[Repository da7edcff5](https://github.com/microsoft/Recognizers-Text/tree/da7edcff59f669b2a460ab9d400e36298f0d658e) · [README.md](https://github.com/microsoft/Recognizers-Text/blob/da7edcff59f669b2a460ab9d400e36298f0d658e/README.md) · [date_time_recognizer.py](https://github.com/microsoft/Recognizers-Text/blob/da7edcff59f669b2a460ab9d400e36298f0d658e/Python/libraries/recognizers-date-time/recognizers_date_time/date_time/date_time_recognizer.py)

## Interchange

### [@calpano/ddot-parser](https://www.npmjs.com/package/@calpano/ddot-parser)

**Tested · Owner link · Repo push 2026-12-18**

Parse explicitly encoded graph relationships in ddot.it notation.

- Tokenize produces canonical token stream.
- ParseEvents folds tokens into triple events.
- IndexToDdot converts events to ddot format.

**Runtime**  Node.js library or CLI.
**Data flow**  Ddot.it source text. token arrays or triple event arrays via toJson/toJsonl.
**Evaluation**  0.1.1 parsed all 348 generated links without changing endpoints or relation labels. Requires graph notation as input.

[Repository 8367d1a0c](https://github.com/Calpano/ddot.it-syntax-tools/tree/8367d1a0c355e03bb1f30354e47d7e8aa18cfad3) · [README.adoc](https://github.com/Calpano/ddot.it-syntax-tools/blob/8367d1a0c355e03bb1f30354e47d7e8aa18cfad3/README.adoc) · [package.json](https://github.com/Calpano/ddot.it-syntax-tools/blob/8367d1a0c355e03bb1f30354e47d7e8aa18cfad3/package.json) · [index.js](https://github.com/Calpano/ddot.it-syntax-tools/blob/8367d1a0c355e03bb1f30354e47d7e8aa18cfad3/shiki/index.js) · [index.js](https://github.com/Calpano/ddot.it-syntax-tools/blob/8367d1a0c355e03bb1f30354e47d7e8aa18cfad3/parser/index.js)

### [DKPro Cassis](https://github.com/dkpro/dkpro-cassis)

**Tested · Related reference · Repo push 2026-10-25**

Pure-Python UIMA CAS processing library for annotated document manipulation.

- Text SofAs.
- XMI and JSON serialization.
- Type system loading and modification.
- Annotation selection and inheritance.

**Runtime**  Python with a UIMA type system.
**Data flow**  Annotated text and a type system can be serialized and reloaded as XMI.
**Evaluation**  0.12.0 round-tripped 36 XMI documents and 142 reviewed role spans with a custom type system.

[Repository 60cd6a1a1](https://github.com/dkpro/dkpro-cassis/tree/60cd6a1a1583b3b0a8b03e39c9a09937f16aae73) · [README.md](https://github.com/dkpro/dkpro-cassis/blob/60cd6a1a1583b3b0a8b03e39c9a09937f16aae73/README.md) · [pyproject.toml](https://github.com/dkpro/dkpro-cassis/blob/60cd6a1a1583b3b0a8b03e39c9a09937f16aae73/pyproject.toml)

### [DKPro Core](https://dkpro.github.io/dkpro-core/)

**Inspected · Owner link · Repo push 2026-11-24**

Collection of Apache UIMA components for NLP pipelines.

- Wraps third-party NLP tools.
- Provides pipeline recipes.
- Supports multiple languages.
- Integrates with uimaFIT.

**Runtime**  Java, Apache UIMA and component-specific resources.
**Data flow**  UIMA CAS objects as input and output.
**Evaluation**  The Java collection was inspected. Python Cassis performed the separate CAS test below.

[Repository 24b505dfd](https://github.com/dkpro/dkpro-core/tree/24b505dfdf5e768262897b451484e2c4632e95cb) · [README.md](https://github.com/dkpro/dkpro-core/blob/24b505dfdf5e768262897b451484e2c4632e95cb/README.md) · [pom.xml](https://github.com/dkpro/dkpro-core/blob/24b505dfdf5e768262897b451484e2c4632e95cb/pom.xml) · [UDPipeParser.java](https://github.com/dkpro/dkpro-core/blob/24b505dfdf5e768262897b451484e2c4632e95cb/dkpro-core-udpipe-asl/src/main/java/org/dkpro/core/udpipe/UDPipeParser.java)

## Document processing

### [@firecrawl/pdf-inspector](https://www.npmjs.com/package/@firecrawl/pdf-inspector)

**Inspect · Owner link · Repo push 2026-12-10**

Fast Rust library for PDF inspection, classification, and text extraction with smart scanned vs text-based detection.

- Smart classification detects TextBased, Scanned, ImageBased, or Mixed PDFs with confidence score.
- Position-aware text extraction with font info, X/Y coordinates, and automatic multi-column reading order.
- Markdown conversion with headings, bullet/numbered lists, code blocks, tables, and formatting.
- Dual-mode table detection from PDF drawing ops and text alignment heuristics.

**Runtime**  Native library with platform bindings and optional OCR components.
**Data flow**  PDF files produce page classifications, text and region information.
**Evaluation**  1.27.2 is a candidate for local PDF triage. Verify OCR settings and page coordinates.

[Repository fb599f2ff](https://github.com/firecrawl/pdf-inspector/tree/fb599f2ff4637d96c09aa5cbdeaff6893e40bcbc) · [README.md](https://github.com/firecrawl/pdf-inspector/blob/fb599f2ff4637d96c09aa5cbdeaff6893e40bcbc/README.md) · [Cargo.toml](https://github.com/firecrawl/pdf-inspector/blob/fb599f2ff4637d96c09aa5cbdeaff6893e40bcbc/Cargo.toml) · [pyproject.toml](https://github.com/firecrawl/pdf-inspector/blob/fb599f2ff4637d96c09aa5cbdeaff6893e40bcbc/pyproject.toml)

### [Anydoc](https://github.com/firecrawl/anydoc)

**Inspect · Owner link · Repo push 2026-11-18**

Convert Word, PowerPoint, Excel, OpenDocument, RTF, EPUB, CSV, and PDF to clean GitHub-Flavored Markdown.

- Rust core with language bindings.
- Document and spreadsheet conversion.
- Markdown output for downstream indexing.

**Runtime**  Rust library with language bindings.
**Data flow**  Accepts file paths or bytes. optional format name for CSV. outputs Markdown to stdout or file.
**Evaluation**  Compare source text and layout with originals, especially tables, page breaks and attachments.

[Repository 6feb6c2ae](https://github.com/firecrawl/anydoc/tree/6feb6c2aedd69b97fa8af112ffeb187dcf79986e) · [README.md](https://github.com/firecrawl/anydoc/blob/6feb6c2aedd69b97fa8af112ffeb187dcf79986e/README.md) · [Cargo.toml](https://github.com/firecrawl/anydoc/blob/6feb6c2aedd69b97fa8af112ffeb187dcf79986e/Cargo.toml) · [lib.rs](https://github.com/firecrawl/anydoc/blob/6feb6c2aedd69b97fa8af112ffeb187dcf79986e/src/lib.rs)

### [HTML Extractor](https://github.com/firecrawl/html-extractor)

**Inspect · Owner link · Repo push 2026-05-28**

Extracts main article content from raw HTML into clean markdown with page-type detection and confidence scoring.

- Page-type-aware scoring profiles for article, product, listing, forum, documentation.
- Extraction stages include pre-clean, classification, scoring, fallback chain, markdown render.
- Confidence score and metadata returned per extraction.
- Node.js NAPI bindings with pre-built binaries for Linux x64 macOS arm64 Windows x64.

**Runtime**  Rust library with Node bindings.
**Data flow**  Raw HTML string. ExtractResult with markdown string, page_type enum, extraction_quality float, and metadata.
**Evaluation**  Test whether dates, names and surrounding messages survive boilerplate removal.

[Repository 0a2b7432a](https://github.com/firecrawl/html-extractor/tree/0a2b7432a20e356c2254f17e1b0acb2e79d88917) · [README.md](https://github.com/firecrawl/html-extractor/blob/0a2b7432a20e356c2254f17e1b0acb2e79d88917/README.md) · [Cargo.toml](https://github.com/firecrawl/html-extractor/blob/0a2b7432a20e356c2254f17e1b0acb2e79d88917/Cargo.toml) · [lib.rs](https://github.com/firecrawl/html-extractor/blob/0a2b7432a20e356c2254f17e1b0acb2e79d88917/crates/html-extractor/src/lib.rs)

### [LlamaExtract](https://developers.llamaindex.ai/llamaparse/extract/guides/response-format/)

**Inspected · Related reference · Repo push 2026-12-18**

Extract structured data from documents via Llama Cloud REST API.

- Schema-based field extraction.
- Optional field-level citations.
- Confidence metadata where supported.

**Runtime**  LlamaCloud extraction service and credentials.
**Data flow**  Documents and field definitions produce structured results with optional matching text.
**Evaluation**  Check per-field matching text and citations against original bytes. No cloud case upload.

[Repository a1c456531](https://github.com/run-llama/llama-cloud-py/tree/a1c4565313352ead2f4b90148ebe6ba7d291047f) · [README.md](https://github.com/run-llama/llama-cloud-py/blob/a1c4565313352ead2f4b90148ebe6ba7d291047f/README.md) · [pyproject.toml](https://github.com/run-llama/llama-cloud-py/blob/a1c4565313352ead2f4b90148ebe6ba7d291047f/pyproject.toml) · [test_index.py](https://github.com/run-llama/llama-cloud-py/blob/a1c4565313352ead2f4b90148ebe6ba7d291047f/tests/test_index.py)

### [MinerU API](https://github.com/firecrawl/mineru-api)

**Later · Owner link · Repo push 2026-10-24**

Serverless MinerU document processing API for Runpod deployment.

- Processes PDFs and images to structured data.
- Extracts tables, formulas and text.
- Runs on Runpod serverless platforms.
- Handles document conversion pipeline.

**Runtime**  Python, MinerU and Runpod.
**Data flow**  PDF files or images. Structured document data with tables and formulas.
**Evaluation**  Inspect deployment and OCR dependencies before considering scanned records.

[Repository 4ae823ced](https://github.com/firecrawl/mineru-api/tree/4ae823ced50a847a996e888a4fd97435c829e03c) · [README.md](https://github.com/firecrawl/mineru-api/blob/4ae823ced50a847a996e888a4fd97435c829e03c/README.md) · [pyproject.toml](https://github.com/firecrawl/mineru-api/blob/4ae823ced50a847a996e888a4fd97435c829e03c/pyproject.toml)

### [PDFium Rust](https://github.com/firecrawl/pdfium-rs)

**Inspect · Owner link · Repo push 2026-11-17**

Open, inspect, and render PDFs to owned pixel buffers via safe Rust bindings.

- Render pages to owned pixel buffers.
- Extract positioned text and coordinates.
- Thread-safe via process-wide mutex serialization.

**Runtime**  Rust with platform-compatible PDFium.
**Data flow**  PDF pages become pixels and text with page coordinates.
**Evaluation**  Useful for page rendering and visual checks alongside text extraction.

[Repository 1a4c91d0c](https://github.com/firecrawl/pdfium-rs/tree/1a4c91d0c5f80c0da779088ba241bf1e45271cd5) · [README.md](https://github.com/firecrawl/pdfium-rs/blob/1a4c91d0c5f80c0da779088ba241bf1e45271cd5/README.md) · [Cargo.toml](https://github.com/firecrawl/pdfium-rs/blob/1a4c91d0c5f80c0da779088ba241bf1e45271cd5/Cargo.toml) · [ARCHITECTURE.md](https://github.com/firecrawl/pdfium-rs/blob/1a4c91d0c5f80c0da779088ba241bf1e45271cd5/docs/ARCHITECTURE.md)

## Retrieval evaluation

### [Firestarter](https://github.com/firecrawl/firestarter)

**Later · Owner link · Repo push 2025-06-18**

Instantly create AI chatbots for any website with RAG-powered search and OpenAI-compatible API endpoints.

- Crawls websites using Firecrawl API.
- Indexes content into Upstash Search vector database.
- Provides streaming AI responses via Vercel AI SDK.

**Runtime**  Next.js, Firecrawl, Upstash and model provider.
**Data flow**  Website URL and API keys. functional chat interface with API endpoint for querying indexed content.
**Evaluation**  Verify deletion, access filtering and citation accuracy before any private retrieval use.

[Repository db37eb40c](https://github.com/firecrawl/firestarter/tree/db37eb40c50115bc0c131ee89d514ba753ce76ea) · [README.md](https://github.com/firecrawl/firestarter/blob/db37eb40c50115bc0c131ee89d514ba753ce76ea/README.md) · [package.json](https://github.com/firecrawl/firestarter/blob/db37eb40c50115bc0c131ee89d514ba753ce76ea/package.json)

### [Legal retrieval benchmark](https://github.com/firecrawl/benchmark-legal-retrieval)

**Inspect · Owner link · Repo push 2026-11-04**

Benchmark that tests whether a search API finds the official text of a law on model-written legal queries.

- Top-result official-source hit rate.
- Ranked retrieval comparison.
- Reference URLs for each question.

**Runtime**  Python benchmark runner and selected search providers.
**Data flow**  Search results are compared against official reference URLs.
**Evaluation**  Adapt official-source hit metrics to a separate public retrieval evaluation. Verify jurisdiction coverage.

[Repository eda276a85](https://github.com/firecrawl/benchmark-legal-retrieval/tree/eda276a85d31a6c3a554dba20b539ea3d6a111d5) · [README.md](https://github.com/firecrawl/benchmark-legal-retrieval/blob/eda276a85d31a6c3a554dba20b539ea3d6a111d5/README.md) · [pyproject.toml](https://github.com/firecrawl/benchmark-legal-retrieval/blob/eda276a85d31a6c3a554dba20b539ea3d6a111d5/pyproject.toml)

### [Microsoft GraphRAG](https://github.com/microsoft/graphrag)

**Later · Related reference · Repo push 2026-12-21**

Build a searchable graph index from a document collection.

- Entity and relationship extraction.
- Community summaries.
- Local and global retrieval.

**Runtime**  Python indexing and query pipeline with model access.
**Data flow**  Documents become an index of entities, relationships and summaries.
**Evaluation**  Compare graph expansion to direct retrieval on known questions. Co-occurrence cannot establish a companion relationship.

[Repository 9f837908c](https://github.com/microsoft/graphrag/tree/9f837908c0cac04e3673f52db5f64800ac1cadb9) · [README.md](https://github.com/microsoft/graphrag/blob/9f837908c0cac04e3673f52db5f64800ac1cadb9/README.md) · [pyproject.toml](https://github.com/microsoft/graphrag/blob/9f837908c0cac04e3673f52db5f64800ac1cadb9/pyproject.toml) · [overview.md](https://github.com/microsoft/graphrag/blob/9f837908c0cac04e3673f52db5f64800ac1cadb9/docs/index/overview.md)

## Sentiment

### [@nlpjs/sentiment](https://www.npmjs.com/package/@nlpjs/sentiment)

**Tested · Owner link · Repo push 2025-01-09**

Sentiment analysis using dictionary lookup with configurable dictionaries.

- Language-specific dictionaries.
- Tokenizer and stemmer support.
- Polarity scoring.

**Runtime**  Node.js with NLP.js container and language packages.
**Data flow**  Text input with locale returns sentiment score and word count.
**Evaluation**  5.0.0-alpha.5 with the English language package returned native scores. Check dictionary coverage before comparing scales.

[Repository 62731109b](https://github.com/axa-group/nlp.js/tree/62731109b5dc5d9ed727c6e599443fb29eaea798/packages/sentiment) · [README.md](https://github.com/axa-group/nlp.js/blob/62731109b5dc5d9ed727c6e599443fb29eaea798/packages/sentiment/README.md) · [package.json](https://github.com/axa-group/nlp.js/blob/62731109b5dc5d9ed727c6e599443fb29eaea798/packages/sentiment/package.json) · [index.js](https://github.com/axa-group/nlp.js/blob/62731109b5dc5d9ed727c6e599443fb29eaea798/packages/sentiment/src/index.js) · [sentiment-analyzer.js](https://github.com/axa-group/nlp.js/blob/62731109b5dc5d9ed727c6e599443fb29eaea798/packages/sentiment/src/sentiment-analyzer.js)

### [@types/sentiment](https://www.npmjs.com/package/@types/sentiment)

**Reference · Owner link · Repo push 2026-12-21**

TypeScript declarations for the sentiment package.

- Score result types.
- Language registration signatures.
- Analysis options.

**Runtime**  TypeScript project using sentiment.
**Data flow**  Provides compile-time hints and checks for TypeScript callers.
**Evaluation**  Type declarations only. No inference or separate accuracy contribution.

[Repository 58d5b408d](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/58d5b408d6f2051a101719baf00c2c930ac8b09e/types/sentiment) · [index.d.ts](https://github.com/DefinitelyTyped/DefinitelyTyped/blob/58d5b408d6f2051a101719baf00c2c930ac8b09e/types/sentiment/index.d.ts) · [package.json](https://github.com/DefinitelyTyped/DefinitelyTyped/blob/58d5b408d6f2051a101719baf00c2c930ac8b09e/types/sentiment/package.json)

### [sentiment](https://www.npmjs.com/package/sentiment)

**Tested · Owner link · Repo push 2020-05-18**

Node.js sentiment analysis using AFINN wordlist and emoji ranking.

- AFINN-165 wordlist integration.
- Emoji sentiment ranking support.
- Custom language registration via registerLanguage.

**Runtime**  Node.js.
**Data flow**  Input text string, output sentiment score and comparative value.
**Evaluation**  5.0.2 was one of four local sentiment checks. Keep raw AFINN scores separate.

[Repository 2c1eb1dc3](https://github.com/thisandagain/sentiment/tree/2c1eb1dc371abf027e42d318b552da9111b48952) · [README.md](https://github.com/thisandagain/sentiment/blob/2c1eb1dc371abf027e42d318b552da9111b48952/README.md) · [package.json](https://github.com/thisandagain/sentiment/blob/2c1eb1dc371abf027e42d318b552da9111b48952/package.json) · [index.js](https://github.com/thisandagain/sentiment/blob/2c1eb1dc371abf027e42d318b552da9111b48952/lib/index.js)

### [vader-sentiment](https://www.npmjs.com/package/vader-sentiment)

**Tested · Owner link · Repo push 2018-04-17**

Analyzes sentiment polarity in English text using lexicon-based rules.

- Returns compound score -1 to 1.
- Provides pos neu neg ratios.
- Works in browser and Node.js.

**Runtime**  JavaScript runtime.
**Data flow**  Text string input returns object with compound pos neu neg scores.
**Evaluation**  1.1.3 supplied compound polarity. Preserve the original scale.

[Repository 7892c8a0a](https://github.com/vaderSentiment/vaderSentiment-js/tree/7892c8a0acc2c57c708f18aa8a679e647a77c20a) · [README.md](https://github.com/vaderSentiment/vaderSentiment-js/blob/7892c8a0acc2c57c708f18aa8a679e647a77c20a/README.md) · [package.json](https://github.com/vaderSentiment/vaderSentiment-js/blob/7892c8a0acc2c57c708f18aa8a679e647a77c20a/package.json) · [index.js](https://github.com/vaderSentiment/vaderSentiment-js/blob/7892c8a0acc2c57c708f18aa8a679e647a77c20a/src/index.js)

### [wink-sentiment](https://www.npmjs.com/package/wink-sentiment)

**Tested · Owner link · Repo push 2023-02-27**

Accurate sentiment scoring of phrases with hashtags emoticons and emojis.

- Intelligent negation handling.
- Automatic two-word phrase detection.
- Separate emoji emoticon hashtag scoring.

**Runtime**  Node.js and wink-tokenizer.
**Data flow**  Text input returns score normalizedScore and tokenizedPhrase array.
**Evaluation**  5.0.2 ran locally. Compare lexical cues separately from conduct or intent.

[Repository 3e0b0a6c1](https://github.com/winkjs/wink-sentiment/tree/3e0b0a6c1720fa46e18a781696d8c9b4a2263899) · [README.md](https://github.com/winkjs/wink-sentiment/blob/3e0b0a6c1720fa46e18a781696d8c9b4a2263899/README.md) · [package.json](https://github.com/winkjs/wink-sentiment/blob/3e0b0a6c1720fa46e18a781696d8c9b4a2263899/package.json)

## Web collection

### [Data Connectors](https://github.com/firecrawl/data-connectors)

**Reference · Archived · Owner link · Repo push 2024-05-26**

LLM-ready data connectors for diverse sources with unified output format.

- Easy integration via npm install.
- Unified LLM-specific output format.
- OAuth2.0 and Nango authorization support.

**Runtime**  Node.js with provider authentication.
**Data flow**  Provider-specific configuration yields Document objects with content and metadata.
**Evaluation**  Recheck each connector against current upstream APIs.

[Repository db990dba7](https://github.com/firecrawl/data-connectors/tree/db990dba7946a85f70c7b05fc799fccbb81c3284) · [README.md](https://github.com/firecrawl/data-connectors/blob/db990dba7946a85f70c7b05fc799fccbb81c3284/README.md) · [package.json](https://github.com/firecrawl/data-connectors/blob/db990dba7946a85f70c7b05fc799fccbb81c3284/package.json) · [index.ts](https://github.com/firecrawl/data-connectors/blob/db990dba7946a85f70c7b05fc799fccbb81c3284/src/index.ts)

### [Firecrawl CLI](https://github.com/firecrawl/cli)

**Later · Owner link · Repo push 2026-12-21**

Search, scrape, and interact with the web from terminal or coding agents.

- Search and scrape from a terminal.
- Map URLs and crawl websites.
- Run interactive browser tasks.

**Runtime**  Node.js CLI with configured credentials.
**Data flow**  URLs or search terms produce collected web content.
**Evaluation**  Compare a repeatable CLI capture with the existing connector on one public URL.

[Repository b48d9e732](https://github.com/firecrawl/cli/tree/b48d9e732b1aa091081e725ec23643c1ff92c84a) · [README.md](https://github.com/firecrawl/cli/blob/b48d9e732b1aa091081e725ec23643c1ff92c84a/README.md) · [package.json](https://github.com/firecrawl/cli/blob/b48d9e732b1aa091081e725ec23643c1ff92c84a/package.json) · [install.md](https://github.com/firecrawl/cli/blob/b48d9e732b1aa091081e725ec23643c1ff92c84a/skills/firecrawl/rules/install.md)

### [Firecrawl Local](https://github.com/firecrawl/firecrawl/tree/main/apps/local)

**Inspect · Owner link · Repo push 2026-12-21**

Scrape, crawl and map sites using one local binary.

- Convert web pages to Markdown.
- Set crawl limits.
- Map URLs or serve requests through a local API.

**Runtime**  Rust binary. Browser support for JavaScript pages.
**Data flow**  URL input produces page content, crawl results or a URL map.
**Evaluation**  Try a public HTML page and verify offline storage boundaries before using private inputs. Local processing can still fetch remote URLs.

[Repository 2d4c8144b](https://github.com/firecrawl/firecrawl/tree/2d4c8144b78d92ff6f83bb2a25f2563a20a7c7ab/apps/local) · [README.md](https://github.com/firecrawl/firecrawl/blob/2d4c8144b78d92ff6f83bb2a25f2563a20a7c7ab/apps/local/README.md) · [Cargo.toml](https://github.com/firecrawl/firecrawl/blob/2d4c8144b78d92ff6f83bb2a25f2563a20a7c7ab/apps/local/Cargo.toml) · [lib.rs](https://github.com/firecrawl/firecrawl/blob/2d4c8144b78d92ff6f83bb2a25f2563a20a7c7ab/apps/local/src/lib.rs)

### [Firecrawl MCP server](https://github.com/firecrawl/firecrawl-mcp-server)

**Later · Owner link · Repo push 2026-12-21**

MCP server providing Firecrawl web search, scrape, crawl, map, parse, interact, monitor and credit tools for AI agents.

- Web search with excerpts.
- Scrape URLs to markdown.
- Crawl site content with depth limits.
- Map site URLs without fetching.

**Runtime**  MCP client with a Firecrawl backend.
**Data flow**  Tools receive a URL, query or job request and return content or structured results.
**Evaluation**  Check which existing connector operations are enabled before adding another service.

[Repository f2027e469](https://github.com/firecrawl/firecrawl-mcp-server/tree/f2027e4690bc8cdf41a75dcc0600419ca95946fe) · [README.md](https://github.com/firecrawl/firecrawl-mcp-server/blob/f2027e4690bc8cdf41a75dcc0600419ca95946fe/README.md) · [package.json](https://github.com/firecrawl/firecrawl-mcp-server/blob/f2027e4690bc8cdf41a75dcc0600419ca95946fe/package.json) · [index.ts](https://github.com/firecrawl/firecrawl-mcp-server/blob/f2027e4690bc8cdf41a75dcc0600419ca95946fe/src/index.ts)

### [LangChain Firecrawl](https://github.com/firecrawl/langchain-firecrawl)

**Later · Owner link · Repo push 2026-11-29**

LangChain integration for Firecrawl web data platform.

- Load webpages as Documents via FirecrawlLoader.
- Scrape single pages with FirecrawlScrape tool.
- Search web with FirecrawlSearch tool.

**Runtime**  Python, LangChain and Firecrawl.
**Data flow**  URLs or queries. markdown text, structured data, or search results.
**Evaluation**  Use only where a LangChain ingestion process is already in use.

[Repository f57f64b82](https://github.com/firecrawl/langchain-firecrawl/tree/f57f64b827770a109d014bbaed677c3394e07269) · [README.md](https://github.com/firecrawl/langchain-firecrawl/blob/f57f64b827770a109d014bbaed677c3394e07269/README.md) · [pyproject.toml](https://github.com/firecrawl/langchain-firecrawl/blob/f57f64b827770a109d014bbaed677c3394e07269/pyproject.toml)

## Public research

### [Alexandria](https://alexandria.firecrawl.dev/)

**Later · Owner link · Documentation only**

Library of data providers for AI agents to query structured sources.

- Search tools by category like company filings court records flight status.
- Direct source queries return structured records with source links.
- One connection sign-in works across Firecrawl tools.

**Runtime**  Hosted library and supported source APIs.
**Data flow**  Source-specific queries return records with source references.
**Evaluation**  Check source coverage and per-provider access before using an external dataset.

### [Fire Enrich](https://github.com/firecrawl/fire-enrich)

**Later · Owner link · Repo push 2026-10-26**

Transforms email lists into enriched datasets with company profiles and funding data.

- Email to company profile conversion.
- Funding data extraction.
- Tech stack identification.

**Runtime**  Web application with Firecrawl and model credentials.
**Data flow**  Email list with column mappings. enriched rows with company fields and confidence scores.
**Evaluation**  Company enrichment contacts outside services. Keep case contacts out of enrichment.

[Repository 4ce8ba2fc](https://github.com/firecrawl/fire-enrich/tree/4ce8ba2fcf8a65578208e2caa729b47bca0ab5ac) · [README.md](https://github.com/firecrawl/fire-enrich/blob/4ce8ba2fcf8a65578208e2caa729b47bca0ab5ac/README.md) · [package.json](https://github.com/firecrawl/fire-enrich/blob/4ce8ba2fcf8a65578208e2caa729b47bca0ab5ac/package.json) · [index.ts](https://github.com/firecrawl/fire-enrich/blob/4ce8ba2fcf8a65578208e2caa729b47bca0ab5ac/lib/types/index.ts)

### [Firegeo](https://github.com/firecrawl/firegeo)

**Later · Owner link · Repo push 2025-07-21**

Firecrawl-powered SaaS starter with brand monitoring, auth, and billing.

- Firecrawl integration for web scraping.
- Better Auth for authentication.
- Autumn billing integration.
- PostgreSQL with Drizzle ORM.

**Runtime**  Next.js, PostgreSQL, Better Auth and billing components.
**Data flow**  Brand and prompt configuration produces visibility reports.
**Evaluation**  Brand visibility monitoring. This does not address device tracks.

[Repository 5bef51fe5](https://github.com/firecrawl/firegeo/tree/5bef51fe5ab3bed46a58b8825416f06e34309d7f) · [README.md](https://github.com/firecrawl/firegeo/blob/5bef51fe5ab3bed46a58b8825416f06e34309d7f/README.md) · [package.json](https://github.com/firecrawl/firegeo/blob/5bef51fe5ab3bed46a58b8825416f06e34309d7f/package.json) · [index.ts](https://github.com/firecrawl/firegeo/blob/5bef51fe5ab3bed46a58b8825416f06e34309d7f/lib/db/index.ts)

### [Fireplexity](https://github.com/firecrawl/fireplexity)

**Later · Owner link · Repo push 2025-08-22**

Open source AI search engine with real-time web search and citations.

- Real-time web search with citations.
- Streaming responses with live data.
- Image search integration.

**Runtime**  Next.js, Firecrawl and Groq.
**Data flow**  Natural language queries return structured search results with source citations.
**Evaluation**  Inspect citation presentation and trace every displayed reference to a source.

[Repository 7b7bb97c1](https://github.com/firecrawl/fireplexity/tree/7b7bb97c1f5ec79e39bacede9b3395402f4626b1) · [README.md](https://github.com/firecrawl/fireplexity/blob/7b7bb97c1f5ec79e39bacede9b3395402f4626b1/README.md) · [package.json](https://github.com/firecrawl/fireplexity/blob/7b7bb97c1f5ec79e39bacede9b3395402f4626b1/package.json)

### [Firesearch](https://github.com/firecrawl/firesearch)

**Reference · Archived · Owner link · Repo push 2025-06-02**

AI-powered deep research that breaks down complex queries, validates answers, and provides cited comprehensive results using Firecrawl and LangGraph.

- Breaks queries into sub-questions.
- Validates answers with confidence scores.
- Alternative strategy when answers fail.
- Generates follow-up questions and citations.

**Runtime**  Next.js with search and model provider credentials.
**Data flow**  Natural language query input. comprehensive cited response output with sources and follow-up suggestions.
**Evaluation**  Inspect the research flow as historical design material.

[Repository 8752f772c](https://github.com/firecrawl/firesearch/tree/8752f772c0c46b989a8cdc04808b5c0275822fca) · [README.md](https://github.com/firecrawl/firesearch/blob/8752f772c0c46b989a8cdc04808b5c0275822fca/README.md) · [package.json](https://github.com/firecrawl/firesearch/blob/8752f772c0c46b989a8cdc04808b5c0275822fca/package.json)

### [Open Researcher](https://github.com/firecrawl/open-researcher)

**Later · Owner link · Repo push 2025-07-02**

AI research assistant with real-time thinking and automatic citations using Claude and Firecrawl.

- AI-powered search and analysis.
- Real-time thinking display.
- Smart citations with source tracking.

**Runtime**  Web client, Firecrawl and Claude.
**Data flow**  Natural language queries produce analyzed web content with citations.
**Evaluation**  Inspect the source browsing and citation interface.

[Repository b57c0fcb9](https://github.com/firecrawl/open-researcher/tree/b57c0fcb9ab451d3fc5b73c0c450597213cb74c0) · [README.md](https://github.com/firecrawl/open-researcher/blob/b57c0fcb9ab451d3fc5b73c0c450597213cb74c0/README.md) · [package.json](https://github.com/firecrawl/open-researcher/blob/b57c0fcb9ab451d3fc5b73c0c450597213cb74c0/package.json)

### [Web Agent](https://github.com/firecrawl/web-agent)

**Later · Owner link · Repo push 2026-12-14**

Open-source web data agent optimized for structured web research.

- Deep agents plan-act loop.
- Firecrawl tools integration.
- Skills and subagent support.

**Runtime**  Agent runtime with Firecrawl access.
**Data flow**  Natural language research tasks produce structured JSON output.
**Evaluation**  Test source attribution and repeatability on an approved public research question.

[Repository cc73f9c83](https://github.com/firecrawl/web-agent/tree/cc73f9c834061917f3d8d320e1321a7e80d95883) · [README.md](https://github.com/firecrawl/web-agent/blob/cc73f9c834061917f3d8d320e1321a7e80d95883/README.md)

## Agent tooling

### [AI Research Skills](https://github.com/firecrawl/AI-research-SKILLs)

**Reference · Archived · Owner link · Repo push 2026-02-06**

Library of AI research engineering skills for coding agents.

- Research workflows.
- Framework-specific guidance.
- Examples for coding agents.

**Runtime**  Agent skill loader.
**Data flow**  Skill files supply reusable instructions and examples to a compatible agent.
**Evaluation**  Check the upstream project for newer material before adopting a skill.

[Repository 7cfa204ff](https://github.com/firecrawl/AI-research-SKILLs/tree/7cfa204ffb6db2ded22376eaf25f3072f3b02f96) · [README.md](https://github.com/firecrawl/AI-research-SKILLs/blob/7cfa204ffb6db2ded22376eaf25f3072f3b02f96/README.md) · [package.json](https://github.com/firecrawl/AI-research-SKILLs/blob/7cfa204ffb6db2ded22376eaf25f3072f3b02f96/package.json) · [SKILL.md](https://github.com/firecrawl/AI-research-SKILLs/blob/7cfa204ffb6db2ded22376eaf25f3072f3b02f96/01-model-architecture/rwkv/SKILL.md)

### [Firecrawl Skills](https://github.com/firecrawl/skills)

**Later · Owner link · Repo push 2026-12-18**

Firecrawl skills catalog for AI coding agents providing web search, scraping, crawling and browser interaction via CLI or SDKs.

- Web search integration.
- HTML scraping.
- Browser interaction.
- SDK support for JS/Python/Rust.

**Runtime**  Compatible agent host and Firecrawl tooling.
**Data flow**  Agent instructions invoke web tools for a URL or search request.
**Evaluation**  Review permissions and credential handling before installing any skill.

[Repository 5f4d7dfd4](https://github.com/firecrawl/skills/tree/5f4d7dfd4a0cfbaa96cfbf124183e31ffa5d8ef7) · [README.md](https://github.com/firecrawl/skills/blob/5f4d7dfd4a0cfbaa96cfbf124183e31ffa5d8ef7/README.md) · [install.md](https://github.com/firecrawl/skills/blob/5f4d7dfd4a0cfbaa96cfbf124183e31ffa5d8ef7/skills/core/firecrawl/rules/install.md) · [sdk-installation.md](https://github.com/firecrawl/skills/blob/5f4d7dfd4a0cfbaa96cfbf124183e31ffa5d8ef7/skills/build/firecrawl-build/references/sdk-installation.md)

### [Firecrawl Workflows](https://github.com/firecrawl/firecrawl-workflows)

**Later · Owner link · Repo push 2026-11-12**

Package reusable Firecrawl task instructions for coding agents.

- Research reports generation.
- SEO audits creation.
- QA reports production.
- Knowledge base building.

**Runtime**  Agent skill loader and required workflow connectors.
**Data flow**  A task brief drives a sequence of web queries and a report.
**Evaluation**  Check each workflow’s actual provider and external requests.

[Repository d2a986240](https://github.com/firecrawl/firecrawl-workflows/tree/d2a986240f9d786ae54fc33fcfd9ad37308e9cc3) · [README.md](https://github.com/firecrawl/firecrawl-workflows/blob/d2a986240f9d786ae54fc33fcfd9ad37308e9cc3/README.md)

### [Open Agent Builder](https://github.com/firecrawl/open-agent-builder)

**Later · Owner link · Repo push 2026-12-11**

Visual workflow builder for AI agent pipelines with drag-and-drop interface and real-time execution.

- Drag-and-drop node placement for workflow design.
- Real-time execution streaming with status updates.
- 8 core node types including Agent, If/Else, While Loop.
- MCP protocol support for extensible tool integration.

**Runtime**  Web application with Convex and Clerk.
**Data flow**  Workflow definitions produce execution results and progress updates.
**Evaluation**  Inspect workflow and approval controls before allowing external actions.

[Repository be856e57f](https://github.com/firecrawl/open-agent-builder/tree/be856e57f8126e90915c898f473dc94fbaefc945) · [README.md](https://github.com/firecrawl/open-agent-builder/blob/be856e57f8126e90915c898f473dc94fbaefc945/README.md) · [package.json](https://github.com/firecrawl/open-agent-builder/blob/be856e57f8126e90915c898f473dc94fbaefc945/package.json) · [index.ts](https://github.com/firecrawl/open-agent-builder/blob/be856e57f8126e90915c898f473dc94fbaefc945/lib/errors/index.ts)

## Workspaces

### [Firecrawl Obsidian](https://github.com/firecrawl/firecrawl-obsidian)

**Later · Owner link · Repo push 2026-11-29**

Scrape web pages and search results into Obsidian notes as markdown.

- Scrape URL to new note.
- Scrape URL at cursor and insert.
- Firecrawl search to note.

**Runtime**  Obsidian plugin with Firecrawl credentials.
**Data flow**  Web URL or search query → markdown note with frontmatter.
**Evaluation**  Check storage of credentials and page provenance before exporting to notes.

[Repository 4b12cbd89](https://github.com/firecrawl/firecrawl-obsidian/tree/4b12cbd89cc3850835e851931ed919fac1dd17b9) · [README.md](https://github.com/firecrawl/firecrawl-obsidian/blob/4b12cbd89cc3850835e851931ed919fac1dd17b9/README.md) · [package.json](https://github.com/firecrawl/firecrawl-obsidian/blob/4b12cbd89cc3850835e851931ed919fac1dd17b9/package.json) · [main.ts](https://github.com/firecrawl/firecrawl-obsidian/blob/4b12cbd89cc3850835e851931ed919fac1dd17b9/main.ts)

### [Firegraph](https://github.com/firecrawl/firegraph)

**Reference · Archived · Owner link · Repo push 2024-05-29**

Create interactive graphs from GitHub stars or CSV data.

- Plot GitHub repository star history.
- Import and visualize custom CSV files.
- Export graphs as shareable links.

**Runtime**  React and Next.js.
**Data flow**  GitHub repository URLs or CSV file uploads produce interactive graph outputs.
**Evaluation**  Chart rendering only. It does not store evidence relationships.

[Repository 975aff51c](https://github.com/firecrawl/firegraph/tree/975aff51c9e3aacf0ca610494a8d33a34503813b) · [README.md](https://github.com/firecrawl/firegraph/blob/975aff51c9e3aacf0ca610494a8d33a34503813b/README.md) · [package.json](https://github.com/firecrawl/firegraph/blob/975aff51c9e3aacf0ca610494a8d33a34503813b/package.json)

### [Yoji](https://github.com/firecrawl/yoji)

**Later · Owner link · Repo push 2026-12-21**

Organizes tasks, calendar, inbox and AI agents in one desktop workspace.

- Keyboard-driven task list.
- Calendar for work sessions.
- Menu bar item showing current and next items.
- Quick add from any app.

**Runtime**  Desktop client with Convex backend.
**Data flow**  Tasks, calendar items and messages appear in one workspace.
**Evaluation**  Review the task and inbox design only if workspace consolidation becomes relevant.

[Repository 4c6b683ce](https://github.com/firecrawl/yoji/tree/4c6b683cef40475ed08a276dc62364f31bb1c8c3) · [README.md](https://github.com/firecrawl/yoji/blob/4c6b683cef40475ed08a276dc62364f31bb1c8c3/README.md) · [package.json](https://github.com/firecrawl/yoji/blob/4c6b683cef40475ed08a276dc62364f31bb1c8c3/package.json) · [lib.ts](https://github.com/firecrawl/yoji/blob/4c6b683cef40475ed08a276dc62364f31bb1c8c3/convex/lib.ts)
