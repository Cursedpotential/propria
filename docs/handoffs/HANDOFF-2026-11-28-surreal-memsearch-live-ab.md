# Handoff — live Surreal Memory and MemSearch A/B

## DEAD

Surreal Cloud Agent Memory remains outside this comparison.

## PIVOTED

The live comparison used public, versioned infrastructure facts. Automatic approval review rejected sending the first proposed internal facts and internal links to the hosted embedding provider. The three already-created Surreal records from that first draft were removed and the scope read back empty.

## RULINGS

Compare the existing self-hosted Surreal Memory and MemSearch through ContextForge with identical factual inputs, corrections and questions. Report the actual returned records with their sources.

## UNCOMMITTED

The run made no application or deployment source changes. The active Surreal trial scope contained zero records after cleanup. Cleanup removed exactly five public facts, two test supersession edges and four associated test decision rows. MemSearch read back zero chunks for the five exact trial sources. The devbox trial files were removed.

## BLOCKED ON OWNER

The NVIDIA embedding credential should be rotated. In the initial public-facts retry, the writer omitted the production embedding base URL. Its SDK defaulted to the OpenAI endpoint and the request returned 401. The request used the NVIDIA credential. The corrected run pinned the deployed NVIDIA endpoint. No credential value is in this record.

## Method

- Both existing ContextForge routes received the same three baseline facts, followed by the same two corrections. Surreal used its native `remember` and `supersede_memory`. The source metadata and actual supersession edges were read back. MemSearch used the pinned production journal writer and marked the original two chunks superseded in their text before indexing the two replacements. Exact index readback returned one chunk per source.
- Each comparison used top three results. Surreal called native `fn::recall` with a dedicated scope and no query vector, exercising its deployed lexical and active-status behavior. MemSearch used the production semantic search with a source filter isolating the same trial files. MemSearch’s normal `recall` was also run without a source filter. Its last column lists only the known trial hits in returned order.
- All three baseline prompts ranked the matching original or stable entry first in both scoped systems. The eight prompts below were issued again or added after the corrections. Exact source URLs matched all captured trial hits.
- Result scoring is retrieval of the sourced record. No model-generated answers were graded. The five entries and eight prompts are a small functional comparison.

## Facts and sources

- **Nov 2024 transport, superseded**. The MCP HTTP transport in the November 2024 specification used one SSE endpoint for receiving messages and a separate HTTP POST endpoint for sending them. [Public source](https://modelcontextprotocol.io/specification/2024-11-05/basic/transports#http-with-sse)
- **Mar 2025 transport**. The MCP HTTP transport in the March 2025 specification uses Streamable HTTP with one endpoint path for both POST and GET. [Public source](https://modelcontextprotocol.io/specification/2025-03-26/basic/transports#streamable-http)
- **Mar 2025 OAuth, superseded**. MCP OAuth discovery in the March 2025 specification derived the authorization base URL from the MCP server origin and used its well-known OAuth authorization server metadata path. [Public source](https://modelcontextprotocol.io/specification/2025-03-26/basic/authorization#authorization-base-url)
- **Jun 2025 OAuth**. MCP OAuth discovery in the June 2025 specification requires Protected Resource Metadata to tell clients where to find the authorization server. [Public source](https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization#authorization-server-location)
- **SurrealDB Basic auth scope**. SurrealDB Basic authentication scope uses Surreal-Auth-NS and Surreal-Auth-DB to locate the database user. Surreal-NS and Surreal-DB select the namespace and database for the request. [Public source](https://surrealdb.com/docs/reference/protocols/http-protocol#authentication)

## Exact prompts and observed ranks

- **`transport-short`**. MCP HTTP transport endpoint
- **`transport-long`**. If I am updating an integration for the March 2025 MCP specification, do I still need two separate URLs for messages coming in and going out, or can I use one path for both methods?
- **`oauth-short`**. MCP OAuth discovery authorization server
- **`oauth-long`**. When connecting to an MCP endpoint under the June 2025 rules, how does a client learn where to start sign-in if the identity service runs somewhere else?
- **`scope-short`**. SurrealDB Basic authentication scope
- **`scope-long`**. If I sign in to SurrealDB as a database user with a username and password, which request headers identify where the user is defined and which headers select the database to query?
- **`transport-history`**. How did the November 2024 MCP HTTP transport direct messages, and what changed when Streamable HTTP arrived in March 2025?
- **`oauth-history`**. How did an MCP client find the OAuth authorization server in March 2025, and what changed with Protected Resource Metadata in June 2025?

| Prompt | Surreal scoped recall | MemSearch scoped search | MemSearch normal recall, trial hits |
|---|---|---|---|
| transport-short | #1 Mar 2025 transport | #1 Mar 2025 transport → #2 Nov 2024 transport, superseded → #3 SurrealDB Basic auth scope | Mar 2025 transport → Nov 2024 transport, superseded → Mar 2025 OAuth, superseded |
| transport-long | No result | #1 Mar 2025 transport → #2 Mar 2025 OAuth, superseded → #3 Nov 2024 transport, superseded | Mar 2025 transport → Mar 2025 OAuth, superseded → Nov 2024 transport, superseded |
| oauth-short | #1 Jun 2025 OAuth | #1 Mar 2025 OAuth, superseded → #2 Jun 2025 OAuth → #3 Mar 2025 transport | Mar 2025 OAuth, superseded → Jun 2025 OAuth |
| oauth-long | No result | #1 Jun 2025 OAuth → #2 Mar 2025 transport → #3 Mar 2025 OAuth, superseded | Jun 2025 OAuth |
| scope-short | #1 SurrealDB Basic auth scope | #1 SurrealDB Basic auth scope → #2 Jun 2025 OAuth → #3 Mar 2025 OAuth, superseded | SurrealDB Basic auth scope |
| scope-long | No result | #1 SurrealDB Basic auth scope → #2 Jun 2025 OAuth → #3 Mar 2025 OAuth, superseded | SurrealDB Basic auth scope |
| transport-history | No result | #1 Nov 2024 transport, superseded → #2 Mar 2025 transport → #3 Mar 2025 OAuth, superseded | Nov 2024 transport, superseded → Mar 2025 transport |
| oauth-history | No result | #1 Jun 2025 OAuth → #2 Mar 2025 OAuth, superseded → #3 Mar 2025 transport | Jun 2025 OAuth → Mar 2025 OAuth, superseded → Mar 2025 transport |

## Observed behavior

- Surreal returned the active or stable record first for all three short prompts. It returned zero hits on the three longer paraphrases and the two historical prompts. The two superseded records and their links existed in the database and were verified separately through `mem-query`.
- MemSearch source-scoped search returned the relevant active or stable record within the top three for all six current-fact prompts, with five ranked first. The short OAuth prompt ranked the superseded March entry above the June correction even with an explicit status note. The longer questions put the relevant current or stable fact first in all three cases.
- MemSearch returned both versions for the two history prompts. The same relevant fact and correction behavior was visible in its unfiltered recall. That stronger paraphrase coverage came with a need to interpret the source’s supersession status.

Engram continuation `conv_xr2xK_2VbYKk5NzjNUZyn`. [Surreal ContextForge route](https://mcp.mitechconsult.com/surrealdb/mcp) · [MemSearch ContextForge route](https://mcp.mitechconsult.com/memsearch/mcp)
