# LiteLLM on Hetzner

The active [Coolify application](../../../../../compose.litellm-hetzner.yaml) runs on Hetzner. Its private network name is `litellm`. ContextForge uses `http://litellm:4000/v1` on the shared Docker network. The mounted startup script supplies the baseline settings. Back up that protected file and the live database through their owning services. The tracked `config.json` is a historical snapshot and cannot be applied as the current deployment.

## Manage models

Use the live LiteLLM administration API to add or update database routes. Reference upstream credentials with `os.environ/NAME`. Use the provider's actual model ID as the public name. Keep aliases used by existing callers. Probe the intended operation before making a model selectable. Model changes do not need a redeploy.

The ContextForge virtual key scopes model access. Use the [provider editor](../docker/contextforge-web-ui/README.md#connect-a-provider) for its connections. Keep the master key out of application settings and browser forms.

## Export database routes

Supply `LITELLM_BASE_URL` and `LITELLM_MASTER_KEY` from the protected environment on the trusted server. Run `python sync_from_live.py`, review the route-only changes to `db_models.json`, then run `python sync_from_live.py --check`. The snapshot includes database routes only. The export substitutes environment references for upstream credentials. The live routing database and runtime settings remain authoritative.
