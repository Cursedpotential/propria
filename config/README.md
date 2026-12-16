# Propria configuration

Use Coolify’s Shared Variables pages to see and edit the authoritative values for the Propria project. [shared-variables.json](shared-variables.json) is the existing Git template for recoverable non-secret shared values. It lists secret names while Coolify holds their values.

## Find a variable and its consumers

Run from the repository root in the existing devbox with the trusted Hetzner Coolify connection. Use the `hetzner` CLI context or the already configured `COOLIFY_URL` and `COOLIFY_TOKEN`. The template selects the Propria project and its `production` environment.

```bash
COOLIFY_CONTEXT=hetzner python3 scripts/coolify_shared_vars.py inventory --name PLATFORM_API_URL
COOLIFY_CONTEXT=hetzner python3 scripts/coolify_shared_vars.py inventory
```

The report includes shared keys, application and service variables, and standalone database variables returned by Coolify for this environment. It prints names, resource UUIDs, shared references, and production/preview and runtime/build-time markers. A resource binding with a `same_name_shared` scope is a candidate for review. Compare its intended behavior before linking it, since local values can be intentional. A reference with `defined: false` has no matching key in the reported scope. Server references are checked against the resource’s primary server. Entries in `template_only` still exist in Git and are absent from the live corresponding scope.

The inventory reads Coolify's saved environment variables. Compose literals, code defaults, mounted configuration files, and the values already running in deployed containers require inspection at their source. The report omits raw values, resolved values and comments.

## Change a shared value

For an ordinary project setting, find the exact variable and consumers in the inventory. Edit that entry in [shared-variables.json](shared-variables.json), then preview and apply only that entry. These commands require a token that can read the configuration and, for import, update the selected scope.

```bash
COOLIFY_CONTEXT=hetzner python3 scripts/coolify_shared_vars.py plan --only project.PLATFORM_API_URL
COOLIFY_CONTEXT=hetzner python3 scripts/coolify_shared_vars.py import --only project.PLATFORM_API_URL
```

`plan` reads the live setting and reports whether the import would create or update it. `import --only` writes the selected definition. To update a secret or a server-scoped definition, use its Coolify Shared Variables page. To connect an application or service to an existing definition, select that resource's Environment Variables page and set the intended key to the corresponding reference, such as `{{project.PLATFORM_API_URL}}`. Preserve its production or preview and build or runtime settings. Use the narrowest scope that covers its consumers.

After saving, rerun the inventory to check the references. Coolify applies the value to a workload when its configuration is rendered for a redeploy or restart. Verify the affected workload through the operation that uses the value. [Coolify Shared Variables](https://coolify.io/docs/core/team/shared-variables)
