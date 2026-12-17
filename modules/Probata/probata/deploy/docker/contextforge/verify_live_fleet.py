"""Live read-only MCP acceptance. Provide a private JSON object on stdin.

routes maps server names to trusted operator-selected HTTPS endpoints.
token is the existing gateway credential. owners maps private server names
to their own audience-bound access tokens. No result bodies are printed.
The exit status includes missing owner tests and unavailable catalogs.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def require(condition, label):
    if not condition:
        raise ValueError(label)


def session(url, token):
    endpoint = urlsplit(url)
    require(endpoint.scheme == 'https' and endpoint.path.endswith('/mcp')
            and not endpoint.username and not endpoint.fragment and not endpoint.query, 'endpoint')
    client = build_opener(NoRedirect())
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}

    def rpc(method, **params):
        request = dict(jsonrpc='2.0', method=method, params=params)
        if not method.startswith('notifications/'):
            request['id'] = 1
        data = json.dumps(request).encode()
        with client.open(Request(url, data, headers), timeout=30) as response:
            if 'Mcp-Session-Id' in response.headers:
                headers['Mcp-Session-Id'] = response.headers['Mcp-Session-Id']
            if 'id' not in request:
                return
            if response.headers.get_content_type() == 'text/event-stream':
                for line in response:
                    if line.startswith(b'data:'):
                        message = json.loads(line[5:])
                        if message.get('id') == request['id']:
                            break
                else:
                    raise ValueError('no reply')
            else:
                message = json.load(response)
            require('result' in message, method)
            return message['result']

    try:
        rpc('tools/list')
    except HTTPError as error:
        require(error.code == 401, 'anonymous challenge')
    else:
        raise ValueError('anonymous access')
    if not token:
        raise ValueError('owner session required')
    headers['Authorization'] = 'Bearer ' + token
    reply = rpc('initialize', protocolVersion='2025-11-25', capabilities={},
                clientInfo={'name': 'PropriaReleaseCheck', 'version': '1'})
    headers['Mcp-Protocol-Version'] = reply['protocolVersion']
    rpc('notifications/initialized')
    return rpc


QUERY = {'query': 'RETURN [session::ns(),session::db()];'}
OPERATIONS = {
    'agent-workers': ('propria-remote-codex-codex-health', {}),
    'contextforge': ('contextforge-workspace-execute', {'code': 'cf.connections()', 'view': True}),
    'coolify-write': ('coolify-write-list-servers', {}),
    'court-filing-system': ('court-filing-system-search-forms', {'query': 'MC 01'}),
    'dev-docs': ('contextforge-docs-mcp-search', {'query': 'OAuth', 'limit': 2}),
    'docstore': ('docstore-capabilities', {}),
    'propria-surreal-db': ('surreal-workspace-execute', {
        'code': 'db.query(query="RETURN [session::ns(),session::db()];")', 'target': 'analysis', 'view': True}),
    'search': ('docstore-search', {'query': 'ContextForge', 'domain': 'infra', 'limit': 2}),
    'surreal-agent-memory': ('surreal-agent-memory-recall', {'query': 'ContextForge', 'k': 1}),
    'surreal-cloud-db': ('surreal-cloud-db-query', QUERY),
    'surrealdb': ('docs-query', QUERY),
    'custom-runtime': ('runtime-time-get-current-time', {'timezone': 'America/New_York'}),
    'drive-triage': ('drive-triage-list-accounts', {}),
    'file-toolkit': ('file-toolkit-repair-catalog', {}),
    'people-discovery': ('discovery_open', {}),
    'seafile-pro': ('seafile-pro-seafile-instance', {'operation': 'status'}),
    'think': ('think-private-upstream-graph-list', {}),
    'holdings-personal': ('holdings-personal-search', {'query': 'ContextForge', 'limit': 1}),
}
for route in ('storage-read', 'storage-write', 'holdings-read', 'holdings-write'):
    OPERATIONS[route] = ('holdings-filestash-ls', {'path': '/'})


def check(name, url, token):
    result = {'server': name, 'passed': [], 'failed': []}

    def call(tool, arguments):
        response = rpc('tools/call', name=tool, arguments=arguments)
        require(not response.get('isError') and
                (response.get('content') or response.get('structuredContent')), tool)
        result['passed'].append(tool)
        return response

    try:
        rpc = session(url, token)
        tools = rpc('tools/list')['tools']
        result['tools'] = len(tools)
        tool, args = OPERATIONS[name]
        require(any(t['name'] == tool for t in tools), 'missing ' + tool)
        reply = call(tool, args)
        if name == 'seafile-pro':
            body = reply.get('structuredContent')
            if not body:
                text = reply['content'][0]['text']
                try:
                    body = json.loads(text)
                except json.JSONDecodeError:
                    body = {key: value.strip().lower() == 'true' for key, _, value in
                            (line.partition(':') for line in text.splitlines())}
            require(body.get('authenticated') and body.get('connected'), 'Seafile account')
        if name == 'propria-surreal-db':
            require(reply['structuredContent']['result']['value'] == ['analysis', 'main'], 'database scope')
        for item in tools:
            uri = item.get('_meta', {}).get('ui', {}).get('resourceUri')
            if uri and uri not in result['passed']:
                parts = rpc('resources/read', uri=uri)['contents']
                require(any('mcp-app' in p.get('mimeType', '') and p.get('text') for p in parts), 'app')
                result['passed'].append(uri)
        if name == 'people-discovery':
            call('discovery_sources', {})
            call('discovery_watch_status', {})
        if tool == 'holdings-filestash-ls':
            for path in ('/Desktop share/', '/Probata exchange/', '/Google Drive salem85/',
                         '/Google Drive salemnet/', '/Google Drive salemnma/'):
                try:
                    files = call(tool, {'path': path})['structuredContent']['files']
                    result.setdefault('counts', {})[path] = len(files)
                    if not files:
                        result['failed'].append('empty listing requires verification ' + path)
                except (ValueError, KeyError, HTTPError):
                    result['failed'].append('listing ' + path)
            if name.startswith('holdings-'):
                call('holdings-search', {'query': 'ContextForge', 'mode': 'name', 'limit': 1})
    except Exception as exc:
        result['failed'].append(str(exc) if type(exc) is ValueError else type(exc).__name__)
    print(json.dumps(result), flush=True)
    return not result['failed']


def main():
    config = json.load(sys.stdin)
    routes = config['routes']
    owners = config.get('owners', {})
    require(bool(routes), 'no routes supplied')
    require(not routes.keys() - OPERATIONS.keys(), 'unknown route name')
    with ThreadPoolExecutor(3) as pool:
        runs = [pool.submit(check, name, url, owners.get(name) if name in
                            ('think', 'holdings-personal', 'seafile-pro') else config['token'])
                for name, url in routes.items()]
        return 0 if all(job.result() for job in runs) else 1


if __name__ == '__main__':
    sys.exit(main())
