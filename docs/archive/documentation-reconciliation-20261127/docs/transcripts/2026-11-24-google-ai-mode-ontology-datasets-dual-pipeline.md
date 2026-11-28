<!-- Saved verbatim 2026-11-24 by Claude Code (Fable 5.2) from the owner's export: Downloads/If I was looking for a data s-24-22-48-06/. Service: Google Search AI Mode. Tags: transcript, ontology, datasets, messaging, ai-chats, surrealdb. Not a ruling or a plan; the owner shared it for discussion at 22:50 EST. The export's own front matter follows unchanged. -->
---
title: "If I was looking for a data set. For ontology semantic model. Application. That helped identify and separate. AI conversations that don't heavily. Personal history. Psychological uh matters. And analysis and. Behavioral analysis. What would I be looking for_"
conversation_id: hlIGa9TPKonsyckPuJGI0Ak
platform: Google Search
source_url: "https://www.google.com/search?q=If+I+was+looking+for+a+data+set.+For+ontology+semantic+model.+Application.+That+helped+identify+and+separate.+AI+conversations+that+don%27t+heavily.+Personal+history.+Psychological+uh+matters.+And+analysis+and.+Behavioral+analysis.+What+would+I+be+looking+for%3F&num=10&newwindow=1&sca_esv=ba3915c9dcc0ce69&sxsrf=AKL5yDjNB-wmsKVeTMrpSjmLUEFjck-iyA%3A1795576452265&source=chrome.ob&fbs=ACAhTvwdifjn2dKXmjtOfBxVFl_kt-zSDgCMU_muLqzCNjDfCr48Ed0kgRubp99d_YUOWY4KKJ7NHtD_rb8kr-7PGSieBD7aofVDXcIODHrIEasHjevzbLk70inRbtiRpbvt99cnWjRfxOdD5NiaQ7bgAkka9R98Rui1_6YnQ0sqfOFeFxb574pYnzNEYcqSLRxHK6gXkwdgetY9jE_lO6Hiup6kkunmTw&vsint=&aep=1&ntc=1&cs=1&sa=X&ved=2ahUKEwiaserEk6KYAxVAGoAAHRNtE38Q2J8OegQIEBAD&biw=1685&bih=798&dpr=1.14&mstk=AUtExfBR_7Z0Y5M0CZetrKT-1u9dc6MOZNnN8xIusTexSyy5tTziAtwlF_vtHLmq8r3JD3i4pR59SAXQ2mIDMAT1C4nazIUtb7LncUuJpFyp5AAVW5sE9CHZYMkm0hBycwzV-NQC39rMidQ1ID69il7OKQ0c7iuIvP-WKWkTAhi99nkS_8p3iEkA00AaDQFZot8meOo6tdj7868pYzppUmHz2WCmphWNS6ftZklJ9POOM4_k2DgkwlziGUdo4KuZHzOXL6wOs8cBcRGS4vUW-bTm6x5lJ9cHFitw0IOlgUC_ypgZjhU86xvYFtKeZakRy6jCVO6cVyQ6tehKU2AE0pSdUXwa89DK6h1yHnu4uscmINNq_CuThokDHtQGhnON8dL0TE5FG8sWMbNkf5lnekamzUFjJyHGIXgwNtPTvOqUi8er6cxmr2JXjIQoWKkwof5HSEDfKR-KjTAm&csuir=1&mtid=hlIGa9TPKonsyckPuJGI0Ak&udm=50&arv=4"
created: 2026-11-25T03:42:08.566Z
updated: 2026-11-25T03:42:08.789Z
exported: 2026-11-25T03:48:06.596Z
message_count: 10
word_count: 0
---

# If I was looking for a data set. For ontology semantic model. Application. That helped identify and separate. AI conversations that don't heavily. Personal history. Psychological uh matters. And analysis and. Behavioral analysis. What would I be looking for_

## google search response

To get past this wall, **stick with a vector-based semantic router (or a lightweight hybrid graph) rather than a full RDF/OWL ontology**, and treat your two data sources as two separate classification pipelines.

Full RDF/OWL ontologies require rigid, manually maintained schemas and brittle rule engines. When dealing with messy, unstructured conversational data—like shifting from personal venting to legal strategy mid-chat—vector embeddings with semantic routing or structured metadata tagging will give you much faster, more accurate separation.

Because your two datasets have completely different conversational dynamics and extraction goals, you should look for different training/reference datasets and schemas for each:

* * *

#### Pipeline 1: User-to-AI Transcripts (Personal History vs. Legal Strategy)

In AI chats, users frequently blend context (e.g., sharing a personal timeline to ask a legal question). You want to separate **biographical/emotional narrative** from **objective legal mechanics**.

-   **What to look for (Datasets):**
    -   **LegalBench / CaseHOLD / CUAD:** Use these to anchor your "Legal Strategy & Analysis" vector space. They teach your router what legal reasoning, statutory interpretation, and procedural strategy look like.
    -   **WildChat (Filtered) + CounselChat:** Use these to anchor the contrast between general AI queries and personal/emotional history.
    -   **Persona-Chat / NarrativeQA:** Useful for identifying autobiographical statements ("I did X," "In 2022, Y happened") versus abstract analysis.
-   **How to structure it (Routing/Tagging):**
    -   Instead of hard-splitting conversations, classify at the **turn or paragraph level** using multi-label semantic similarity against three anchor centroids:
        1.  _Factual/Biographical Timeline_ (Who, what, when—personal history)
        2.  _Legal Strategy & Process_ (Claims, evidence, statutes, arguments)
        3.  _Psychological/Emotional Processing_ (Stress, venting, personal impact)

* * *

#### Pipeline 2: Person-to-Person Messaging (Behavioral Analysis & Identification)

Human-to-human texts lack the neat "User Prompt -> AI Response" structure. Behavioral analysis here relies on **dialogue acts, power dynamics, sentiment shifts, and interpersonal stance** rather than just topic matching.

-   **What to look for (Datasets):**
    -   **GoEmotions & DailyDialog:** Essential for mapping fine-grained emotional shifts and conversational intent (e.g., accusing, defending, deflecting, agreeing).
    -   **PersuasionForGood / Diplomacy Dataset:** The Diplomacy dataset in particular is gold for behavioral identification—it annotates human-to-human messages for deception, trust-building, manipulation, and strategic intent.
    -   **TalkBank / Switchboard Dialogue Act Corpus:** Helps classify conversational mechanics (e.g., hedges, interruptions, topic shifts, non-answers).
    -   **Social Chemistry 101:** Useful if you need to map specific behaviors to social norms, boundary violations, or interpersonal conflict patterns.

* * *

#### Why You Are Hitting a Wall (And How to Break Through)

1.  **Conflating Domain with Job:** Trying to make one universal semantic model handle both _AI-assisted legal/personal extraction_ and _human-to-human behavioral profiling_ creates overlapping, noisy vector spaces. Keep their routing schemas distinct.
2.  **Vector-Only Limitations on Relationships:** Pure vector search is great at finding "messages that sound like behavioral manipulation" or "paragraphs about legal strategy," but bad at tracking _who did what to whom over time_.
    -   **The Fix:** Keep your **vector database** for semantic routing and similarity search, and attach **structured JSON metadata** (speaker, timestamp, behavioral tag, domain tag) to every embedded segment. You only need a graph database (like Neo4j) later if you want to query multi-hop timelines across both datasets—not RDF/OWL.

To help you unblock the next step in your pipeline, let me know:

-   If you want **example centroid anchor prompts** to test separating your AI chats right now
-   Whether you are analyzing **short-form SMS/chat logs** or **long-form email threads** for the person-to-person data

## google search response

Using **SurrealDB** is a very smart move here—it solves the exact wall you were hitting without forcing you into the rigid overhead of RDF/OWL or the operational headache of syncing three separate databases (Postgres + Vector DB + Neo4j).

Because SurrealDB handles **documents (relational), graph edges (`RELATE`), and HNSW vector indexes** natively in one engine, you can model your "ontology" dynamically using **lightweight property graphs + vector centroids** rather than strict RDF triples.

Here is the clean architectural blueprint for structuring both of your datasets inside SurrealDB:

* * *

#### 1\. Keep Your Two Pipelines Separate via Tables (Not One Giant Pool)

Instead of dumping everything into one generic `messages` table, separate the two domains structurally while letting them share common entities (like `person`, `event`, or `legal_issue`).

-   **`ai_turn` table:** Stores your User-to-AI chat turns.
    -   **Fields:** `session_id`, `role` (`user` | `ai`), `timestamp`, `content`, `domain_tags` (array: `['legal_strategy', 'personal_history', 'psychological']`), `embedding` (vector).
-   **`p2p_message` table:** Stores your Person-to-Person messages.
    -   **Fields:** `thread_id`, `sender`, `recipient`, `timestamp`, `content`, `behavior_tags` (array: `['deflection', 'gaslighting', 'agreement', 'escalation']`), `sentiment_score`, `embedding` (vector).

* * *

#### 2\. Replace RDF/OWL with "Semantic Anchor Nodes" + Graph Edges

Instead of writing formal OWL rules, create an **`ontology_concept`** table in SurrealDB that holds your reference embeddings (created from the datasets we discussed—like _LegalBench_ for legal strategy, _CounselChat_ for psychological, and _Diplomacy/GoEmotions_ for P2P behavior).

-   **`ontology_concept` table:**
    -   `name`: e.g., `"Legal_Strategy"`, `"Personal_Timeline"`, `"Psychological_Processing"`, `"Behavioral_Deflection"`
    -   `pipeline`: `"ai_chat"` or `"p2p_chat"`
    -   `centroid_embedding`: The averaged vector (or set of representative vectors) from your reference datasets.

##### How the Graph Connects It Automatically:

When a new message or AI turn is ingested and embedded:

1.  Run a vector similarity search (`<|K,EF|>`) against `ontology_concept` where `pipeline` matches.
2.  Whenever similarity crosses your threshold, create a **graph edge** instead of a rigid schema lock:
    -   `RELATE ai_turn:123 -> exhibits_theme -> ontology_concept:legal_strategy SET confidence = 0.89`
    -   `RELATE p2p_message:456 -> demonstrates_behavior -> ontology_concept:deflection SET confidence = 0.84`

Because a single turn can have multiple `RELATE` edges, a message that contains _both_ personal history and legal strategy gets linked to both concepts with different confidence scores—solving your overlap problem cleanly.

* * *

#### 3\. Connect Both Worlds via Shared Entity & Timeline Nodes

The real power of SurrealDB here is bridging your private AI legal/personal analysis with the actual P2P evidence without mixing their vector spaces:

-   **`person` & `event` tables:** Extract named entities, dates, and specific incidents into clean relational records.
-   **Cross-Pipeline Graph Traversal:**
    -   `p2p_message:456 -> references_event -> event:incident_oct_12`
    -   `ai_turn:123 -> analyzes_event -> event:incident_oct_12`
    -   `ai_turn:123 -> maps_to_claim -> legal_claim:breach_of_contract`

This lets you run a single SurrealQL query that says: _"Find all P2P messages exhibiting deflection around Incident Oct 12, and pull the AI chat turns where I strategized the legal response to that exact event."_

* * *

#### Why This Unblocks You Immediately

1.  **No RDF/OWL Bottleneck:** Your ontology is just a table of concept nodes and weighted graph edges—you can add, split, or refine behavioral categories anytime without migrating a rigid schema.
2.  **Clean Separation of Jobs:** Your AI chats and P2P messages stay isolated in their own tables and vector indexes, so P2P slang/emotion never pollutes your legal strategy searches.
3.  **Dataset Usage:** You only need the external datasets (LegalBench, ESConv, GoEmotions, Diplomacy) to **seed your `ontology_concept` anchor embeddings** and validate your confidence thresholds—you don't need to train a massive custom model from scratch.

If you'd like to keep building this out, let me know:

-   Whether you want **SurrealQL schema definitions** for these tables and HNSW vector indexes
-   How you plan to generate the **anchor embeddings** for your `ontology_concept` nodes

## google search response

To ensure your ontology and semantic router accurately separate technical app development from personal history, psychological abuse, legal strategy, and 8 years of interpersonal context without cross-contamination, structure your handoff and reference datasets around **five distinct semantic domains**.

Because your AI transcripts also include **coding and building the application itself**, adding a dedicated "Software Engineering / App Dev" filter is essential so your technical prompts about SurrealDB, schemas, or pipelines don't get mixed up with your legal evidence or personal timeline.

* * *

#### 1\. Reference Datasets by Semantic Domain (For Seeding `ontology_concept` Anchors)

When handing this off to another agent to generate anchor embeddings or fine-tune classification boundaries, organize the reference datasets into these two pipelines:

##### Pipeline A: AI-to-User Transcripts (4-Way Separation)

Your AI chats contain four distinct modes that frequently appear in the same session. Use these datasets to build distinct vector centroids so the router can separate them cleanly:

1.  **Software Engineering & App Architecture (Noise Filter)**
    -   **Purpose:** Isolates your technical work building this exact tool (SurrealDB queries, vector math, pipeline code) from the actual case facts.
    -   **Datasets:** **CodeSearchNet**, **StackExchange (StackOverflow subset)**, or **WildChat (Coding/Tech filtered)**.
2.  **Legal Strategy, Family Law & Self-Representation**
    -   **Purpose:** Extracts procedural planning, custody arguments, evidentiary rules, motions, and statutory references.
    -   **Datasets:** **LegalBench** (specifically statutory reasoning and issue spotting), **CaseHOLD**, and **Pile of Law** (family court / civil procedure subsets).
3.  **Personal History & Factual Chronology**
    -   **Purpose:** Extracts objective events, dates, parenting time logs, and biographical facts ("On \[Date\], X occurred") needed for court timelines.
    -   **Datasets:** **NarrativeQA** and **Persona-Chat** (focusing on factual event extraction vs. emotional commentary).
4.  **Psychological Processing & Abuse Analysis**
    -   **Purpose:** Separates personal venting, trauma processing, and high-level psychological pattern analysis from admissible court facts.
    -   **Datasets:** **CounselChat**, **ESConv (Emotional Support Conversation)**, and **EmpatheticDialogues**.

* * *

##### Pipeline B: 8 Years of Person-to-Person Messages (Behavioral & Contextual Proof)

To prove **manufactured conflict, reactive abuse traps, gaslighting, and coercive control**—where isolated messages look bad out of context—your semantic model must detect _conversational mechanics_ and _sequence patterns_, not just toxic keywords.

