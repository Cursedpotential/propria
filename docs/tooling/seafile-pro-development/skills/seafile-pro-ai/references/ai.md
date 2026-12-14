# Seafile AI and LiteLLM

Seafile AI adds summaries, file and image tags, image OCR, translation and SeaDoc writing assistance. The Seafile 13 Pro Docker flow uses the metadata server, Redis and the Seafile AI extension. The AI service calls your existing LiteLLM gateway over its OpenAI-compatible API. SeaSearch continues providing search and indexing.

## Seafile 13.0.32

1. Verify Redis and the metadata server using the [search runbook](../../seafile-pro-search/references/search.md). In the target library, enable extended properties if needed for the AI metadata fields.
2. Download [seafile-ai.yml for 13.0](https://manual.seafile.com/13.0/repo/docker/seafile-ai.yml), add it to `COMPOSE_FILE`, and use the Docker configuration below. Substitute the existing gateway base URL and model alias. The example assumes your gateway uses `/v1`.

   ```dotenv
   CACHE_PROVIDER=redis
   ENABLE_SEAFILE_AI=true
   SEAFILE_AI_LLM_TYPE=other
   SEAFILE_AI_LLM_URL=http://<litellm-host>:<port>/v1
   SEAFILE_AI_LLM_KEY=<litellm-key>
   SEAFILE_AI_LLM_MODEL=<existing-multimodal-alias>
   ```

3. Check that the selected alias accepts an OpenAI-compatible chat request from the deployment network. Use an existing NVIDIA/Nemotron route if the actual model supports the requested inputs. For image tags and OCR, use an existing image-capable alias if the preferred route is text-only. Compare enabled routes through LiteLLM rather than configuring several provider keys in Seafile.
4. Apply the Compose change and check the AI container and Seafile event logs. For a separate AI host, follow the vendor's `SEAFILE_AI_SERVER_URL` and matching service/JWT settings. For 13.0 the optional face-embedding component has its own CPU or GPU template and depends on the selected image/runtime. It is separate from document embeddings.
5. Confirm a document summary, an image OCR result with a known phrase, image tagging, and SeaDoc assistance or translation when enabled. Verify the model route in LiteLLM usage. If calls fail, distinguish service reachability, bad gateway key, unknown model alias, and unsupported image input. Configure usage credits through the existing Seafile role settings when needed.

## 14.0 upgrade track

Use 14.0's own Compose fragment and store model configuration in `$SEAFILE_VOLUME/seafile/conf/seafile_ai_config.yaml`. Under `LLM_MODELS`, the vendor supports a model with `type: other`, gateway `url`, `key`, `model`, `label`, and `default: true`. `AI_UTILS_TIER` is available for per-feature model selection when needed. Keep one default model for a simple setup. Align the model config on the Seahub and AI hosts if split. Check the AI chat and vector-search feature availability against the actual installed image. To enable vector search, have working SeaSearch configured for keyword search and vector indexes, set `EMBEDDING_MODEL` with dimensions matching the gateway model output, and enable AI chat and search in the library alongside extended properties. Observe async summary/index generation. Verify with one exact keyword and one paraphrase. The 14.0 changelog records removal of face recognition.

- [Seafile AI 13.0](https://manual.seafile.com/13.0/extension/seafile-ai/)
- [Seafile AI 14.0](https://manual.seafile.com/14.0/extension/seafile-ai/)
- [Pro changelog](https://plus.seafile.com/wiki/publish/seafile-wiki/v5D5/)
- [LiteLLM gateway](https://docs.litellm.ai/docs/)
