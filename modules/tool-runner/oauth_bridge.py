"""Provide automatic MCP client onboarding while retaining Authentik sign-in.

Inputs: public endpoint map, existing upstream credentials and persistent keys.
Outputs: standards-based OAuth routes and validated upstream bearer tokens.
Effects: encrypted client/authorization state only; no gateway or case mutations.
"""
import base64
import hashlib
import json
from pathlib import Path

from cryptography.fernet import Fernet
from fastmcp.server.auth import OAuthProxy
from fastmcp.server.auth.providers.jwt import JWTVerifier
from key_value.aio.stores.filetree import FileTreeStore
from key_value.aio._utils.sanitization import HybridSanitizationStrategy
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper
from mcp.server.auth.provider import AuthorizeError
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.routing import Mount, Route


class ResourceOAuthProxy(OAuthProxy):
    """Isolate resource consent and bind dynamic clients to registered callbacks.

    Inputs and outputs: maintained OAuthProxy protocol objects. Effects: only the
    callback policy and consent cookie namespace differ from the pinned library.
    """

    def _cookie_name(self, base_name):
        """Namespace secure consent cookies by resource without changing their flags."""
        suffix = hashlib.sha256(str(self.base_url).encode()).hexdigest()[:12]
        return super()._cookie_name(base_name)+'_'+suffix

    async def get_client(self, client_id):
        """Resolve DCR or CIMD metadata and require DCR's registered redirect URIs.

        Inputs: public client identifier. Output: validated library client object.
        Effects: encrypted registry reads or maintained CIMD fetch/validation.
        """
        client = await super().get_client(client_id)
        if client and not client.cimd_document:
            client = client.model_copy(update={'allowed_redirect_uri_patterns': []})
        return client

    async def authorize(self, client, params):
        """Reject mismatched resource requests using the SDK's supported error type.

        Inputs: resolved client and authorization parameters. Output: consent URL.
        Effects: delegates valid requests to the maintained PKCE/consent flow.
        """
        resource = getattr(params, 'resource', None)
        if resource and str(resource).rstrip('/') != str(self._resource_url).rstrip('/'):
            raise AuthorizeError(error='invalid_request',
                                 error_description='Resource does not match this MCP endpoint.')
        return await super().authorize(client, params)


class GatewayOAuth:
    """Bind each selectable MCP resource to its own validated OAuth audience.

    Inputs: one shared Authentik client and endpoint paths. Outputs: route mounts.
    Effects: persistent encrypted OAuth state, isolated by resource; no tool calls.
    """

    def __init__(self, origin, upstream_issuer, client_id, client_secret,
                 signing_key, encryption_key, state_dir, resources, resource_origins=None):
        """Build maintained OAuth proxies with DCR, CIMD, PKCE and consent enabled.

        Inputs: configuration and keys. Outputs: a resource-specific provider map.
        Effects: opens encrypted state directories; requires both durable keys.
        """
        if not client_id or not client_secret or len(signing_key) < 32:
            raise ValueError('OAuth bridge requires upstream credentials and a durable signing key.')
        Fernet(encryption_key.encode())  # Fail closed on an invalid persistent key.
        self.origin = origin.rstrip('/')
        self.providers = {}
        self.routes = []
        verifier = JWTVerifier(jwks_uri=upstream_issuer.rstrip('/')+'/jwks/',
                               issuer=upstream_issuer.rstrip('/')+'/',
                               audience=client_id, required_scopes=['openid'])
        auth_base = upstream_issuer.split('/application/o/')[0]
        for domain, path in resources.items():
            issuer = self.issuer(domain)
            storage = FernetEncryptionWrapper(
                key_value=FileTreeStore(data_directory=Path(state_dir)/domain,
                    key_sanitization_strategy=HybridSanitizationStrategy(max_length=96,
                        allowed_characters='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-')),
                fernet=Fernet(encryption_key.encode()))
            provider = ResourceOAuthProxy(
                upstream_authorization_endpoint=auth_base+'/application/o/authorize/',
                upstream_token_endpoint=auth_base+'/application/o/token/',
                upstream_revocation_endpoint=auth_base+'/application/o/revoke/',
                upstream_client_id=client_id, upstream_client_secret=client_secret,
                token_endpoint_auth_method='client_secret_post',
                token_verifier=verifier, base_url=issuer, issuer_url=issuer,
                resource_base_url=(resource_origins or {}).get(domain, self.origin), redirect_path='/callback',
                valid_scopes=['openid','profile','email','offline_access'],
                forward_pkce=True, forward_resource=False,
                client_storage=storage, jwt_signing_key=signing_key,
                require_authorization_consent=True, enable_cimd=True)
            routes = provider.get_routes(mcp_path=path)
            self.providers[domain] = provider
            self.routes.append(Mount('/oauth/'+domain, app=Starlette(routes=routes)))
            # RFC 8414 inserts well-known before the issuer path component.
            metadata = next(r for r in routes
                            if r.path == '/.well-known/oauth-authorization-server')
            self.routes.append(Route('/.well-known/oauth-authorization-server/oauth/'+domain,
                                     endpoint=metadata.endpoint, methods=metadata.methods))

    def issuer(self, domain):
        """Return the public issuer for a known resource; no network or writes."""
        return self.origin+'/oauth/'+domain

    async def upstream_token(self, domain, token):
        """Validate bridge tokens and recover the same user's upstream access token.

        Inputs: selected domain and bearer. Output: Authentik or native gateway token.
        Effects: validates upstream JWT and reads encrypted mappings; may refresh it.
        Native ContextForge credentials continue to its own authority for validation.
        """
        try:
            payload = token.split('.')[1]
            claims = json.loads(base64.urlsafe_b64decode(payload+'='*(-len(payload)%4)))
            issuer = claims.get('iss', '') if isinstance(claims, dict) else ''
        except (IndexError, ValueError, TypeError):
            issuer = ''
        if isinstance(issuer, str) and issuer.startswith(self.origin+'/oauth/'):
            if issuer.rstrip('/') != self.issuer(domain):
                raise HTTPException(401, 'This OAuth token belongs to a different MCP resource.')
            verified = await self.providers[domain].load_access_token(token)
            if verified is None:
                raise HTTPException(401, 'OAuth token is invalid or expired. Reconnect this resource.')
            return verified.token
        return token