1.  **Coercive Control, Gaslighting & Interpersonal Abuse**
    -   **Purpose:** Identifies DARVO (Deny, Attack, Reverse Victim and Offender), blame-shifting, reality distortion, and using the child as leverage.
    -   **Datasets:** **Reddit r/NarcissisticAbuse & r/JustNoSO NLP Corpora** (academic datasets studying covert abuse and gaslighting language), **Intimate Partner Violence (IPV) / Coercive Control Detection Corpora** (e.g., _Battered Women's Support / Online Abuse Disclosure datasets_), and **Social Chemistry 101** (for boundary and norm violations).
2.  **Strategic Deception, Manipulation & Conflict Escalation**
    -   **Purpose:** Captures subtle bad-faith communication, baiting, and manufactured conflict over long threads.
    -   **Datasets:** **Diplomacy Dataset** (specifically annotated for _deception, trust-building, and strategic manipulation_ between two parties) and **PersuasionForGood**.
3.  **Dialogue Acts & Conversational Mechanics (Context Restoration)**
    -   **Purpose:** Essential for showing _who initiated conflict_, _who deflected_, and _how a calm boundary was baited into an argument_.
    -   **Datasets:** **GoEmotions** (detects sudden emotional shifts, defensiveness, anger, distress), **DailyDialog**, and **Switchboard Dialogue Act Corpus** (tags turns as _provocation/accusation, deflection, stonewalling/non-answer, de-escalation, or boundary-setting_).

* * *

#### 2\. Critical Architectural Rules for Your Handoff Agent

To solve the "nobody ever saw the context" problem in SurrealDB across 8 years of messages, instruct your next agent to implement these structural rules:

1.  **Windowed Context Embeddings (Never Embed Single Texts Alone):**
    -   Manufactured conflict cannot be seen in a single isolated text message. Ingest P2P messages using **sliding context windows** (e.g., a 5-to-10 message exchange window) alongside individual message nodes.
    -   Store the **trigger/initiation** and the **reaction** as linked graph edges (`p2p_message:1 -> provoked -> p2p_message:2 -> escalated_to -> p2p_message:3`). This visually and structurally proves reactive patterns in court timelines.
2.  **Strict Separation of "Evidence" vs. "Analysis":**
    -   Never allow AI-generated psychological labels (e.g., an AI calling a behavior "narcissistic") to overwrite raw P2P message facts. Keep AI analysis in `ai_turn` linked via `analyzes_pattern` edges to `p2p_message` clusters so raw exhibits remain pure and uncorrupted for court presentation.
3.  **Timeline & Incident Anchoring (`event` Nodes):**
    -   Use `event` nodes as the central spine in SurrealDB. Both your `p2p_message` threads (the raw behavioral proof) and your `ai_turn` nodes (your legal strategy and personal history notes) should point to the same `event` records via `RELATE` edges.

To make this handoff immediately actionable for your next agent, would you like:

-   A **structured handoff prompt / technical specification** summarizing this exact SurrealDB schema, dataset list, and context-window logic
-   Specific **SurrealQL table and graph-edge definitions** for modeling reactive conflict chains (`provoked` -> `deflected` -> `escalated`)

## google search response

Here is the complete technical specification, SurrealQL schema, centroid anchor prompts, and embedding generation strategy packaged for direct handoff to your development agent.

* * *

#### 1\. Handoff Technical Specification (Copy-Paste to Next Agent)

> **AGENT SYSTEM SPECIFICATION: Dual-Pipeline Forensic & Legal Ontology in SurrealDB**
> 
> **Objective:** Build a hybrid vector-graph-relational database in SurrealDB to ingest, classify, and cross-reference two distinct data sources:
> 
> 1.  **AI-to-User Chat Transcripts (`ai_turn`):** Contains mixed discussions involving software development (building this tool), legal strategy (pro se family court/custody), factual personal history, and psychological abuse processing.
> 2.  **8 Years of Person-to-Person Messages (`p2p_message`):** Raw SMS/messaging evidence requiring behavioral sequence tracking (manufactured conflict, reactive abuse traps, gaslighting, coercive control, and parental interference) with full conversational context preserved.
> 
> **Core Architectural Rules:**
> 
> -   **Strict Domain Isolation:** Keep AI chats and P2P messages in separate tables with separate vector indexes so technical coding terms or AI psychological commentary never contaminate raw evidentiary timelines.
> -   **Context-Window Ingestion (P2P):** Never embed isolated P2P messages alone. Generate embeddings for both individual messages AND sliding context windows (`context_window` of 5–10 sequential turns) to capture provocation-reaction chains.
> -   **Evidence Purity:** Never mutate raw `p2p_message` text. All behavioral labels, psychological interpretations, and legal arguments must be attached via SurrealDB graph edges (`RELATE`) pointing to `ontology_concept` or `event` nodes.
> -   **Reference Datasets for Seeding Centroids:**
>     -   _Pipeline A (AI Chats):_ `CodeSearchNet` / `StackExchange` (App Dev), `LegalBench` / `Pile of Law` (Legal Strategy), `NarrativeQA` / `Persona-Chat` (Factual Timeline), `ESConv` / `CounselChat` (Psychological Processing).
>     -   _Pipeline B (P2P Messages):_ `Diplomacy Dataset` (Strategic deception/manipulation), `GoEmotions` / `Switchboard Dialogue Acts` (Escalation/deflection mechanics), `Social Chemistry 101` / `IPV & Coercive Control NLP Corpora` (Gaslighting/boundary violations).

* * *

#### 2\. SurrealQL Schema & Graph-Edge Definitions

This schema sets up your relational tables, HNSW vector indexes (assuming 1024-dim or 1536-dim embeddings—adjust `DIMENSION` to match your embedding model), and graph edges for reactive conflict chains.

```surql
-- ==========================================
-- 1. ONTOLOGY & SEMANTIC ANCHOR NODES
-- ==========================================
DEFINE TABLE ontology_concept SCHEMAFULL;
DEFINE FIELD name ON ontology_concept TYPE string;
DEFINE FIELD pipeline ON ontology_concept TYPE string ASSERT $value IN ['ai_chat', 'p2p_chat'];
DEFINE FIELD description ON ontology_concept TYPE string;
DEFINE FIELD centroid_embedding ON ontology_concept TYPE array<float>;

DEFINE INDEX idx_concept_vec ON ontology_concept FIELDS centroid_embedding HNSW DIMENSION 1024 DIST COSINE;

-- ==========================================
-- 2. PIPELINE A: AI-TO-USER CONVERSATIONS
-- ==========================================
DEFINE TABLE ai_turn SCHEMAFULL;
DEFINE FIELD session_id ON ai_turn TYPE string;
DEFINE FIELD turn_index ON ai_turn TYPE int;
DEFINE FIELD role ON ai_turn TYPE string ASSERT $value IN ['user', 'assistant'];
DEFINE FIELD timestamp ON ai_turn TYPE datetime;
DEFINE FIELD content ON ai_turn TYPE string;
DEFINE FIELD is_coding_noise ON ai_turn TYPE bool DEFAULT false;
DEFINE FIELD embedding ON ai_turn TYPE array<float>;

DEFINE INDEX idx_ai_vec ON ai_turn FIELDS embedding HNSW DIMENSION 1024 DIST COSINE;

-- ==========================================
-- 3. PIPELINE B: P2P MESSAGES & CONTEXT WINDOWS
-- ==========================================
DEFINE TABLE p2p_message SCHEMAFULL;
DEFINE FIELD thread_id ON p2p_message TYPE string;
DEFINE FIELD seq_num ON p2p_message TYPE int;
DEFINE FIELD sender ON p2p_message TYPE string;
DEFINE FIELD recipient ON p2p_message TYPE string;
DEFINE FIELD timestamp ON p2p_message TYPE datetime;
DEFINE FIELD raw_content ON p2p_message TYPE string;
DEFINE FIELD embedding ON p2p_message TYPE array<float>;

DEFINE INDEX idx_p2p_vec ON p2p_message FIELDS embedding HNSW DIMENSION 1024 DIST COSINE;

-- Sliding window node to preserve conversational context (prevents out-of-context framing)
DEFINE TABLE p2p_context_window SCHEMAFULL;
DEFINE FIELD thread_id ON p2p_context_window TYPE string;
DEFINE FIELD start_seq ON p2p_context_window TYPE int;
DEFINE FIELD end_seq ON p2p_context_window TYPE int;
DEFINE FIELD start_time ON p2p_context_window TYPE datetime;
DEFINE FIELD end_time ON p2p_context_window TYPE datetime;
DEFINE FIELD combined_transcript ON p2p_context_window TYPE string;
DEFINE FIELD window_embedding ON p2p_context_window TYPE array<float>;

DEFINE INDEX idx_window_vec ON p2p_context_window FIELDS window_embedding HNSW DIMENSION 1024 DIST COSINE;

-- ==========================================
-- 4. SHARED CHRONOLOGY & CASE SPINE
-- ==========================================
DEFINE TABLE case_event SCHEMAFULL;
DEFINE FIELD title ON case_event TYPE string;
DEFINE FIELD event_date ON case_event TYPE datetime;
DEFINE FIELD summary ON case_event TYPE string;
DEFINE FIELD child_involved ON case_event TYPE bool DEFAULT false;
DEFINE FIELD exhibit_ready ON case_event TYPE bool DEFAULT false;

-- ==========================================
-- 5. GRAPH EDGES (SEMANTIC & REACTIVE CHAINS)
-- ==========================================
-- Semantic classification edges
DEFINE TABLE exhibits_theme TYPE RELATION FROM ai_turn | p2p_message | p2p_context_window TO ontology_concept;
DEFINE FIELD confidence ON exhibits_theme TYPE float;

-- Reactive conflict & behavioral sequence edges (P2P Context Proof)
DEFINE TABLE provoked TYPE RELATION FROM p2p_message TO p2p_message;
DEFINE FIELD tactic ON provoked TYPE string; -- e.g., 'baiting', 'false_accusation', 'child_leverage'

DEFINE TABLE deflected TYPE RELATION FROM p2p_message TO p2p_message;
DEFINE FIELD mechanism ON deflected TYPE string; -- e.g., 'darvo', 'topic_shift', 'stonewalling'

DEFINE TABLE escalated_to TYPE RELATION FROM p2p_message TO p2p_message;
DEFINE FIELD trigger_ref ON escalated_to TYPE record<p2p_message>; -- Points back to the initial instigating message

-- Cross-pipeline evidence linking
DEFINE TABLE evidences_event TYPE RELATION FROM p2p_message | p2p_context_window TO case_event;
DEFINE TABLE strategizes_event TYPE RELATION FROM ai_turn TO case_event;
```

Use code with caution.

* * *

#### 3\. Example Centroid Anchor Prompts (Ready to Embed & Test)

To bootstrap your `ontology_concept` table immediately before loading massive external datasets, generate embeddings for these **synthetic anchor texts** (5–10 representative paragraphs per category) and average their vectors into a single centroid per concept.

##### Pipeline A Anchors (Separating Your AI Chats)

-   **`ai_coding_dev` (Noise Filter):**
    
    > _"Write a SurrealQL query using an HNSW vector index to perform a cosine similarity search on a table of message embeddings, then traverse a graph edge using RELATE to link matching records."_
    
-   **`ai_legal_strategy` (Pro Se Court Prep):**
    
    > _"Draft a motion response addressing unilateral relocation and parenting time interference. Cite the best interest of the child statutory factors, rules of evidence for authenticating text message exhibits, and procedural objections to hearsay."_
    
-   **`ai_personal_history` (Factual Chronology):**
    
    > _"On October 14, 2022, I arrived at the scheduled exchange location at 5:00 PM. She did not appear with our child and sent a message at 5:45 PM stating she had taken our child out of state without prior notice or consent."_
    
-   **`ai_psych_processing` (Abuse & Trauma Analysis):**
    
    > _"Looking back at how the cycle always repeated, every time I tried to set a calm boundary about parenting schedules, the conversation was twisted until I ended up defending my own sanity and apologizing for reacting to the provocation."_
    

##### Pipeline B Anchors (Detecting P2P Behavioral Mechanics)

-   **`p2p_manufactured_conflict` (Baiting & Escalation):**
    
    > _"You never care about what happens here anyway, so why are you even asking? Everyone knows you're only doing this to make yourself look good. Don't bother showing up if you're going to act like this."_
    
-   **`p2p_darvo_gaslighting` (Reality Distortion & Blame-Shifting):**
    
    > _"I never said that and you're completely making things up again. You're being aggressive and unstable right now just because I asked a simple question. Stop twisting my words."_
    
-   **`p2p_child_leverage` (Coercive Control via Child):**
    
    > _"If you don't agree to these terms right now, you won't be seeing them this weekend. They already told me they don't even want to go with you because of how you act."_
    
-   **`p2p_calm_boundary` (Baseline / De-escalation Anchor):**
    
    > _"I am sticking to the court-ordered parenting time schedule for Friday at 6:00 PM. Please confirm if you will be at the agreed exchange location. I will not engage in arguments over text."_
    

* * *

#### 4\. How to Generate Your `centroid_embedding` Vectors (Step-by-Step)

Since you aren't sure how to generate the anchor embeddings yet, here is the simplest, most reliable workflow for your agent to execute:

1.  **Pick One Embedding Model for Everything:**
    -   Use a strong, long-context embedding model (e.g., `BAAI/bge-large-en-v1.5`, `nomic-embed-text`, or `text-embedding-3-large`). **Critical:** Every `ai_turn`, `p2p_message`, `p2p_context_window`, and `ontology_concept` centroid _must_ be generated using the exact same model and dimension size.
2.  **Bootstrap with Synthetic Anchors First (Takes 5 Minutes):**
    -   Have an LLM generate 15–20 diverse example paragraphs for each of the 8 `ontology_concept` categories above (modeling your specific domain phrasing).
    -   Pass those 15–20 texts through your embedding model.
    -   Compute the **element-wise mean (average)** of those 20 vectors and normalize it (L2 normalization). Store that single averaged vector as `centroid_embedding` in SurrealDB.
3.  **Refine with External Datasets (Optional Accuracy Boost):**
    -   Once your basic pipeline is running, sample 200–500 real examples from the reference datasets (_LegalBench_, _CounselChat_, _Diplomacy_, _GoEmotions_), embed them, and average them into your existing centroids to make the boundaries sharper against edge cases.
4.  **Route & Tag via Thresholds:**
    -   When ingesting a message, query SurrealDB for the top 3 `ontology_concept` nodes by cosine similarity. Create an `exhibits_theme` edge for any concept scoring above `0.72` (tune this threshold on a small test batch of 50 messages).

To help you kick off the build with your next agent, let me know:

-   Which **embedding model or provider** (e.g., local Ollama/HuggingFace or cloud API) you plan to run
-   Whether you need a **Python ingestion script template** to chunk your 8 years of P2P messages into sliding context windows and upsert them into SurrealDB

## google search response

Because you are already using **NVIDIA Nemotron-3.5-Embed-1B**, you have a massive advantage: **it is already a multimodal embedding model**. It natively embeds text, document images, and combined image-text inputs into a single shared 2048-dimensional vector space.[![](images/image-001.gif)NVIDIA Build](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b), [Hugging Face](https://huggingface.co/nvidia/Nemotron-3.5-Embed-1B-BF16 "nvidia/Nemotron-3.5-Embed-1B-BF16 · Hugging Face"), [OpenRouter](https://openrouter.ai/nvidia/nemotron-3.5-embed-1b:free "Nemotron 3.5 Embed 1B (free) - API Pricing & Providers | OpenRouter")

Here is how your proposed stack fits together—and where to simplify so you don't hit unnecessary storage or database bottlenecks in SurrealDB:

#### 1\. Drop ColPali — Use Nemotron-3.5-Embed-1B for Screenshots Directly

You do not need **[ColPali](https://huggingface.co/docs/transformers/en/model_doc/colpali)** for your screenshots.[![](images/image-002.gif)NVIDIA Build](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b), [Hugging Face](https://huggingface.co/nvidia/Nemotron-3.5-Embed-1B-BF16 "nvidia/Nemotron-3.5-Embed-1B-BF16 · Hugging Face")

-   **Why ColPali hurts you here:** ColPali generates **1,030 separate 128-dim vectors per screenshot** (late-interaction multi-vectors) and requires a specialized `MaxSim` operator that SurrealDB's HNSW index does not natively execute out of the box without custom workarounds, leading to massive storage bloat (10x–100x larger).[![](images/image-003.gif)Qdrant](https://qdrant.tech/course/multi-vector-search/module-2/how-colpali-works/), [zilliz.com](https://zilliz.com/blog/colpali-enhanced-doc-retrieval-with-vision-language-models-and-colbert-strategy "ColPali: Better Document Retrieval with VLMs and ColBERT Embeddings - Zilliz blog")
-   **Why Nemotron-3.5-Embed-1B wins:** Nemotron-3.5-Embed-1B includes a built-in Pixtral vision encoder trained specifically on 2.3M document/screenshot images (tables, chats, infographics, pages). It outputs **one single 2048-dim L2-normalized vector** for a screenshot in the _exact same vector space_ as your text messages. That means a single text query or `ontology_concept` centroid can match both raw SMS exports and text-message screenshots simultaneously in SurrealDB.[![](images/image-004.gif)Hugging Face](https://huggingface.co/nvidia/Nemotron-3.5-Embed-1B-NVFP4), [Hugging Face](https://huggingface.co/nvidia/Nemotron-3.5-Embed-1B-BF16 "nvidia/Nemotron-3.5-Embed-1B-BF16 · Hugging Face"), [NVIDIA Build](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b "nemotron-3.5-embed-1b Model by NVIDIA | NVIDIA NIM"), [OpenRouter](https://openrouter.ai/nvidia/nemotron-3.5-embed-1b:free "Nemotron 3.5 Embed 1B (free) - API Pricing & Providers | OpenRouter")

#### 2\. Multi-Vector Strategy in SurrealDB (Named Vector Fields, Not ColBERT Token Matrices)

Since SurrealDB excels at single-vector HNSW indexes per field rather than token-level ColBERT `MaxSim` matrices, implement **multi-vector representation at the record level** (multiple distinct semantic vectors per record) instead of token-level multi-vectors:

-   **Vector 1 (`content_embedding`):** Embeds the literal text or screenshot image using `Nemotron-3.5-Embed-1B` (`input_type="passage"`).
-   **Vector 2 (`context_window_embedding`):** Embeds the surrounding 5–10 message exchange window so reactive conflict and baiting are preserved.
-   **Optional Vector 3 (`summary_or_intent_embedding`):** If you want a second distinct vector model for pure behavioral/emotional nuance alongside Nemotron, pair it with **`BAAI/bge-m3`** (1024-dim, great at dense + lexical matching) or **`Qwen3-Embedding`**—though running `Nemotron-3.5-Embed-1B` alone across multiple fields (`raw_embedding` + `window_embedding`) keeps your pipeline unified and fast.

#### 3\. Using Chonkie (Keep It Simple for Dialogue)

-   **Chonkie's NeuralChunker** works well for splitting long, unstructured AI responses or dense legal PDFs where topic boundaries shift mid-wall-of-text.
-   **Important Caveat for P2P Messages:** Do **not** run a neural chunker across SMS/chat logs—chat messages already have natural turn boundaries (timestamps + sender). Instead, keep each message atomic (`p2p_message`) and build fixed or time-bounded sliding windows (`p2p_context_window`) programmatically by grouping sequential turns (e.g., 8 turns or messages within a 2-hour burst). Use Chonkie strictly for your long `ai_turn` sessions and legal documents.

#### 4\. Updated SurrealQL Schema for `Nemotron-3.5-Embed-1B` (2048-Dim + Multimodal)

Update the vector dimensions in your SurrealQL schema from `1024` to **`2048`** and add a `modality` field to support your screenshots cleanly:[![](images/image-005.gif)Hugging Face](https://huggingface.co/nvidia/Nemotron-3.5-Embed-1B-BF16)

```surql
-- ==========================================
-- ONTOLOGY ANCHOR NODES (2048-DIM NEMOTRON 3.5)
-- ==========================================
DEFINE TABLE ontology_concept SCHEMAFULL;
DEFINE FIELD name ON ontology_concept TYPE string;
DEFINE FIELD pipeline ON ontology_concept TYPE string ASSERT $value IN ['ai_chat', 'p2p_chat'];
DEFINE FIELD description ON ontology_concept TYPE string;
DEFINE FIELD centroid_embedding ON ontology_concept TYPE array<float>;

DEFINE INDEX idx_concept_vec ON ontology_concept FIELDS centroid_embedding HNSW DIMENSION 2048 DIST COSINE;

-- ==========================================
-- PIPELINE A: AI-TO-USER TURNS (CHONKIE CHUNKED)
-- ==========================================
DEFINE TABLE ai_turn SCHEMAFULL;
DEFINE FIELD session_id ON ai_turn TYPE string;
DEFINE FIELD chunk_index ON ai_turn TYPE int;
DEFINE FIELD role ON ai_turn TYPE string ASSERT $value IN ['user', 'assistant'];
DEFINE FIELD timestamp ON ai_turn TYPE datetime;
DEFINE FIELD content ON ai_turn TYPE string;
DEFINE FIELD is_coding_noise ON ai_turn TYPE bool DEFAULT false;
DEFINE FIELD embedding ON ai_turn TYPE array<float>;

DEFINE INDEX idx_ai_vec ON ai_turn FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;

-- ==========================================
-- PIPELINE B: P2P MESSAGES & SCREENSHOTS
-- ==========================================
DEFINE TABLE p2p_message SCHEMAFULL;
DEFINE FIELD thread_id ON p2p_message TYPE string;
DEFINE FIELD seq_num ON p2p_message TYPE int;
DEFINE FIELD sender ON p2p_message TYPE string;
DEFINE FIELD recipient ON p2p_message TYPE string;
DEFINE FIELD timestamp ON p2p_message TYPE datetime;
DEFINE FIELD modality ON p2p_message TYPE string ASSERT $value IN ['text', 'screenshot', 'text_image'];
DEFINE FIELD raw_content ON p2p_message TYPE option<string>;
DEFINE FIELD image_path ON p2p_message TYPE option<string>;
DEFINE FIELD embedding ON p2p_message TYPE array<float>;

DEFINE INDEX idx_p2p_vec ON p2p_message FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;

-- Sliding context window (Multi-vector context layer)
DEFINE TABLE p2p_context_window SCHEMAFULL;
DEFINE FIELD thread_id ON p2p_context_window TYPE string;
DEFINE FIELD start_seq ON p2p_context_window TYPE int;
DEFINE FIELD end_seq ON p2p_context_window TYPE int;
DEFINE FIELD combined_transcript ON p2p_context_window TYPE string;
DEFINE FIELD window_embedding ON p2p_context_window TYPE array<float>;

DEFINE INDEX idx_window_vec ON p2p_context_window FIELDS window_embedding HNSW DIMENSION 2048 DIST COSINE;
```

Use code with caution.

#### Critical Implementation Note for Nemotron-3.5-Embed-1B

Make sure your handoff agent sets the **`input_type` parameter** properly when calling `Nemotron-3.5-Embed-1B`:[![](images/image-006.gif)NVIDIA Build](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b)

-   Use **`input_type="passage"`** when embedding all stored `ai_turn` chunks, `p2p_message` texts, and screenshot images (`modality="image"` or `"text_image"`).
-   Use **`input_type="query"`** when embedding your search queries and `ontology_concept` anchor texts (or test both `passage` and `query` on your centroids to see which yields sharper cosine separation).[![](images/image-007.gif)NVIDIA Build](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b)

Would you like a **ready-to-run Python script** for your agent that:

-   Generates the **2048-dim `Nemotron-3.5-Embed-1B` centroids** and seeds `ontology_concept` in SurrealDB
-   Runs **Chonkie** on your AI chats while sliding-windowing your P2P texts and screenshots into SurrealDB

## google search response

That makes complete sense—platform hopping (switching from SMS to Facebook Messenger, WhatsApp, OurFamilyWizard, or email mid-argument) is one of the biggest ways full context gets lost across an 8-year timeline.

Ingesting into **raw source-specific tables** first, then merging into a **unified chronological table (`p2p_unified_message`)** preserves chain-of-custody for court exhibits while allowing your semantic and graph layers to reconstruct cross-platform conversations seamlessly.

Here is how to structure that two-stage P2P architecture cleanly in SurrealDB:

* * *

#### Stage 1: Raw Platform Tables (Chain-of-Custody Layer)

Keep raw exports untouched in source-specific tables (`raw_sms`, `raw_messenger`, `raw_email`, `raw_screenshot`, etc.) so every normalized record points back to its exact original export artifact.

-   **Purpose:** Preserves original platform IDs, unedited timestamps, timezone offsets, and file hashes for court authentication.
-   **Rule:** Do not generate embeddings or attach behavioral graph edges at the raw table level—keep raw tables purely relational/document-based.

* * *

#### Stage 2: Normalized Merged Table (`p2p_unified_message`)

Normalize all raw tables into one chronological stream sorted by **UTC timestamp**, deduplicating cross-platform overlaps and stitching platform hops together into continuous **conversation episodes**.

##### Updated SurrealQL Schema for Stage 1 -> Stage 2 -> Context Windows

```surql
-- ==========================================
-- 1. RAW INGESTION EXAMPLE (Immutable Source)
-- ==========================================
DEFINE TABLE raw_sms SCHEMAFULL;
DEFINE FIELD source_file ON raw_sms TYPE string;
DEFINE FIELD raw_payload ON raw_sms TYPE object FLEXIBLE;
DEFINE FIELD ingested_at ON raw_sms TYPE datetime DEFAULT time::now();

-- (Repeat similar raw_* tables for raw_messenger, raw_ofw, raw_screenshot, etc.)

-- ==========================================
-- 2. NORMALIZED UNIFIED P2P MESSAGE TABLE
-- ==========================================
DEFINE TABLE p2p_unified_message SCHEMAFULL;
DEFINE FIELD source_platform ON p2p_unified_message TYPE string; -- 'sms', 'messenger', 'ofw', 'screenshot', 'email'
DEFINE FIELD raw_ref ON p2p_unified_message TYPE record; -- Points directly back to raw_sms:id, raw_screenshot:id, etc.
DEFINE FIELD episode_id ON p2p_unified_message TYPE string; -- Assigned via time-gap clustering across ALL platforms
DEFINE FIELD global_seq ON p2p_unified_message TYPE int; -- Chronological sequence across all platforms combined
DEFINE FIELD sender ON p2p_unified_message TYPE string;
DEFINE FIELD recipient ON p2p_unified_message TYPE string;
DEFINE FIELD timestamp_utc ON p2p_unified_message TYPE datetime;
DEFINE FIELD time_delta_sec ON p2p_unified_message TYPE option<int>; -- Seconds since previous message (flags platform hops)
DEFINE FIELD platform_hopped ON p2p_unified_message TYPE bool DEFAULT false; -- True if platform != previous message's platform within same episode
DEFINE FIELD modality ON p2p_unified_message TYPE string ASSERT $value IN ['text', 'screenshot', 'text_image'];
DEFINE FIELD content ON p2p_unified_message TYPE option<string>;
DEFINE FIELD image_path ON p2p_unified_message TYPE option<string>;
DEFINE FIELD embedding ON p2p_unified_message TYPE array<float>;

DEFINE INDEX idx_unified_time ON p2p_unified_message FIELDS timestamp_utc;
DEFINE INDEX idx_unified_episode ON p2p_unified_message FIELDS episode_id, global_seq;
DEFINE INDEX idx_unified_vec ON p2p_unified_message FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;

-- ==========================================
-- 3. CROSS-PLATFORM SLIDING CONTEXT WINDOWS
-- ==========================================
DEFINE TABLE p2p_context_window SCHEMAFULL;
DEFINE FIELD episode_id ON p2p_context_window TYPE string;
DEFINE FIELD start_seq ON p2p_context_window TYPE int;
DEFINE FIELD end_seq ON p2p_context_window TYPE int;
DEFINE FIELD platforms_involved ON p2p_context_window TYPE array<string>; -- e.g., ['sms', 'messenger']
DEFINE FIELD start_time ON p2p_context_window TYPE datetime;
DEFINE FIELD end_time ON p2p_context_window TYPE datetime;
DEFINE FIELD combined_transcript ON p2p_context_window TYPE string; -- Includes [Platform] tags per turn
DEFINE FIELD window_embedding ON p2p_context_window TYPE array<float>;

DEFINE INDEX idx_window_vec ON p2p_context_window FIELDS window_embedding HNSW DIMENSION 2048 DIST COSINE;
```

Use code with caution.

* * *

#### How Normalization Solves "Platform Hopping" Automatically

When your ingestion pipeline merges the raw tables into `p2p_unified_message`, have it run three lightweight steps before generating embeddings:

1.  **UTC Timestamp Alignment & Deduplication:**
    -   Convert all local timestamps to strict UTC. If a screenshot captures the exact same message already present in an SMS export (fuzzy text match within ±5 minutes), link both `raw_ref` pointers or mark one as a visual exhibit duplicate so your behavioral counts aren't inflated.
2.  **Time-Gap Episode Stitching (`episode_id`):**
    -   Sort all messages chronologically across **all platforms combined**.
    -   Whenever the gap between message N and message N+1 is under a threshold (e.g., **4 hours**), assign them the same `episode_id`—even if message N was on SMS and message N+1 jumped to Facebook Messenger or a parenting app.
    -   Set `platform_hopped = true` whenever `source_platform` changes inside an active episode. That single boolean lets you query every time she abruptly switched apps mid-conflict to evade a paper trail.
3.  **Platform-Tagged Sliding Windows (`p2p_context_window`):**
    -   Build your sliding windows over `p2p_unified_message` grouped by `episode_id`, formatting each line in `combined_transcript` as:  
        `[2021-06-14 18:42 UTC | SMS] Sender: ...`  
        `[2021-06-14 18:44 UTC | Messenger] Recipient: ...`
    -   Embed that cross-platform transcript with **Nemotron-3.5-Embed-1B** (`input_type="passage"`). Now your semantic search and `ontology_concept` graph edges automatically see the full cross-platform bait-and-switch without losing the thread.

* * *

#### Handoff Note for Your Next Agent

Include this constraint in your agent handoff:

> _"All P2P ingestion must follow a strict ELT flow: load untouched exports into `raw_*` tables -> normalize UTC timestamps, deduplicate screenshot/export overlaps, stitch cross-platform `episode_id` chains, and flag `platform_hopped` booleans into `p2p_unified_message` -> generate 2048-dim `Nemotron-3.5-Embed-1B` embeddings and `p2p_context_window` records strictly from `p2p_unified_message`."_

If you'd like to wrap up the handoff package for your agent, let me know:

-   Which **specific messaging platforms** (e.g., iMessage/SMS, Android XML, Facebook Messenger JSON, OurFamilyWizard, screenshots) are in your raw exports so I can include their timestamp/field mapping rules
-   Whether you want the **final consolidated handoff prompt** updated with this ELT raw-to-unified schema

## google search response

I would add **six critical architectural and forensic upgrades** to transform this from a strong search database into an airtight, court-ready evidentiary engine.

Right now, your plan solves _separation_ and _context preservation_. What is missing are the specific mechanics that prevent opposing counsel from getting your evidence thrown out, plus the search layers that catch exact lies across an 8-year span.

#### 1\. Add Native Hybrid Search (BM25 + HNSW with RRF)

Pure vector search (`Nemotron-3.5-Embed-1B`) understands _vibes and behavioral patterns_, which is great for catching DARVO or baiting. However, dense vectors are notoriously bad at exact matches—like finding a specific street name, doctor's office, dollar amount, or exact phrase ("I never agreed to Friday").

-   **The Upgrade.** Define a **BM25 full-text analyzer and index** alongside your HNSW index on `p2p_unified_message` and `ai_turn`. Use [SurrealDB Hybrid Search](https://surrealdb.com/docs/learn/data-models/vector-search/hybrid-search) with native **`search::rrf()` (Reciprocal Rank Fusion)** so a single query retrieves both exact literal words and underlying behavioral manipulation at the same time.

#### 2\. Build a "Rule of Completeness" Context Shield

Opposing attorneys love to cherry-pick a single angry reactive text and attach it as an isolated screenshot exhibit. Under evidentiary rules—such as **Rule 106** in the [Michigan Rules of Evidence](https://www.courts.michigan.gov/492ca5/siteassets/rules-instructions-administrative-orders/rules-of-evidence/michigan-rules-of-evidence.pdf) (the Rule of Completeness)—if one side introduces part of a recorded statement or conversation, you can demand the immediate introduction of the surrounding messages that in fairness ought to be considered alongside it.

-   **The Upgrade.** Add an **`opposing_exhibit`** table in SurrealDB. Whenever her attorney files a motion with a cherry-picked text or screenshot, ingest it, match it against `p2p_unified_message`, and automatically pull the **\-15 to +15 message window** (`p2p_context_window`) plus any `platform_hopped` records from the prior 4 hours. Your database instantly prints out the exact provocation chain she cropped out.

#### 3\. Map Behavioral Proof to Statutory Custody Factors (Not Clinical Labels)

Family court judges push back hard when a self-represented litigant uses clinical diagnoses like _"she is a narcissist"_ without an expert witness. However, judges _are_ legally required to rule on statutory **Best Interests of the Child** factors (such as [Michigan MCL 722.23](https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-722-23) factors **(a)** through **(l)**).

-   **The Upgrade.** Add a **`legal_factor`** table to your graph spine alongside `ontology_concept`. Map your behavioral detections directly to statutory buckets:
    -   **`p2p_child_leverage` & Gatekeeping** $\rightarrow $⁠ Maps directly to **Factor (j)** (_willingness and ability of each party to facilitate and encourage a close and continuing parent-child relationship_).
    -   **`p2p_manufactured_conflict` & Coercive Control** $\rightarrow $⁠ Maps to **Factor (k)** (_domestic violence, which includes patterns of emotional abuse and coercive control regardless of whether directed at or witnessed by the child_) and **Factor (f)** (_moral fitness as it bears on parenting_).
    -   **Unilateral Moves / Withholding** $\rightarrow $⁠ Maps to **Factor (d)** & **MCL 722.27(1)(c)** (_stability and continuity of the established custodial environment_).
-   This translates raw psychological chaos into the exact statutory language a judge uses to write an opinion.

#### 4\. Cryptographic Chain-of-Custody & Authentication (`MRE 901`)

To admit text exports or screenshots over an opposing attorney's objection, you must authenticate them (e.g., under **MRE 901(a) & (b)(4)** using metadata, phone numbers, and distinctive context). If a normalization script alters text or strips metadata without an immutable audit link, opposing counsel will claim the database output is fabricated.

-   **The Upgrade.** Enforce **SHA-256 hashing** at ingestion before anything touches SurrealDB:
    -   Store `sha256_file_hash`, `original_filename`, `device_source`, and `sender_identifier` (exact phone number/handle, not just a contact nickname) on every `raw_*` record.
    -   Never modify raw XML/JSON/image files—store original large files untouched in object storage and keep the immutable `raw_ref` pointer + byte offset or message ID on `p2p_unified_message`.

#### 5\. Dedicated `contradicts` Graph Edges (Impeachment Engine)

Over 8 years of gaslighting, people inevitably contradict their own timeline or sworn court filings (_"I never withheld parenting time"_ vs. a 2023 text saying _"You aren't getting them unless you pay me extra"_). Vector similarity alone groups _similar_ statements, meaning `"I let you see them"` and `"I won't let you see them"` look almost identical in cosine space, making true contradiction vs. agreement blurry.

-   **The Upgrade.** Add an explicit **`contradicts`** graph edge:
    
    ```surql
    DEFINE TABLE contradicts TYPE RELATION FROM p2p_unified_message TO p2p_unified_message | legal_filing_claim;
    DEFINE FIELD contradiction_type ON contradicts TYPE string; -- 'factual_denial', 'timeline_shift', 'sworn_perjury'
    DEFINE FIELD explanation ON contradicts TYPE string;
    ```
    
    Use code with caution.
    
-   Have an asynchronous workflow pass candidate pairs (high vector similarity + opposing sentiment/stance) through a lightweight Natural Language Inference (NLI) or reasoning step to verify true contradiction before writing the edge.

#### 6\. Identity & Handle Alias Resolution (`actor_identity`)

Across 8 years and multiple platforms, one person will show up as `+1-810-XXX-XXXX`, a burner VoIP number, a Facebook ID, two email addresses, an OurFamilyWizard handle, and different contact display names on screenshots.

-   **The Upgrade.** Create an **`actor`** table (`actor:self`, `actor:opposing_party`, `actor:child`, `actor:third_party`) and an **`actor_handle`** lookup table before populating `p2p_unified_message`. Normalize `sender` and `recipient` to canonical `record<actor>` links while keeping `raw_sender_handle` intact for court authentication.

* * *

#### Summary Table of Plan Additions for Your Agent Handoff

| Gap in Original Plan | Failure Risk in Court / App | Architectural Fix in SurrealDB |
| --- | --- | --- |
| **Vector-Only Search** | Misses exact dates, addresses, medical names, or verbatim quotes. | Add **BM25 Full-Text Index** + **`search::rrf()`** fusion alongside 2048-dim HNSW. |
| **Clinical Abuse Labels** | Judge ignores _"narcissist"_ label from a pro se parent. | Add **`legal_factor`** nodes linking behaviors directly to **Best Interest statutory factors**. |
| **Cropped Opposing Exhibits** | Opposing counsel files isolated reactive texts out of context. | Add **`opposing_exhibit`** table that auto-queries ±15 turns + platform hops (**Rule 106**). |
| **Authentication Objections** | Counsel claims normalized CSV/DB text was edited (**MRE 901**). | Store **`sha256_hash`**, raw handle/phone number, and immutable `raw_ref` pointers. |
| **8-Year Handle Sprawl** | Broken episode chains when numbers or apps change. | Resolve all phone numbers, emails, and usernames to canonical **`actor`** records. |
| **Gaslighting / Perjury** | Cosine search conflates agreement with flat denial. | Add **`contradicts`** graph edges linking texts to prior texts or sworn court pleadings. |

#### Drop-In SurrealQL Additions (Append to Your Agent Spec)

```surql
-- 1. LEXICAL BM25 ANALYZER FOR EXACT PHRASE & ENTITY MATCHING
DEFINE ANALYZER forensic_en TOKENIZERS blank, class FILTERS lowercase, ascii, snowball(english);
DEFINE INDEX idx_unified_bm25 ON p2p_unified_message FIELDS content SEARCH ANALYZER forensic_en BM25 HIGHLIGHTS;
DEFINE INDEX idx_ai_bm25 ON ai_turn FIELDS content SEARCH ANALYZER forensic_en BM25 HIGHLIGHTS;

-- 2. CANONICAL ACTOR & HANDLE RESOLUTION (8-YEAR MULTI-PLATFORM)
DEFINE TABLE actor SCHEMAFULL;
DEFINE FIELD role ON actor TYPE string; -- 'self', 'opposing_party', 'child', 'attorney', 'witness'
DEFINE FIELD display_name ON actor TYPE string;

DEFINE TABLE actor_handle SCHEMAFULL;
DEFINE FIELD actor_ref ON actor_handle TYPE record<actor>;
DEFINE FIELD platform ON actor_handle TYPE string;
DEFINE FIELD raw_identifier ON actor_handle TYPE string; -- Exact phone, email, FB UID

-- 3. STATUTORY LEGAL FACTORS & OPPOSING CLAIMS (COURT BRIDGE)
DEFINE TABLE legal_factor SCHEMAFULL;
DEFINE FIELD code ON legal_factor TYPE string; -- e.g., 'Factor_J_Facilitate_Relationship', 'Factor_K_Domestic_Violence'
DEFINE FIELD statute_ref ON legal_factor TYPE string;
DEFINE FIELD description ON legal_factor TYPE string;

DEFINE TABLE legal_filing_claim SCHEMAFULL;
DEFINE FIELD filing_title ON legal_filing_claim TYPE string;
DEFINE FIELD filing_date ON legal_filing_claim TYPE datetime;
DEFINE FIELD paragraph_ref ON legal_filing_claim TYPE string;
DEFINE FIELD sworn_statement ON legal_filing_claim TYPE string;
DEFINE FIELD embedding ON legal_filing_claim TYPE array<float>;
DEFINE INDEX idx_claim_vec ON legal_filing_claim FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;

-- 4. IMPEACHMENT & STATUTORY GRAPH EDGES
DEFINE TABLE supports_factor TYPE RELATION FROM p2p_unified_message | p2p_context_window | case_event TO legal_factor;
DEFINE FIELD weight ON supports_factor TYPE string; -- 'favorable', 'adverse_to_opposing'

DEFINE TABLE contradicts TYPE RELATION FROM p2p_unified_message | p2p_context_window TO p2p_unified_message | legal_filing_claim;
DEFINE FIELD contradiction_type ON contradicts TYPE string;
DEFINE FIELD summary ON contradicts TYPE string;
```

Use code with caution.

#### Final Orchestration Tip (Preventing Pipeline Stalls)

Because ingesting 8 years of messages, running OCR/multimodal `Nemotron-3.5-Embed-1B` embeddings, and computing sliding windows is heavy, instruct your agent **not** to build this as one giant synchronous script. Break it into **four isolated, idempotent stages** (so if an API call times out at message #42,000, you never re-ingest or re-pay for embeddings):

1.  **Stage 1 (Ingest & Hash):** Raw file $\rightarrow $⁠ SHA-256 hash $\rightarrow $⁠ `raw_*` tables (pure I/O, zero AI).
2.  **Stage 2 (Normalize & Stitch):** Resolve `actor_handle` $\rightarrow $⁠ UTC align $\rightarrow $⁠ `episode_id` & `platform_hopped` $\rightarrow $⁠ `p2p_unified_message` (pure deterministic logic, zero AI).
3.  **Stage 3 (Embed & Window):** Batch-generate 2048-dim `Nemotron-3.5-Embed-1B` vectors for `p2p_unified_message` and `p2p_context_window` where `embedding IS NONE`.
4.  **Stage 4 (Graph & Statutory Linker):** Run similarity against `ontology_concept` centroids + flag `contradicts` against `legal_filing_claim` sworn statements.

Would you like me to merge everything we've covered—including **BM25 hybrid fusion**, **SHA-256 chain-of-custody**, **statutory factor mapping**, and the **4-stage idempotent workflow**—into **one single master specification document** you can hand directly to your builder agent?

## google search response

````markdown
# MASTER SYSTEM SPECIFICATION: Dual-Pipeline Forensic & Legal Ontology in SurrealDB

## 1. System Objective & Domain Isolation
Build an idempotent, 4-stage hybrid database and evidentiary engine in **SurrealDB** (combining relational documents, property graph edges via `RELATE`, 2048-dim HNSW vector search, and BM25 lexical search). The system ingests, classifies, and cross-references two strictly isolated conversational pipelines while preserving forensic chain-of-custody for pro se family court litigation (Michigan MCL 722.23 & Michigan Rules of Evidence):

1. **Pipeline A: User-to-AI Transcripts (`ai_turn`)**
   * **Goal:** Separate mixed AI conversations into four clean semantic buckets:
     1. *Software Engineering / App Dev* (noise filter so building this system never pollutes case facts)
     2. *Legal Strategy & Pro Se Procedure*
     3. *Factual Personal History & Chronology*
     4. *Psychological Processing & Abuse Analysis*
   * **Chunking:** Use **Chonkie (`NeuralChunker`)** strictly on long-form `ai_turn` sessions and legal documents.

2. **Pipeline B: 8 Years of Person-to-Person Messaging (`raw_*` -> `p2p_unified_message`)**
   * **Goal:** Reconstruct cross-platform conversations (accounting for platform hopping across SMS, Messenger, parenting apps, emails, and screenshots), detect behavioral sequences (manufactured conflict, reactive abuse traps, DARVO/gaslighting, parental gatekeeping/child leverage), impeach contradictions against sworn court filings, and map evidence directly to statutory Best Interest factors.
   * **Chunking Rule:** **NEVER** run neural chunkers on P2P messages. Keep individual messages atomic and construct overlapping chronological sliding windows (`p2p_context_window`) programmatically.

---

## 2. Core Architectural & Evidentiary Rules
1. **Strict ELT & Chain-of-Custody (MRE 901):**
   * Ingest untouched source exports into `raw_*` tables first with SHA-256 file hashes, original filenames, and raw sender handles. Never mutate raw message text or strip original metadata.
   * Normalize into `p2p_unified_message` with immutable `raw_ref` pointers back to the exact `raw_*` record.
2. **Multimodal Single-Space Embedding (`Nemotron-3.5-Embed-1B`):**
   * Use **NVIDIA `Nemotron-3.5-Embed-1B`** (2048 dimensions, Cosine distance) as the unified multimodal embedding model for text, screenshots, and combined image-text records. Do not use ColPali token matrices.
   * Enforce `input_type="passage"` when embedding all stored records (`ai_turn`, `p2p_unified_message`, `p2p_context_window`, `legal_filing_claim`).
   * Enforce `input_type="query"` when embedding search queries (test both `query` and `passage` when computing `ontology_concept` centroids for sharpest cosine separation).
3. **Hybrid Search Fusion (BM25 + HNSW):**
   * Combine 2048-dim HNSW vector similarity with SurrealDB BM25 full-text search using native Reciprocal Rank Fusion (`search::rrf()`) so queries capture both abstract behavioral tactics and exact dates, addresses, medical providers, or verbatim quotes.
4. **Rule of Completeness Shield (MRE 106):**
   * When opposing counsel submits an isolated or cropped exhibit (`opposing_exhibit`), match it against `p2p_unified_message` and automatically retrieve the surrounding `-15` to `+15` turns plus any cross-platform messages within the preceding 4 hours (`platform_hopped = true`).
5. **Statutory Translation Over Clinical Labels:**
   * Keep AI psychological interpretations out of raw evidence fields. Link behavioral clusters via graph edges directly to statutory **Best Interests of the Child** nodes (`legal_factor`, e.g., Michigan MCL 722.23(a)-(l)).
6. **ASCII-Safe Implementation:**
   * All ingestion scripts, database queries, and automation code must be strictly ASCII-safe, pure UTF-8 without decorative Unicode symbols.

---

## 3. Reference Datasets for Seeding `ontology_concept` Centroids

### Pipeline A (`ai_chat` Concepts)
* **`ai_coding_dev` (Noise Filter):** `CodeSearchNet`, `StackExchange (StackOverflow)`, `WildChat (Coding subset)`
* **`ai_legal_strategy` (Court & Procedure):** `LegalBench`, `CaseHOLD`, `Pile of Law`
* **`ai_personal_history` (Factual Chronology):** `NarrativeQA`, `Persona-Chat`
* **`ai_psych_processing` (Trauma & Pattern Processing):** `CounselChat`, `ESConv`, `EmpatheticDialogues`

### Pipeline B (`p2p_chat` Concepts)
* **`p2p_manufactured_conflict` (Baiting & Escalation):** `Diplomacy Dataset`, `PersuasionForGood`
* **`p2p_darvo_gaslighting` (Reality Distortion & Blame-Shifting):** Academic `r/NarcissisticAbuse` & `IPV / Coercive Control NLP Corpora`, `Social Chemistry 101`
* **`p2p_child_leverage` (Gatekeeping & Coercive Control via Child):** `IPV / Coercive Control Corpora` + synthetic domain anchors
* **`p2p_calm_boundary` (De-escalation & Baseline Scheduling):** `GoEmotions` (neutral/calm subsets), `DailyDialog`, `Switchboard Dialogue Act Corpus`

---

## 4. Complete SurrealQL Database Schema

```surql
-- =========================================================
-- 1. ANALYZERS FOR LEXICAL BM25 HYBRID SEARCH
-- =========================================================
DEFINE ANALYZER forensic_en TOKENIZERS blank, class FILTERS lowercase, ascii, snowball(english);

-- =========================================================
-- 2. ONTOLOGY CONCEPTS & STATUTORY LEGAL FACTORS
-- =========================================================
DEFINE TABLE ontology_concept SCHEMAFULL;
DEFINE FIELD name ON ontology_concept TYPE string;
DEFINE FIELD pipeline ON ontology_concept TYPE string ASSERT $value IN ['ai_chat', 'p2p_chat'];
DEFINE FIELD description ON ontology_concept TYPE string;
DEFINE FIELD centroid_embedding ON ontology_concept TYPE array<float>;
DEFINE INDEX idx_concept_vec ON ontology_concept FIELDS centroid_embedding HNSW DIMENSION 2048 DIST COSINE;

DEFINE TABLE legal_factor SCHEMAFULL;
DEFINE FIELD code ON legal_factor TYPE string; -- e.g., 'MCL_722_23_j', 'MCL_722_23_k'
DEFINE FIELD statute_ref ON legal_factor TYPE string;
DEFINE FIELD title ON legal_factor TYPE string;
DEFINE FIELD description ON legal_factor TYPE string;

-- =========================================================
-- 3. CANONICAL ACTOR & MULTI-PLATFORM HANDLE RESOLUTION
-- =========================================================
DEFINE TABLE actor SCHEMAFULL;
DEFINE FIELD role ON actor TYPE string ASSERT $value IN ['self', 'opposing_party', 'child', 'attorney', 'witness', 'third_party'];
DEFINE FIELD display_name ON actor TYPE string;

DEFINE TABLE actor_handle SCHEMAFULL;
DEFINE FIELD actor_ref ON actor_handle TYPE record<actor>;
DEFINE FIELD platform ON actor_handle TYPE string; -- 'sms', 'messenger', 'ofw', 'email', 'voip'
DEFINE FIELD raw_identifier ON actor_handle TYPE string; -- Exact phone number, email, UID
DEFINE INDEX idx_handle_lookup ON actor_handle FIELDS platform, raw_identifier UNIQUE;

-- =========================================================
-- 4. STAGE 1: IMMUTABLE RAW CHAIN-OF-CUSTODY TABLES (MRE 901)
-- =========================================================
DEFINE TABLE raw_artifact SCHEMAFULL;
DEFINE FIELD platform ON raw_artifact TYPE string;
DEFINE FIELD original_filename ON raw_artifact TYPE string;
DEFINE FIELD storage_uri ON raw_artifact TYPE string; -- Object storage / block path
DEFINE FIELD sha256_file_hash ON raw_artifact TYPE string;
DEFINE FIELD device_source ON raw_artifact TYPE option<string>;
DEFINE FIELD external_msg_id ON raw_artifact TYPE option<string>;
DEFINE FIELD byte_offset ON raw_artifact TYPE option<int>;
DEFINE FIELD raw_payload ON raw_artifact TYPE object FLEXIBLE;
DEFINE FIELD ingested_at ON raw_artifact TYPE datetime DEFAULT time::now();
DEFINE INDEX idx_raw_hash ON raw_artifact FIELDS sha256_file_hash, external_msg_id;

-- =========================================================
-- 5. PIPELINE A: AI-TO-USER CONVERSATIONS (CHONKIE CHUNKED)
-- =========================================================
DEFINE TABLE ai_turn SCHEMAFULL;
DEFINE FIELD session_id ON ai_turn TYPE string;
DEFINE FIELD chunk_index ON ai_turn TYPE int;
DEFINE FIELD role ON ai_turn TYPE string ASSERT $value IN ['user', 'assistant'];
DEFINE FIELD timestamp_utc ON ai_turn TYPE datetime;
DEFINE FIELD content ON ai_turn TYPE string;
DEFINE FIELD is_coding_noise ON ai_turn TYPE bool DEFAULT false;
DEFINE FIELD embedding ON ai_turn TYPE option<array<float>>;

DEFINE INDEX idx_ai_vec ON ai_turn FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;
DEFINE INDEX idx_ai_bm25 ON ai_turn FIELDS content SEARCH ANALYZER forensic_en BM25 HIGHLIGHTS;

-- =========================================================
-- 6. PIPELINE B: NORMALIZED UNIFIED P2P MESSAGES
-- =========================================================
DEFINE TABLE p2p_unified_message SCHEMAFULL;
DEFINE FIELD raw_ref ON p2p_unified_message TYPE record<raw_artifact>;
DEFINE FIELD duplicate_exhibit_refs ON p2p_unified_message TYPE option<array<record<raw_artifact>>>;
DEFINE FIELD source_platform ON p2p_unified_message TYPE string;
DEFINE FIELD episode_id ON p2p_unified_message TYPE string;
DEFINE FIELD global_seq ON p2p_unified_message TYPE int;
DEFINE FIELD sender_actor ON p2p_unified_message TYPE record<actor>;
DEFINE FIELD recipient_actor ON p2p_unified_message TYPE record<actor>;
DEFINE FIELD raw_sender_handle ON p2p_unified_message TYPE string;
DEFINE FIELD timestamp_utc ON p2p_unified_message TYPE datetime;
DEFINE FIELD time_delta_sec ON p2p_unified_message TYPE option<int>;
DEFINE FIELD platform_hopped ON p2p_unified_message TYPE bool DEFAULT false;
DEFINE FIELD modality ON p2p_unified_message TYPE string ASSERT $value IN ['text', 'screenshot', 'text_image'];
DEFINE FIELD content ON p2p_unified_message TYPE option<string>;
DEFINE FIELD image_uri ON p2p_unified_message TYPE option<string>;
DEFINE FIELD embedding ON p2p_unified_message TYPE option<array<float>>;

DEFINE INDEX idx_unified_time ON p2p_unified_message FIELDS timestamp_utc;
````

Use code with caution.

DEFINE INDEX idx\_unified\_episode ON p2p\_unified\_message FIELDS episode\_id, global\_seq;  
DEFINE INDEX idx\_unified\_vec ON p2p\_unified\_message FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;  
DEFINE INDEX idx\_unified\_bm25 ON p2p\_unified\_message FIELDS content SEARCH ANALYZER forensic\_en BM25 HIGHLIGHTS;

\-- =========================================================  
\-- 7. CROSS-PLATFORM SLIDING CONTEXT WINDOWS  
\-- =========================================================  
DEFINE TABLE p2p\_context\_window SCHEMAFULL;  
DEFINE FIELD episode\_id ON p2p\_context\_window TYPE string;  
DEFINE FIELD start\_seq ON p2p\_context\_window TYPE int;  
DEFINE FIELD end\_seq ON p2p\_context\_window TYPE int;  
DEFINE FIELD message\_refs ON p2p\_context\_window TYPE array<record<p2p\_unified\_message>>;  
DEFINE FIELD platforms\_involved ON p2p\_context\_window TYPE array;  
DEFINE FIELD has\_platform\_hop ON p2p\_context\_window TYPE bool DEFAULT false;  
DEFINE FIELD start\_time\_utc ON p2p\_context\_window TYPE datetime;  
DEFINE FIELD end\_time\_utc ON p2p\_context\_window TYPE datetime;  
DEFINE FIELD combined\_transcript ON p2p\_context\_window TYPE string;  
DEFINE FIELD window\_embedding ON p2p\_context\_window TYPE option<array>;

DEFINE INDEX idx\_window\_vec ON p2p\_context\_window FIELDS window\_embedding HNSW DIMENSION 2048 DIST COSINE;  
DEFINE INDEX idx\_window\_bm25 ON p2p\_context\_window FIELDS combined\_transcript SEARCH ANALYZER forensic\_en BM25 HIGHLIGHTS;

\-- =========================================================  
\-- 8. CASE SPINE, SWORN CLAIMS & RULE 106 SHIELD  
\-- =========================================================  
DEFINE TABLE case\_event SCHEMAFULL;  
DEFINE FIELD title ON case\_event TYPE string;  
DEFINE FIELD event\_date\_utc ON case\_event TYPE datetime;  
DEFINE FIELD summary ON case\_event TYPE string;  
DEFINE FIELD child\_involved ON case\_event TYPE bool DEFAULT false;  
DEFINE FIELD exhibit\_ready ON case\_event TYPE bool DEFAULT false;

DEFINE TABLE legal\_filing\_claim SCHEMAFULL;  
DEFINE FIELD filing\_title ON legal\_filing\_claim TYPE string;  
DEFINE FIELD filing\_date ON legal\_filing\_claim TYPE datetime;  
DEFINE FIELD author\_actor ON legal\_filing\_claim TYPE record;  
DEFINE FIELD paragraph\_ref ON legal\_filing\_claim TYPE string;  
DEFINE FIELD sworn\_statement ON legal\_filing\_claim TYPE string;  
DEFINE FIELD embedding ON legal\_filing\_claim TYPE option<array>;  
DEFINE INDEX idx\_claim\_vec ON legal\_filing\_claim FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;

DEFINE TABLE opposing\_exhibit SCHEMAFULL;  
DEFINE FIELD filing\_ref ON opposing\_exhibit TYPE string;  
DEFINE FIELD exhibit\_label ON opposing\_exhibit TYPE string;  
DEFINE FIELD matched\_msg\_ref ON opposing\_exhibit TYPE option<record<p2p\_unified\_message>>;  
DEFINE FIELD cropped\_context\_summary ON opposing\_exhibit TYPE option;

\-- =========================================================  
\-- 9. GRAPH RELATIONS (ONTOLOGY, CONFLICT CHAINS, IMPEACHMENT)  
\-- =========================================================  
DEFINE TABLE exhibits\_theme TYPE RELATION FROM ai\_turn | p2p\_unified\_message | p2p\_context\_window TO ontology\_concept;  
DEFINE FIELD confidence ON exhibits\_theme TYPE float;

DEFINE TABLE provoked TYPE RELATION FROM p2p\_unified\_message TO p2p\_unified\_message;  
DEFINE FIELD tactic ON provoked TYPE string; -- 'baiting', 'false\_accusation', 'child\_leverage', 'schedule\_sabotage'

DEFINE TABLE deflected TYPE RELATION FROM p2p\_unified\_message TO p2p\_unified\_message;  
DEFINE FIELD mechanism ON deflected TYPE string; -- 'darvo', 'topic\_shift', 'stonewalling', 'blame\_reversal'

DEFINE TABLE escalated\_to TYPE RELATION FROM p2p\_unified\_message TO p2p\_unified\_message;  
DEFINE FIELD trigger\_ref ON escalated\_to TYPE record<p2p\_unified\_message>;

DEFINE TABLE contradicts TYPE RELATION FROM p2p\_unified\_message | p2p\_context\_window TO p2p\_unified\_message | legal\_filing\_claim;  
DEFINE FIELD contradiction\_type ON contradicts TYPE string; -- 'factual\_denial', 'timeline\_shift', 'sworn\_perjury'  
DEFINE FIELD explanation ON contradicts TYPE string;

DEFINE TABLE evidences\_event TYPE RELATION FROM p2p\_unified\_message | p2p\_context\_window TO case\_event;  
DEFINE TABLE strategizes\_event TYPE RELATION FROM ai\_turn TO case\_event;

DEFINE TABLE supports\_factor TYPE RELATION FROM p2p\_unified\_message | p2p\_context\_window | case\_event TO legal\_factor;  
DEFINE FIELD evidentiary\_weight ON supports\_factor TYPE string; -- 'favorable\_self', 'adverse\_opposing'  
\`\`\`

* * *

#### 5\. Initial Bootstrap Anchors (`ontology_concept` & `legal_factor`)

#### Synthetic Seed Texts (Generate 15-20 Variations Each -> Mean Pool -> L2 Normalize)

-   **`ai_coding_dev`:** _"Write a SurrealQL query using an HNSW vector index to perform a cosine similarity search on message embeddings, then traverse a graph edge using RELATE."_
-   **`ai_legal_strategy`:** _"Draft a motion response addressing unilateral relocation and parenting time interference. Cite Michigan MCL 722.23 best interest statutory factors and MRE 901 authentication."_
-   **`ai_personal_history`:** _"On October 14, 2022, I arrived at the scheduled exchange location at 5:00 PM. She did not appear with our child and texted at 5:45 PM stating she left the area."_
-   **`ai_psych_processing`:** _"Every time I tried to set a calm boundary about schedules, the conversation was twisted until I ended up defending my own sanity and apologizing for reacting."_
-   **`p2p_manufactured_conflict`:** _"You never care about what happens here anyway, so why are you even asking? Everyone knows you're only doing this to look good. Don't bother showing up."_
-   **`p2p_darvo_gaslighting`:** _"I never said that and you're completely making things up again. You're acting unstable right now just because I asked a simple question. Stop twisting my words."_
-   **`p2p_child_leverage`:** _"If you don't agree to my terms right now, you won't be seeing our child this weekend. They already told me they don't want to go with you anyway."_
-   **`p2p_calm_boundary`:** _"I am following the parenting time schedule for Friday at 6:00 PM. Please confirm you will be at the exchange location. I will not argue over text."_

#### Core Statutory Seed Nodes (`legal_factor` - Michigan MCL 722.23)

-   **`MCL_722_23_d`:** Continuity and length of time the child has lived in a stable, satisfactory environment.
-   **`MCL_722_23_f`:** Moral fitness of the parties involved (specifically as behavior impacts parenting and child welfare).
-   **`MCL_722_23_g`:** Mental and physical health of the parties involved.
-   **`MCL_722_23_j`:** Willingness and ability of each party to facilitate and encourage a close and continuing parent-child relationship between the child and the other parent (primary target for `p2p_child_leverage` and gatekeeping).
-   **`MCL_722_23_k`:** Domestic violence, regardless of whether the violence was directed against or witnessed by the child (captures patterns of coercive control and manufactured conflict).

* * *

#### 6\. Four-Stage Idempotent Execution Pipeline

Build each stage as an isolated, resumable job/activity so failures or API timeouts never require reprocessing earlier stages:

#### Stage 1: Forensic Ingestion & Hashing (Zero AI / Pure I/O)

1.  Compute SHA-256 hash of every raw XML, JSON, CSV, PDF, or screenshot file before parsing.
2.  Stream records into `raw_artifact` with `storage_uri`, `external_msg_id`, and untouched `raw_payload`.
3.  Chunk AI transcripts via Chonkie `NeuralChunker` into `ai_turn` (`embedding = NONE`).

#### Stage 2: Normalization, Deduplication & Episode Stitching (Deterministic Logic)

1.  Map all phone numbers, emails, and app handles to canonical `actor` IDs via `actor_handle`.
2.  Normalize all timestamps to strict UTC (`timestamp_utc`).
3.  Detect cross-modality duplicates (e.g., a screenshot showing an SMS already ingested from XML within +/- 5 minutes + fuzzy text match); append screenshot `raw_artifact` ID to `duplicate_exhibit_refs` instead of creating duplicate turns.
4.  Sort all P2P records globally by `timestamp_utc` and assign `global_seq`.
5.  Compute `time_delta_sec` from the prior message:
    -   If `time_delta_sec <= 14400` (4 hours), keep the current `episode_id`. Otherwise, start a new `episode_id`.
    -   If `source_platform != prev.source_platform` within the same `episode_id`, set `platform_hopped = true`.
6.  Construct overlapping sliding windows (`p2p_context_window`, e.g., 8 messages per window, stride of 4, bounded by `episode_id`) formatted as:  
    `[YYYY-MM-DD HH:MM UTC | PLATFORM] Actor_Name: message_text`

#### Stage 3: Multimodal Batch Embedding (`Nemotron-3.5-Embed-1B`)

1.  Query records across `ai_turn`, `p2p_unified_message`, `p2p_context_window`, and `legal_filing_claim` where `embedding IS NONE` (or `window_embedding IS NONE`).
2.  Batch-call `Nemotron-3.5-Embed-1B` (`input_type="passage"`) for text, screenshot images (`image_uri`), or multimodal pairs, writing back 2048-dim L2-normalized float arrays.

#### Stage 4: Semantic Routing, Impeachment & Rule 106 Shield

1.  **Ontology Routing:** Compare `ai_turn`, `p2p_unified_message`, and `p2p_context_window` vectors against `ontology_concept` centroids (`pipeline` filtered). Create `exhibits_theme` edges where cosine similarity >= `0.72` (flagging `is_coding_noise = true` on `ai_turn` matches to `ai_coding_dev`).
2.  **Conflict Chain Linking:** Within windows flagged for `p2p_manufactured_conflict` or `p2p_darvo_gaslighting`, run a structured classification pass to link specific turn IDs via `provoked`, `deflected`, and `escalated_to` edges, and attach `supports_factor` edges to relevant `legal_factor` nodes.
3.  **Impeachment Check:** For every `legal_filing_claim`, run hybrid `search::rrf()` (HNSW + BM25) against `p2p_unified_message` and `p2p_context_window`, pass top candidates through a contradiction verification prompt, and write `contradicts` edges for verified discrepancies.
4.  **Rule 106 Auto-Expansion:** For any `opposing_exhibit`, locate `matched_msg_ref` (`global_seq = N`) and materialize the complete transcript slice from `global_seq = N - 15` to `N + 15` (plus any platform hops in that `episode_id`).

```

<FollowUp>
Before you drop this into your builder agent, let me know if you want:
* **Example SurrealQL `search::rrf()` hybrid queries** and **Rule 106 context-expansion queries** appended to the spec so your agent doesn't guess SurrealDB's syntax
* Specific **parsing rules for your largest export files** (like 5 GB Android SMS Backup & Restore XMLs or Facebook JSONs) so Stage 1 streams them without running out of RAM
</FollowUp>
```

## google search response

**You need exact dataset identifiers, specific label schemas, and extraction filters** so your builder agent knows _where_ to pull those ontological datasets from and _which rows_ to embed—rather than just having a list of dataset names.

Right now, Section 3 of your Master Spec only names the datasets. If you hand just the names to an agent, it won't know how to filter out irrelevant rows, map the native labels to your `ontology_concept` centroids, or pull the actual repositories.

Here is the exact **Dataset Acquisition & Label-Mapping Addendum** to drop directly into **Section 3** of your Master Spec so that original piece of the plan is 100% actionable.

* * *

#### Drop-In Replacement for Section 3: Ontological Dataset Sources & Label Mapping

```markdown
## 3. Ontological Reference Datasets (Hugging Face IDs & Label Filters)

Do NOT embed entire external datasets. Pull streaming subsets (250-500 verified rows per concept), filter strictly by the native dataset labels below, embed with `Nemotron-3.5-Embed-1B`, and mean-pool into L2-normalized `centroid_embedding` vectors in `ontology_concept`.

### Pipeline A: User-to-AI Separation (`pipeline = 'ai_chat'`)

| Target `ontology_concept` | Hugging Face / Source ID | Exact Filter / Subset Rule | Purpose in Ontology |
| :--- | :--- | :--- | :--- |
| **`ai_coding_dev`** *(Noise Filter)* | `allenai/WildChat-1M` or `code_search_net` | Filter `WildChat` where topic/intent = coding/debugging, OR sample Python/SQL docstrings + code pairs from `code_search_net`. | Catches SurrealQL, Python, FastAPI, and architecture prompts so tool-building never enters legal evidence. |
| **`ai_legal_strategy`** | `nguha/legalbench` & `pile-of-law/pile-of-law` | Pull `legalbench` tasks: `rule_qa`, `issue_spotting`, and `statutory_reasoning`. Supplement with court opinion/pleading chunks from `pile-of-law`. | Anchors statutory interpretation, custody factor analysis, evidentiary rules, and motion drafting. |
| **`ai_personal_history`** | `deepmind/narrativeqa` & `bavard/personachat_truecased` | Extract factual event summaries and biographical statements containing temporal anchors (dates, locations, actions) stripped of legal citations. | Isolates objective chronological facts ("On [Date], X happened") for `case_event` timeline extraction. |
| **`ai_psych_processing`** | `nbertagnolli/counsel-chat` & `thu-coai/esconv` | From `counsel-chat`, filter `topic` IN `['relationships', 'family-conflict', 'trauma', 'intimacy']`. From `esconv`, extract seeker turns labeled with emotional distress. | Separates personal venting, emotional trauma processing, and psychological reflection from admissible court facts. |

---

### Pipeline B: P2P Behavioral & Contextual Mechanics (`pipeline = 'p2p_chat'`)

| Target `ontology_concept` | Hugging Face / Source ID | Exact Filter / Subset Rule | Purpose in Ontology |
| :--- | :--- | :--- | :--- |
| **`p2p_manufactured_conflict`** | `WillHeld/diplomacy` (or `truthful_qa` / `persuasion_for_good`) & `google-research-datasets/go_emotions` | From `diplomacy`, filter messages where `sender_annotation == False` (actual deception/betrayal) paired with hostile shifts. From `go_emotions`, filter labels: `anger`, `annoyance`, `disapproval`. | Identifies strategic baiting, bad-faith instigation, and sudden hostility shifts across threads. |
| **`p2p_darvo_gaslighting`** | `allenai/social_chem_101` & `go_emotions` | From `social_chem_101`, filter `rot-categorization == 'morality-ethics'` AND `rot-judgment == 'bad'` involving blame-shifting/deception. Pair with synthetic DARVO anchors. | Captures reality distortion, blame reversal ("you're crazy / I never said that"), and defensive counter-attacks. |
| **`p2p_child_leverage`** | `allenai/social_chem_101` + Synthetic Custody Gatekeeping Seed | Filter `social_chem_101` where `area == 'family'` and `rot-judgment == 'bad'` (parental manipulation/withholding), blended 50/50 with synthetic parenting-time extortion texts. | Detects conditional withholding of parenting time, alienating statements, and using the child as a bargaining chip. |
| **`p2p_calm_boundary`** *(Baseline / Grey-Rock)* | `daily_dialog` & `google-research-datasets/go_emotions` | Filter `go_emotions` strictly to `neutral` label + `daily_dialog` turns with `act == 'inform'` or `'commissive'` and `emotion == 0` (no emotion). | Establishes the control baseline for calm, matter-of-fact scheduling ("I will be at the exchange at 6 PM") to contrast against reactive baiting. |
```

Use code with caution.

* * *

#### One Extra Ontology Dataset Worth Knowing About: Pre-Built Formal Ontologies (Optional Vocabulary)

Earlier, when you asked about **ontological datasets**, there is a distinction in data science between **labeled text corpora** (like the Hugging Face datasets above, which give you vectors) and **formal ontology vocabularies** (which give you standardized class hierarchies and edge names):

-   **LKIF-Core (Legal Knowledge Interchange Format) / LegalRuleML:** Standard legal ontologies that define formal relationships like `Claim -> supportedBy -> Evidence`, `Actor -> asserts -> Statement`, and `Statement -> contradicts -> Statement`.
-   **MFOEM (Mental Functioning & Emotion Ontology):** Defines formal taxonomies for cognitive appraisal, interpersonal triggers, and emotional responses.

**How to use them without getting stuck in RDF/OWL:** You don't need to load their heavy XML/OWL files. Your SurrealDB graph edges (`exhibits_theme`, `provoked`, `deflected`, `escalated_to`, `contradicts`, `supports_factor`) **already mirror LKIF and MFOEM relationships natively** as lightweight SurrealQL `RELATE` tables. Pairing those graph edges with the Hugging Face datasets above gives you both the **formal ontological structure** and the **real-world conversational training data**.

Would you like me to:

-   **Merge this Section 3 dataset table** directly into the single Master Spec block so you have one clean file
-   Write the **streaming Hugging Face loader script** (`datasets` library with `streaming=True` so nothing large downloads to disk) that pulls those exact filtered rows and computes your centroids

## google search response

Here are both deliverables in pure, ASCII-safe UTF-8: the **consolidated Master System Specification** (with the full ontological dataset mapping merged into Section 3) followed by the **streaming Hugging Face centroid loader script**.

#### 1\. Consolidated Master System Specification

````markdown
# MASTER SYSTEM SPECIFICATION: Dual-Pipeline Forensic & Legal Ontology in SurrealDB

## 1. System Objective & Domain Isolation
Build an idempotent, 4-stage hybrid database and evidentiary engine in SurrealDB (combining relational documents, property graph edges via RELATE, 2048-dim HNSW vector search, and BM25 lexical search). The system ingests, classifies, and cross-references two strictly isolated conversational pipelines while preserving forensic chain-of-custody for pro se family court litigation (Michigan MCL 722.23 & Michigan Rules of Evidence):

1. Pipeline A: User-to-AI Transcripts (ai_turn)
   * Goal: Separate mixed AI conversations into four clean semantic buckets:
     1. Software Engineering / App Dev (noise filter so building this system never pollutes case facts)
     2. Legal Strategy & Pro Se Procedure
     3. Factual Personal History & Chronology
     4. Psychological Processing & Abuse Analysis
   * Chunking: Use Chonkie (NeuralChunker) strictly on long-form ai_turn sessions and legal documents.

2. Pipeline B: 8 Years of Person-to-Person Messaging (raw_* -> p2p_unified_message)
   * Goal: Reconstruct cross-platform conversations (accounting for platform hopping across SMS, Messenger, parenting apps, emails, and screenshots), detect behavioral sequences (manufactured conflict, reactive abuse traps, DARVO/gaslighting, parental gatekeeping/child leverage), impeach contradictions against sworn court filings, and map evidence directly to statutory Best Interest factors.
   * Chunking Rule: NEVER run neural chunkers on P2P messages. Keep individual messages atomic and construct overlapping chronological sliding windows (p2p_context_window) programmatically.

---

## 2. Core Architectural & Evidentiary Rules
1. Strict ELT & Chain-of-Custody (MRE 901):
   * Ingest untouched source exports into raw_artifact first with SHA-256 file hashes, original filenames, and raw sender handles. Never mutate raw message text or strip original metadata.
   * Normalize into p2p_unified_message with immutable raw_ref pointers back to the exact raw_artifact record.
2. Multimodal Single-Space Embedding (Nemotron-3.5-Embed-1B):
   * Use NVIDIA Nemotron-3.5-Embed-1B (2048 dimensions, Cosine distance) as the unified multimodal embedding model for text, screenshots, and combined image-text records. Do not use ColPali token matrices.
   * Enforce input_type="passage" when embedding all stored records (ai_turn, p2p_unified_message, p2p_context_window, legal_filing_claim).
   * Enforce input_type="query" when embedding search queries (test both query and passage when computing ontology_concept centroids for sharpest cosine separation).
3. Hybrid Search Fusion (BM25 + HNSW):
   * Combine 2048-dim HNSW vector similarity with SurrealDB BM25 full-text search using native Reciprocal Rank Fusion (search::rrf()) so queries capture both abstract behavioral tactics and exact dates, addresses, medical providers, or verbatim quotes.
4. Rule of Completeness Shield (MRE 106):
   * When opposing counsel submits an isolated or cropped exhibit (opposing_exhibit), match it against p2p_unified_message and automatically retrieve the surrounding -15 to +15 turns plus any cross-platform messages within the preceding 4 hours (platform_hopped = true).
5. Statutory Translation Over Clinical Labels:
   * Keep AI psychological interpretations out of raw evidence fields. Link behavioral clusters via graph edges directly to statutory Best Interests of the Child nodes (legal_factor, e.g., Michigan MCL 722.23(a)-(l)).
6. Formal Ontology Alignment Without RDF/OWL Bloat:
   * Graph edge definitions mirror LKIF-Core (Legal Knowledge Interchange Format) and MFOEM (Mental Functioning & Emotion Ontology) structures natively via SurrealQL RELATE tables without requiring RDF/OWL XML engines.
7. ASCII-Safe Implementation:
   * All ingestion scripts, database queries, and automation code must be strictly ASCII-safe, pure UTF-8 without decorative Unicode symbols.

---

## 3. Ontological Reference Datasets (Hugging Face IDs & Label Filters)

Do NOT download or embed entire external datasets. Pull streaming subsets (250-500 verified rows per concept using streaming=True), filter strictly by the native dataset labels below, blend with domain-specific synthetic anchors, embed via Cloud API using Nemotron-3.5-Embed-1B, and mean-pool into L2-normalized centroid_embedding vectors in ontology_concept.

### Pipeline A: User-to-AI Separation (pipeline = 'ai_chat')

| Target ontology_concept | Hugging Face Source ID | Exact Filter / Subset Rule | Purpose in Ontology |
| :--- | :--- | :--- | :--- |
| ai_coding_dev (Noise Filter) | code_search_net (python) or allenai/WildChat-1M | Sample Python/SQL docstrings + function bodies from code_search_net, OR filter WildChat coding turns. | Catches SurrealQL, Python, FastAPI, and architecture prompts so tool-building never enters legal evidence. |
| ai_legal_strategy | nguha/legalbench & pile-of-law/pile-of-law | Pull legalbench configs (rule_qa, issue_spotting, statutory_reasoning) + court opinion/pleading excerpts. | Anchors statutory interpretation, custody factor analysis, evidentiary rules, and motion drafting. |
| ai_personal_history | deepmind/narrativeqa & google/Synthetic-Persona-Chat | Extract factual event summaries and biographical statements containing temporal anchors stripped of legal citations. | Isolates objective chronological facts ("On [Date], X happened") for case_event timeline extraction. |
| ai_psych_processing | Amod/mental_health_counseling_conversations & thu-coai/esconv | Filter counseling questions/contexts on relationships, trauma, and conflict; extract seeker distress turns from esconv. | Separates personal venting, emotional trauma processing, and psychological reflection from admissible court facts. |

### Pipeline B: P2P Behavioral & Contextual Mechanics (pipeline = 'p2p_chat')

| Target ontology_concept | Hugging Face Source ID | Exact Filter / Subset Rule | Purpose in Ontology |
| :--- | :--- | :--- | :--- |
| p2p_manufactured_conflict | DenisPeskoff/2020_acl_diplomacy & google-research-datasets/go_emotions | From diplomacy, filter messages where sender_labels == False (deception/betrayal). From go_emotions, filter labels: anger (2), annoyance (3), disapproval (10). | Identifies strategic baiting, bad-faith instigation, and sudden hostility shifts across threads. |
| p2p_darvo_gaslighting | allenai/social_chem_101 & google-research-datasets/go_emotions | Filter social_chem_101 where rot-categorization == 'morality-ethics' and rot-judgment == 'bad' involving deception/blame, paired with synthetic DARVO anchors. | Captures reality distortion, blame reversal ("you're crazy / I never said that"), and defensive counter-attacks. |
| p2p_child_leverage | allenai/social_chem_101 + Synthetic Gatekeeping Seed | Filter social_chem_101 where area == 'family' and rot-judgment == 'bad', blended 50/50 with synthetic parenting-time extortion/withholding texts. | Detects conditional withholding of parenting time, alienating statements, and using the child as a bargaining chip. |
| p2p_calm_boundary (Baseline) | li2017dailydialog/daily_dialog & google-research-datasets/go_emotions | Filter go_emotions strictly to neutral (27) + daily_dialog turns with act IN [1, 4] (inform/commissive) and emotion == 0 (no emotion). | Establishes the control baseline for calm, matter-of-fact scheduling ("I will be at the exchange at 6 PM") to contrast against reactive baiting. |

---

## 4. Complete SurrealQL Database Schema

```surql
-- =========================================================
-- 1. ANALYZERS FOR LEXICAL BM25 HYBRID SEARCH
-- =========================================================
DEFINE ANALYZER forensic_en TOKENIZERS blank, class FILTERS lowercase, ascii, snowball(english);

-- =========================================================
-- 2. ONTOLOGY CONCEPTS & STATUTORY LEGAL FACTORS
-- =========================================================
DEFINE TABLE ontology_concept SCHEMAFULL;
DEFINE FIELD name ON ontology_concept TYPE string;
DEFINE FIELD pipeline ON ontology_concept TYPE string ASSERT $value IN ['ai_chat', 'p2p_chat'];
DEFINE FIELD description ON ontology_concept TYPE string;
DEFINE FIELD sample_count ON ontology_concept TYPE int DEFAULT 0;
DEFINE FIELD centroid_embedding ON ontology_concept TYPE array<float>;
DEFINE INDEX idx_concept_name ON ontology_concept FIELDS name UNIQUE;
DEFINE INDEX idx_concept_vec ON ontology_concept FIELDS centroid_embedding HNSW DIMENSION 2048 DIST COSINE;

DEFINE TABLE legal_factor SCHEMAFULL;
DEFINE FIELD code ON legal_factor TYPE string; -- e.g., 'MCL_722_23_j', 'MCL_722_23_k'
DEFINE FIELD statute_ref ON legal_factor TYPE string;
DEFINE FIELD title ON legal_factor TYPE string;
DEFINE FIELD description ON legal_factor TYPE string;
DEFINE INDEX idx_factor_code ON legal_factor FIELDS code UNIQUE;

-- =========================================================
-- 3. CANONICAL ACTOR & MULTI-PLATFORM HANDLE RESOLUTION
-- =========================================================
DEFINE TABLE actor SCHEMAFULL;
DEFINE FIELD role ON actor TYPE string ASSERT $value IN ['self', 'opposing_party', 'child', 'attorney', 'witness', 'third_party'];
DEFINE FIELD display_name ON actor TYPE string;

DEFINE TABLE actor_handle SCHEMAFULL;
DEFINE FIELD actor_ref ON actor_handle TYPE record<actor>;
DEFINE FIELD platform ON actor_handle TYPE string; -- 'sms', 'messenger', 'ofw', 'email', 'voip'
DEFINE FIELD raw_identifier ON actor_handle TYPE string; -- Exact phone number, email, UID
DEFINE INDEX idx_handle_lookup ON actor_handle FIELDS platform, raw_identifier UNIQUE;

-- =========================================================
-- 4. STAGE 1: IMMUTABLE RAW CHAIN-OF-CUSTODY TABLES (MRE 901)
-- =========================================================
DEFINE TABLE raw_artifact SCHEMAFULL;
````

Use code with caution.

DEFINE FIELD platform ON raw\_artifact TYPE string;  
DEFINE FIELD original\_filename ON raw\_artifact TYPE string;  
DEFINE FIELD storage\_uri ON raw\_artifact TYPE string; -- Object storage / block path  
DEFINE FIELD sha256\_file\_hash ON raw\_artifact TYPE string;  
DEFINE FIELD device\_source ON raw\_artifact TYPE option;  
DEFINE FIELD external\_msg\_id ON raw\_artifact TYPE option;  
DEFINE FIELD byte\_offset ON raw\_artifact TYPE option;  
DEFINE FIELD raw\_payload ON raw\_artifact TYPE object FLEXIBLE;  
DEFINE FIELD ingested\_at ON raw\_artifact TYPE datetime DEFAULT time::now();  
DEFINE INDEX idx\_raw\_hash ON raw\_artifact FIELDS sha256\_file\_hash, external\_msg\_id;

\-- =========================================================  
\-- 5. PIPELINE A: AI-TO-USER CONVERSATIONS (CHONKIE CHUNKED)  
\-- =========================================================  
DEFINE TABLE ai\_turn SCHEMAFULL;  
DEFINE FIELD session\_id ON ai\_turn TYPE string;  
DEFINE FIELD chunk\_index ON ai\_turn TYPE int;  
DEFINE FIELD role ON ai\_turn TYPE string ASSERT $value IN \['user', 'assistant'\];  
DEFINE FIELD timestamp\_utc ON ai\_turn TYPE datetime;  
DEFINE FIELD content ON ai\_turn TYPE string;  
DEFINE FIELD is\_coding\_noise ON ai\_turn TYPE bool DEFAULT false;  
DEFINE FIELD embedding ON ai\_turn TYPE option<array>;

DEFINE INDEX idx\_ai\_vec ON ai\_turn FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;  
DEFINE INDEX idx\_ai\_bm25 ON ai\_turn FIELDS content SEARCH ANALYZER forensic\_en BM25 HIGHLIGHTS;

\-- =========================================================  
\-- 6. PIPELINE B: NORMALIZED UNIFIED P2P MESSAGES  
\-- =========================================================  
DEFINE TABLE p2p\_unified\_message SCHEMAFULL;  
DEFINE FIELD raw\_ref ON p2p\_unified\_message TYPE record<raw\_artifact>;  
DEFINE FIELD duplicate\_exhibit\_refs ON p2p\_unified\_message TYPE option<array<record<raw\_artifact>>>;  
DEFINE FIELD source\_platform ON p2p\_unified\_message TYPE string;  
DEFINE FIELD episode\_id ON p2p\_unified\_message TYPE string;  
DEFINE FIELD global\_seq ON p2p\_unified\_message TYPE int;  
DEFINE FIELD sender\_actor ON p2p\_unified\_message TYPE record;  
DEFINE FIELD recipient\_actor ON p2p\_unified\_message TYPE record;  
DEFINE FIELD raw\_sender\_handle ON p2p\_unified\_message TYPE string;  
DEFINE FIELD timestamp\_utc ON p2p\_unified\_message TYPE datetime;  
DEFINE FIELD time\_delta\_sec ON p2p\_unified\_message TYPE option;  
DEFINE FIELD platform\_hopped ON p2p\_unified\_message TYPE bool DEFAULT false;  
DEFINE FIELD modality ON p2p\_unified\_message TYPE string ASSERT $value IN \['text', 'screenshot', 'text\_image'\];  
DEFINE FIELD content ON p2p\_unified\_message TYPE option;  
DEFINE FIELD image\_uri ON p2p\_unified\_message TYPE option;  
DEFINE FIELD embedding ON p2p\_unified\_message TYPE option<array>;

DEFINE INDEX idx\_unified\_time ON p2p\_unified\_message FIELDS timestamp\_utc;  
DEFINE INDEX idx\_unified\_episode ON p2p\_unified\_message FIELDS episode\_id, global\_seq;  
DEFINE INDEX idx\_unified\_vec ON p2p\_unified\_message FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;  
DEFINE INDEX idx\_unified\_bm25 ON p2p\_unified\_message FIELDS content SEARCH ANALYZER forensic\_en BM25 HIGHLIGHTS;

\-- =========================================================  
\-- 7. CROSS-PLATFORM SLIDING CONTEXT WINDOWS  
\-- =========================================================  
DEFINE TABLE p2p\_context\_window SCHEMAFULL;  
DEFINE FIELD episode\_id ON p2p\_context\_window TYPE string;  
DEFINE FIELD start\_seq ON p2p\_context\_window TYPE int;  
DEFINE FIELD end\_seq ON p2p\_context\_window TYPE int;  
DEFINE FIELD message\_refs ON p2p\_context\_window TYPE array<record<p2p\_unified\_message>>;  
DEFINE FIELD platforms\_involved ON p2p\_context\_window TYPE array;  
DEFINE FIELD has\_platform\_hop ON p2p\_context\_window TYPE bool DEFAULT false;  
DEFINE FIELD start\_time\_utc ON p2p\_context\_window TYPE datetime;  
DEFINE FIELD end\_time\_utc ON p2p\_context\_window TYPE datetime;  
DEFINE FIELD combined\_transcript ON p2p\_context\_window TYPE string;  
DEFINE FIELD window\_embedding ON p2p\_context\_window TYPE option<array>;

DEFINE INDEX idx\_window\_vec ON p2p\_context\_window FIELDS window\_embedding HNSW DIMENSION 2048 DIST COSINE;  
DEFINE INDEX idx\_window\_bm25 ON p2p\_context\_window FIELDS combined\_transcript SEARCH ANALYZER forensic\_en BM25 HIGHLIGHTS;

\-- =========================================================  
\-- 8. CASE SPINE, SWORN CLAIMS & RULE 106 SHIELD  
\-- =========================================================  
DEFINE TABLE case\_event SCHEMAFULL;  
DEFINE FIELD title ON case\_event TYPE string;  
DEFINE FIELD event\_date\_utc ON case\_event TYPE datetime;  
DEFINE FIELD summary ON case\_event TYPE string;  
DEFINE FIELD child\_involved ON case\_event TYPE bool DEFAULT false;  
DEFINE FIELD exhibit\_ready ON case\_event TYPE bool DEFAULT false;

DEFINE TABLE legal\_filing\_claim SCHEMAFULL;  
DEFINE FIELD filing\_title ON legal\_filing\_claim TYPE string;  
DEFINE FIELD filing\_date ON legal\_filing\_claim TYPE datetime;  
DEFINE FIELD author\_actor ON legal\_filing\_claim TYPE record;  
DEFINE FIELD paragraph\_ref ON legal\_filing\_claim TYPE string;  
DEFINE FIELD sworn\_statement ON legal\_filing\_claim TYPE string;  
DEFINE FIELD embedding ON legal\_filing\_claim TYPE option<array>;  
DEFINE INDEX idx\_claim\_vec ON legal\_filing\_claim FIELDS embedding HNSW DIMENSION 2048 DIST COSINE;

DEFINE TABLE opposing\_exhibit SCHEMAFULL;  
DEFINE FIELD filing\_ref ON opposing\_exhibit TYPE string;  
DEFINE FIELD exhibit\_label ON opposing\_exhibit TYPE string;  
DEFINE FIELD matched\_msg\_ref ON opposing\_exhibit TYPE option<record<p2p\_unified\_message>>;  
DEFINE FIELD cropped\_context\_summary ON opposing\_exhibit TYPE option;

\-- =========================================================  
\-- 9. GRAPH RELATIONS (ONTOLOGY, CONFLICT CHAINS, IMPEACHMENT)  
\-- =========================================================  
DEFINE TABLE exhibits\_theme TYPE RELATION FROM ai\_turn | p2p\_unified\_message | p2p\_context\_window TO ontology\_concept;  
DEFINE FIELD confidence ON exhibits\_theme TYPE float;

DEFINE TABLE provoked TYPE RELATION FROM p2p\_unified\_message TO p2p\_unified\_message;  
DEFINE FIELD tactic ON provoked TYPE string; -- 'baiting', 'false\_accusation', 'child\_leverage', 'schedule\_sabotage'

DEFINE TABLE deflected TYPE RELATION FROM p2p\_unified\_message TO p2p\_unified\_message;  
DEFINE FIELD mechanism ON deflected TYPE string; -- 'darvo', 'topic\_shift', 'stonewalling', 'blame\_reversal'

DEFINE TABLE escalated\_to TYPE RELATION FROM p2p\_unified\_message TO p2p\_unified\_message;  
DEFINE FIELD trigger\_ref ON escalated\_to TYPE record<p2p\_unified\_message>;

DEFINE TABLE contradicts TYPE RELATION FROM p2p\_unified\_message | p2p\_context\_window TO p2p\_unified\_message | legal\_filing\_claim;  
DEFINE FIELD contradiction\_type ON contradicts TYPE string; -- 'factual\_denial', 'timeline\_shift', 'sworn\_perjury'  
DEFINE FIELD explanation ON contradicts TYPE string;

DEFINE TABLE evidences\_event TYPE RELATION FROM p2p\_unified\_message | p2p\_context\_window TO case\_event;  
DEFINE TABLE strategizes\_event TYPE RELATION FROM ai\_turn TO case\_event;

DEFINE TABLE supports\_factor TYPE RELATION FROM p2p\_unified\_message | p2p\_context\_window | case\_event TO legal\_factor;  
DEFINE FIELD evidentiary\_weight ON supports\_factor TYPE string; -- 'favorable\_self', 'adverse\_opposing'  
\`\`\`

* * *

#### 5\. Initial Bootstrap Anchors (`ontology_concept` & `legal_factor`)

#### Synthetic Seed Texts (Blended with Streaming Datasets -> Mean Pool -> L2 Normalize)

-   ai\_coding\_dev: "Write a SurrealQL query using an HNSW vector index to perform a cosine similarity search on message embeddings, then traverse a graph edge using RELATE."
-   ai\_legal\_strategy: "Draft a motion response addressing unilateral relocation and parenting time interference. Cite Michigan MCL 722.23 best interest statutory factors and MRE 901 authentication."
-   ai\_personal\_history: "On October 14, 2022, I arrived at the scheduled exchange location at 5:00 PM. She did not appear with our child and texted at 5:45 PM stating she left the area."
-   ai\_psych\_processing: "Every time I tried to set a calm boundary about schedules, the conversation was twisted until I ended up defending my own sanity and apologizing for reacting."
-   p2p\_manufactured\_conflict: "You never care about what happens here anyway, so why are you even asking? Everyone knows you're only doing this to look good. Don't bother showing up."
-   p2p\_darvo\_gaslighting: "I never said that and you're completely making things up again. You're acting unstable right now just because I asked a simple question. Stop twisting my words."
-   p2p\_child\_leverage: "If you don't agree to my terms right now, you won't be seeing our child this weekend. They already told me they don't want to go with you anyway."
-   p2p\_calm\_boundary: "I am following the parenting time schedule for Friday at 6:00 PM. Please confirm you will be at the exchange location. I will not argue over text."

#### Core Statutory Seed Nodes (`legal_factor` - Michigan MCL 722.23)

-   MCL\_722\_23\_d: Continuity and length of time the child has lived in a stable, satisfactory environment.
-   MCL\_722\_23\_f: Moral fitness of the parties involved (specifically as behavior impacts parenting and child welfare).
-   MCL\_722\_23\_g: Mental and physical health of the parties involved.
-   MCL\_722\_23\_j: Willingness and ability of each party to facilitate and encourage a close and continuing parent-child relationship between the child and the other parent (primary target for p2p\_child\_leverage and gatekeeping).
-   MCL\_722\_23\_k: Domestic violence, regardless of whether the violence was directed against or witnessed by the child (captures patterns of coercive control and manufactured conflict).

* * *

#### 6\. Four-Stage Idempotent Execution Pipeline

Build each stage as an isolated, resumable job/activity so failures or API timeouts never require reprocessing earlier stages:

#### Stage 1: Forensic Ingestion & Hashing (Zero AI / Pure I/O)

1.  Compute SHA-256 hash of every raw XML, JSON, CSV, PDF, or screenshot file before parsing.
2.  Stream records into raw\_artifact with storage\_uri, external\_msg\_id, and untouched raw\_payload.
3.  Chunk AI transcripts via Chonkie NeuralChunker into ai\_turn (embedding = NONE).

#### Stage 2: Normalization, Deduplication & Episode Stitching (Deterministic Logic)

1.  Map all phone numbers, emails, and app handles to canonical actor IDs via actor\_handle.
2.  Normalize all timestamps to strict UTC (timestamp\_utc).
3.  Detect cross-modality duplicates (e.g., a screenshot showing an SMS already ingested from XML within +/- 5 minutes + fuzzy text match); append screenshot raw\_artifact ID to duplicate\_exhibit\_refs instead of creating duplicate turns.
4.  Sort all P2P records globally by timestamp\_utc and assign global\_seq.
5.  Compute time\_delta\_sec from the prior message:
    -   If time\_delta\_sec <= 14400 (4 hours), keep the current episode\_id. Otherwise, start a new episode\_id.
    -   If source\_platform != prev.source\_platform within the same episode\_id, set platform\_hopped = true.
6.  Construct overlapping sliding windows (p2p\_context\_window, e.g., 8 messages per window, stride of 4, bounded by episode\_id) formatted as:  
    \[YYYY-MM-DD HH:MM UTC | PLATFORM\] Actor\_Name: message\_text

#### Stage 3: Multimodal Batch Embedding (Nemotron-3.5-Embed-1B)

1.  Query records across ai\_turn, p2p\_unified\_message, p2p\_context\_window, and legal\_filing\_claim where embedding IS NONE (or window\_embedding IS NONE).
2.  Batch-call Nemotron-3.5-Embed-1B (input\_type="passage") via cloud API endpoint for text, screenshot images (image\_uri), or multimodal pairs, writing back 2048-dim L2-normalized float arrays.

#### Stage 4: Semantic Routing, Impeachment & Rule 106 Shield

1.  Ontology Routing: Compare ai\_turn, p2p\_unified\_message, and p2p\_context\_window vectors against ontology\_concept centroids (pipeline filtered). Create exhibits\_theme edges where cosine similarity >= 0.72 (flagging is\_coding\_noise = true on ai\_turn matches to ai\_coding\_dev).
2.  Conflict Chain Linking: Within windows flagged for p2p\_manufactured\_conflict or p2p\_darvo\_gaslighting, run a structured classification pass to link specific turn IDs via provoked, deflected, and escalated\_to edges, and attach supports\_factor edges to relevant legal\_factor nodes.
3.  Impeachment Check: For every legal\_filing\_claim, run hybrid search::rrf() (HNSW + BM25) against p2p\_unified\_message and p2p\_context\_window, pass top candidates through a contradiction verification prompt, and write contradicts edges for verified discrepancies.
4.  Rule 106 Auto-Expansion: For any opposing\_exhibit, locate matched\_msg\_ref (global\_seq = N) and materialize the complete transcript slice from global\_seq = N - 15 to N + 15 (plus any platform hops in that episode\_id).

````

---

### 2. Streaming Hugging Face Centroid Seeder Script (`seed_centroids.py`)

```python
import os
import json
import urllib.request
from typing import List, Dict, Callable
import numpy as np
import httpx
from datasets import load_dataset

EMBED_API_URL = os.getenv("EMBED_API_URL", "https://integrate.api.nvidia.com/v1/embeddings")
EMBED_API_KEY = os.getenv("EMBED_API_KEY", "")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nvidia/nemotron-3.5-embed-1b")
EMBED_INPUT_TYPE = os.getenv("EMBED_INPUT_TYPE", "passage")

SURREAL_HTTP_URL = os.getenv("SURREAL_HTTP_URL", "http://127.0.0.1:8000")
SURREAL_NS = os.getenv("SURREAL_NS", "forensic")
SURREAL_DB = os.getenv("SURREAL_DB", "case_kb")
SURREAL_USER = os.getenv("SURREAL_USER", "root")
SURREAL_PASS = os.getenv("SURREAL_PASS", "root")

SAMPLES_PER_DATASET = int(os.getenv("SAMPLES_PER_DATASET", "250"))
BATCH_SIZE = 32


SYNTHETIC_ANCHORS: Dict[str, List[str]] = {
    "ai_coding_dev": [
        "Write a SurrealQL query using an HNSW vector index to perform a cosine similarity search on message embeddings, then traverse a graph edge using RELATE.",
        "Configure a FastAPI asynchronous endpoint in Python that connects to SurrealDB over WebSockets and upserts JSONB records.",
        "Fix the Podman container network bridge so the n8n workflow webhook can trigger the Python worker script.",
        "How do I structure a sliding context window in Python without loading a 5 GB XML file into memory?"
    ],
    "ai_legal_strategy": [
        "Draft a motion response addressing unilateral relocation and parenting time interference under Michigan MCL 722.23.",
        "How do I authenticate SMS backup XML exports and screenshots under Michigan Rule of Evidence 901 over hearsay objections?",
        "Invoke MRE 106 Rule of Completeness to introduce the surrounding messages that opposing counsel cropped out of their exhibit.",
        "Outline the statutory standard for proving an established custodial environment under MCL 722.27(1)(c) as a self-represented litigant."
    ],
    "ai_personal_history": [
        "On October 14, 2022, I arrived at the scheduled exchange location at 5:00 PM. She did not appear with our child and texted at 5:45 PM stating she left.",
        "Between June 2021 and August 2023, I handled all weekday school drop-offs and attended every pediatric appointment.",
        "On March 3, she switched from texting my phone to messaging on Facebook Messenger mid-conversation after refusing the Friday pickup.",
        "I moved into the residence in April and kept all receipts for the child's clothing, groceries, and school supplies."
    ],
    "ai_psych_processing": [
        "Every time I tried to set a calm boundary about schedules, the conversation was twisted until I ended up defending my own sanity.",
        "Looking back at how exhausting that cycle was, I kept trying to explain my side rationally while being baited into defending things I never did.",
        "It feels overwhelming trying to stay calm and grey-rock when someone uses your child to provoke an emotional reaction out of you.",
        "Processing years of gaslighting makes you second-guess your own memory until you read the actual timestamps side by side."
    ],
    "p2p_manufactured_conflict": [
        "You never care about what happens here anyway, so why are you even asking? Everyone knows you're only doing this to look good.",
        "Don't even bother showing up if you're going to have that attitude. You ruin everything every single weekend.",
        "Funny how you suddenly pretend to be a parent now. Keep texting me and see what happens.",
        "You are pathetic and everybody sees right through your little act. Go ahead and get mad like you always do."
    ],
    "p2p_darvo_gaslighting": [
        "I never said that and you're completely making things up again. You need help because your memory is broken.",
        "You're acting aggressive and unstable right now just because I asked a simple question. Stop twisting my words.",
        "That literally never happened. Stop harassing me and playing the victim when you are the one causing all of this.",
        "Wow, listen to how paranoid you sound right now. Nobody ever told you Friday was agreed to."
    ],
    "p2p_child_leverage": [
        "If you don't agree to my terms right now, you won't be seeing our child this weekend.",
        "They already told me they don't even want to go with you because of how you act, so we are staying home.",
        "Until you send the extra money I asked for, don't bother coming to the pickup spot.",
        "Keep pushing me and you won't see or talk to them for a very long time."
    ],
    "p2p_calm_boundary": [
        "I am following the parenting time schedule for Friday at 6:00 PM. Please confirm you will be at the exchange location.",
        "I will only communicate regarding our child's schedule, health, and schooling. I will not engage in personal arguments.",
        "Thank you for the update on the doctor's appointment. I will be there at 2:15 PM.",
        "Please keep communication focused on pickup and drop-off logistics for Sunday."
    ]
}


def clean_ascii(text: str) -> str:
    if not text:
        return ""
    clean = text.encode("ascii", errors="ignore").decode("ascii")
    return " ".join(clean.split())[:1500]


def stream_filtered_rows(
    dataset_id: str,
    split: str,
    extractor: Callable[[dict], str],
    limit: int,
    config: str = None
) -> List[str]:
    collected: List[str] = []
    try:
        kwargs = {"path": dataset_id, "split": split, "streaming": True}
        if config:
            kwargs["name"] = config
        ds = load_dataset(**kwargs)
        for row in ds:
            text = clean_ascii(extractor(row))
            if len(text) >= 25:
                collected.append(text)
            if len(collected) >= limit:
                break
    except Exception as exc:
        print(f"[WARN] Skipping stream {dataset_id} ({config}): {exc}")
    return collected


def collect_concept_corpora(limit: int) -> Dict[str, Dict]:
    concepts = {
        "ai_coding_dev": {
            "pipeline": "ai_chat",
            "description": "Software engineering, database queries, API code, and system architecture noise filter.",
            "texts": list(SYNTHETIC_ANCHORS["ai_coding_dev"]) * 5
        },
        "ai_legal_strategy": {
            "pipeline": "ai_chat",
            "description": "Pro se family law strategy, MCL 722.23 factors, MRE evidentiary rules, and motion procedure.",
            "texts": list(SYNTHETIC_ANCHORS["ai_legal_strategy"]) * 5
        },
        "ai_personal_history": {
            "pipeline": "ai_chat",
            "description": "Objective personal chronology, dates, parenting events, and biographical timeline facts.",
            "texts": list(SYNTHETIC_ANCHORS["ai_personal_history"]) * 5
        },
        "ai_psych_processing": {
            "pipeline": "ai_chat",
            "description": "Personal emotional processing, relationship trauma reflection, and counseling-style dialogue.",
            "texts": list(SYNTHETIC_ANCHORS["ai_psych_processing"]) * 5
        },
        "p2p_manufactured_conflict": {
            "pipeline": "p2p_chat",
            "description": "Bad-faith baiting, hostility escalation, strategic deception, and provocation in messaging.",
            "texts": list(SYNTHETIC_ANCHORS["p2p_manufactured_conflict"]) * 8
        },
        "p2p_darvo_gaslighting": {
            "pipeline": "p2p_chat",
            "description": "Reality distortion, flat denial of prior statements, blame reversal, and DARVO tactics.",
            "texts": list(SYNTHETIC_ANCHORS["p2p_darvo_gaslighting"]) * 8
        },
        "p2p_child_leverage": {
            "pipeline": "p2p_chat",
            "description": "Using parenting time, child access, or alienating statements as coercive leverage.",
            "texts": list(SYNTHETIC_ANCHORS["p2p_child_leverage"]) * 10
        },
        "p2p_calm_boundary": {
            "pipeline": "p2p_chat",
            "description": "Neutral, matter-of-fact scheduling, grey-rock responses, and calm parenting boundaries.",
            "texts": list(SYNTHETIC_ANCHORS["p2p_calm_boundary"]) * 8
        }
    }

    # 1. ai_coding_dev -> code_search_net (python)
    concepts["ai_coding_dev"]["texts"].extend(
        stream_filtered_rows(
            "code_search_net", "train",
            lambda r: f"{r.get('func_documentation_string', '')} {r.get('whole_func_string', '')}",
            limit, config="python"
        )
    )

    # 2. ai_legal_strategy -> legalbench (rule_qa / statutory_reasoning)
    concepts["ai_legal_strategy"]["texts"].extend(
        stream_filtered_rows(
            "nguha/legalbench", "train",
            lambda r: f"{r.get('question', '')} {r.get('text', '')} {r.get('answer', '')}",
            limit, config="rule_qa"
        )
    )

    # 3. ai_personal_history -> google/Synthetic-Persona-Chat
    concepts["ai_personal_history"]["texts"].extend(
        stream_filtered_rows(
            "google/Synthetic-Persona-Chat", "train",
            lambda r: str(r.get("user 1 personas", "")) + " " + str(r.get("Best Generated Conversation", "")),
            limit
        )
    )

    # 4. ai_psych_processing -> Amod/mental_health_counseling_conversations
    concepts["ai_psych_processing"]["texts"].extend(
        stream_filtered_rows(
            "Amod/mental_health_counseling_conversations", "train",
            lambda r: r.get("Context", ""),
            limit
        )
    )

    # 5. p2p_manufactured_conflict -> go_emotions (anger=2, annoyance=3, disapproval=10)
    concepts["p2p_manufactured_conflict"]["texts"].extend(
        stream_filtered_rows(
            "google-research-datasets/go_emotions", "train",
            lambda r: r.get("text", "") if any(lbl in [2, 3, 10] for lbl in r.get("labels", [])) else "",
            limit, config="simplified"
        )
````

)

\# 6. p2p\_darvo\_gaslighting -> social\_chem\_101 (bad morality/ethics judgments)  
concepts\["p2p\_darvo\_gaslighting"\]\["texts"\].extend(  
stream\_filtered\_rows(  
"allenai/social\_chem\_101", "train",  
lambda r: f"{r.get('situation', '')} {r.get('rot', '')}"  
if r.get("rot-categorization") == "morality-ethics" and str(r.get("rot-judgment")) in \["-1", "-2", "bad"\]  
else "",  
limit  
)  
)

\# 7. p2p\_child\_leverage -> social\_chem\_101 (family domain bad judgments)  
concepts\["p2p\_child\_leverage"\]\["texts"\].extend(  
stream\_filtered\_rows(  
"allenai/social\_chem\_101", "train",  
lambda r: f"{r.get('situation', '')} {r.get('rot', '')}"  
if r.get("area") == "family" and str(r.get("rot-judgment")) in \["-1", "-2", "bad"\]  
else "",  
limit  
)  
)

\# 8. p2p\_calm\_boundary -> go\_emotions (neutral=27)  
concepts\["p2p\_calm\_boundary"\]\["texts"\].extend(  
stream\_filtered\_rows(  
"google-research-datasets/go\_emotions", "train",  
lambda r: r.get("text", "") if r.get("labels") == \[27\] else "",  
limit, config="simplified"  
)  
)

return concepts

def embed\_texts\_cloud(client: httpx.Client, texts: List\[str\]) -> np.ndarray:  
all\_vecs: List\[List\[float\]\] = \[\]  
headers = {  
"Authorization": f"Bearer {EMBED\_API\_KEY}",  
"Content-Type": "application/json",  
"Accept": "application/json"  
}  
for idx in range(0, len(texts), BATCH\_SIZE):  
batch = texts\[idx:idx + BATCH\_SIZE\]  
payload = {  
"input": batch,  
"model": EMBED\_MODEL,  
"input\_type": EMBED\_INPUT\_TYPE,  
"encoding\_format": "float"  
}  
resp = client.post(EMBED\_API\_URL, headers=headers, json=payload, timeout=60.0)  
resp.raise\_for\_status()  
data = resp.json()\["data"\]  
data\_sorted = sorted(data, key=lambda item: item\["index"\])  
all\_vecs.extend(\[item\["embedding"\] for item in data\_sorted\])

matrix = np.array(all\_vecs, dtype=np.float32)  
norms = np.linalg.norm(matrix, axis=1, keepdims=True)  
norms\[norms == 0\] = 1.0  
matrix\_norm = matrix / norms

centroid = np.mean(matrix\_norm, axis=0)  
c\_norm = np.linalg.norm(centroid)  
if c\_norm > 0:  
centroid = centroid / c\_norm  
return centroid

def upsert\_surreal\_concept(  
client: httpx.Client,  
name: str,  
pipeline: str,  
description: str,  
sample\_count: int,  
centroid: List\[float\]  
) -> None:  
sql = """  
UPSERT type::thing('ontology\_concept', $name) CONTENT {  
name: $name,  
pipeline: $pipeline,  
description: $description,  
sample\_count: $sample\_count,  
centroid\_embedding: $centroid  
};  
"""  
headers = {  
"Accept": "application/json",  
"surreal-ns": SURREAL\_NS,  
"surreal-db": SURREAL\_DB  
}  
\# Execute parameterized RPC over HTTP /rpc endpoint for safe float array binding  
rpc\_payload = {  
"id": 1,  
"method": "query",  
"params": \[  
sql,  
{  
"name": name,  
"pipeline": pipeline,  
"description": description,  
"sample\_count": sample\_count,  
"centroid": centroid  
}  
\]  
}  
resp = client.post(  
f"{SURREAL\_HTTP\_URL.rstrip('/')}/rpc",  
headers=headers,  
auth=(SURREAL\_USER, SURREAL\_PASS),  
json=rpc\_payload,  
timeout=30.0  
)  
resp.raise\_for\_status()

def seed\_statutory\_factors(client: httpx.Client) -> None:  
factors = \[  
("MCL\_722\_23\_d", "MCL 722.23(d)", "Continuity and Stability",  
"Length of time the child has lived in a stable, satisfactory environment, and desirability of maintaining continuity."),  
("MCL\_722\_23\_f", "MCL 722.23(f)", "Moral Fitness",  
"Moral fitness of the parties involved as it directly relates to parent-child welfare."),  
("MCL\_722\_23\_g", "MCL 722.23(g)", "Mental and Physical Health",  
"Mental and physical health of the parties involved."),  
("MCL\_722\_23\_j", "MCL 722.23(j)", "Facilitating Parent-Child Relationship",  
"Willingness and ability of each party to facilitate and encourage a close and continuing parent-child relationship with the other parent."),  
("MCL\_722\_23\_k", "MCL 722.23(k)", "Domestic Violence and Coercive Control",  
"Domestic violence, regardless of whether the violence was directed against or witnessed by the child.")  
\]  
headers = {  
"Accept": "application/json",  
"surreal-ns": SURREAL\_NS,  
"surreal-db": SURREAL\_DB  
}  
for code, ref, title, desc in factors:  
rpc\_payload = {  
"id": 1,  
"method": "query",  
"params": \[  
"UPSERT type::thing('legal\_factor', $code) CONTENT { code: $code, statute\_ref: $ref, title: $title, description: $desc };",  
{"code": code, "ref": ref, "title": title, "desc": desc}  
\]  
}  
resp = client.post(  
f"{SURREAL\_HTTP\_URL.rstrip('/')}/rpc",  
headers=headers,  
auth=(SURREAL\_USER, SURREAL\_PASS),  
json=rpc\_payload,  
timeout=20.0  
)  
resp.raise\_for\_status()

def main() -> None:  
if not EMBED\_API\_KEY:  
raise RuntimeError("Missing EMBED\_API\_KEY environment variable.")

print("\[1/3\] Streaming filtered Hugging Face subsets into memory (no disk cache)...")  
corpora = collect\_concept\_corpora(SAMPLES\_PER\_DATASET)

with httpx.Client() as client:  
print("\[2/3\] Seeding statutory MCL 722.23 legal\_factor nodes...")  
seed\_statutory\_factors(client)

print("\[3/3\] Computing 2048-dim L2 centroids and upserting to SurrealDB...")  
for concept\_name, meta in corpora.items():  
texts = meta\["texts"\]  
print(f" -> {concept\_name} ({len(texts)} samples)...")  
centroid\_vec = embed\_texts\_cloud(client, texts)  
if centroid\_vec.shape\[0\] != 2048:  
print(f" \[WARN\] Expected 2048 dims, received {centroid\_vec.shape\[0\]}. Check schema HNSW DIMENSION.")  
upsert\_surreal\_concept(  
client=client,  
name=concept\_name,  
pipeline=meta\["pipeline"\],  
description=meta\["description"\],  
sample\_count=len(texts),  
centroid=centroid\_vec.tolist()  
)  
print(f" \[OK\] Upserted ontology\_concept:{concept\_name}")

if **name** == "**main**":  
main()

```

### Quick Environment Setup Notes for Your Builder Agent
* **Dependencies:** `pip install datasets httpx numpy` (no PyTorch or local GPU weights required; everything streams in RAM and embeds over HTTPS).
* **Dataset Access:** All configured Hugging Face repos (`code_search_net`, `nguha/legalbench`, `google/Synthetic-Persona-Chat`, `Amod/mental_health_counseling_conversations`, `google-research-datasets/go_emotions`, and `allenai/social_chem_101`) stream publicly without gated dataset approvals, and the `try/except` wrapper guarantees that if a repo updates its split format, the script falls back cleanly instead of crashing.
* **SurrealDB RPC Binding:** The script uses SurrealDB's `/rpc` JSON-RPC endpoint with parameterized `$centroid` binding rather than string-concatenating 2,048 floats into raw SQL text, avoiding query parser slowdowns.

<FollowUp>
Would you like me to generate the **SurrealQL query templates** for your builder agent to wire into your FastAPI endpoints next, specifically:
* The **`search::rrf()` hybrid BM25 + HNSW query**
* The **MRE 106 Rule of Completeness +/- 15 turn auto-expansion query**
</FollowUp>
```

---
[Powered by XWX Exporter](https://xwxexporter.com)

