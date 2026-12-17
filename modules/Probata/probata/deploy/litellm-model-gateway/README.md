# LiteLLM on Hetzner

The active [Coolify application](../../../../../compose.litellm-hetzner.yaml) runs on Hetzner. Its private network name is `litellm`. ContextForge uses `http://litellm:4000/v1` on the shared Docker network. The mounted startup script supplies the baseline settings. Back up that protected file and the live database through their owning services. The tracked `config.json` is a historical snapshot and cannot be applied as the current deployment.

## Manage models

Use the live LiteLLM administration API to add or update database routes. Reference upstream credentials with `os.environ/NAME`. Use the provider's actual model ID as the public name. Keep aliases used by existing callers. Probe the intended operation before making a model selectable. Model changes do not need a redeploy.

The ContextForge virtual key scopes model access. Use the [provider editor](../docker/contextforge-web-ui/README.md#connect-a-provider) for its connections. Keep the master key out of application settings and browser forms.

## Select a model

Open [Providers](https://contextforge-ui.int.mitechconsult.com/app/llm/providers) to see the defaults and expand the specialist lists. In [Model testing](https://contextforge-ui.int.mitechconsult.com/app/llm/models?provider=LiteLLM), select LiteLLM for free OpenRouter chat or Nvidia for NIM chat. Both use the private proxy. Choose a model, enter a public question and click **Test model**. Verify the reply and usage.

Applications can read the ContextForge chat list at `GET /v1/llmchat/gateway/models` and send the selected ID as `model` to `POST /v1/chat/completions`. Keep the returned `model` with the result. Use an explicit ID such as `nvidia/nemotron-3.5-lightning-30b-a3b` for attribution. The free default is `nvidia/nemotron-3.5-lightning:free`. Choosing `openrouter/free` returns that router ID and obscures the underlying model. A `latest` name can also change over time.

The ContextForge key permits free OpenRouter chat selections and the approved decision catalog. Choose a free decision first. Paid decisions require explicit model selection. There is no automatic promotion to a paid decision. Four compatibility names remain available to existing callers outside the picker. Other LiteLLM clients have separate permissions.

## Call a specialist

Use a server-side client authorized for the operation. Send a bearer token to the private LiteLLM origin `http://litellm:4000` inside the shared network. The portal lists these routes for reference. Its prompt tester sends chat requests only.

| Operation | POST path | Request and result |
| --- | --- | --- |
| Decision | `/v1/systemone` | Send the model, state and named questions. Read the probability at `answers.correct.noul` for the example below. |
| Embedding | `/v1/embeddings` | Send `model` and a string array in `input`. Use `input_type: "query"` for an NVIDIA query. Read `data[].embedding`. Match the index's embedding model and dimensions. |
| Reranking | `/v1/rerank` | Send `model`, `query` and a `documents` array. Use each result's `index` to recover the original passage. Omit `top_n` on the tested NVIDIA routes. Limit the ranked results in the caller. |
| Parsing | `/specialists/nvidia/nemotron-3.5-parse/parse` | Send multipart form data with a PNG or JPEG in `document` and optional JSON in `options`. The path selects the parser. Preserve the original file and keep the returned text as a derivative. |

This decision request worked with both the NVIDIA ID below and `langchain/raven-1:free`. Raven requires question instructions.

```json
{
  "model": "nvidia/nemotron-3.5-decision-8b:free",
  "state": [
    {"role": "user", "content": "What is the capital of Michigan? Answer with only the city name."},
    {"role": "assistant", "content": "Lansing"}
  ],
  "questions": {
    "correct": {
      "type": "noul",
      "instructions": "Verify the assistant response against the user request.",
      "criteria": {
        "true": "Does the assistant give the correct capital city of Michigan?",
        "false": "The city is incorrect."
      }
    }
  }
}
```

## Maintain access

On a catalog refresh, check the upstream ID, price tier and intended operation with a public input. Reconcile the LiteLLM key's model list with the enabled ContextForge chat rows and the LiteLLM provider's `config.specialist_routes` groups. An upstream listing alone does not prove a route can run. Keep failing routes out of chat selection and retain shared routes used by other clients. Check the signed-in tester and read back the API response after changes.

The parser also needs a LiteLLM pass-through entry. The installed 1.111.1 native model relay dropped the multipart file. Configure the exact path above as authenticated POST only with subpaths disabled, targeting `https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-parse/parse`. Set upstream Authorization to `Bearer os.environ/NVIDIA_NIM_API_KEY` and Accept to `application/json`. Include that path in the authorized key's `metadata.allowed_passthrough_routes`. Verify a public page parses and anonymous access returns 401. The model export below excludes pass-through settings, key permissions and portal records.

## Export database routes

Supply `LITELLM_BASE_URL` and `LITELLM_MASTER_KEY` from the protected environment on the trusted server. Run `python sync_from_live.py`, review the route-only changes to `db_models.json`, then run `python sync_from_live.py --check`. The snapshot includes database routes only. The export substitutes environment references for upstream credentials. The live routing database and runtime settings remain authoritative.
