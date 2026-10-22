"""Add configured domain routing to the isolated runner while preserving OAuth and CSRF.
Inputs: existing app.py; outputs: narrowly patched app.py. No live deployment or configuration changes.
"""
from pathlib import Path
p=Path(__file__).parent/'modules/tool-runner/app.py'
s=p.read_text(encoding='utf-8')
patches=[
('async def rpc(client, headers, method, params=None, notification=False):','async def rpc(client, headers, method, params=None, notification=False, endpoint=None):'),
("client.stream('POST', MCP_URL, headers=headers, json=message)","client.stream('POST', endpoint or MCP_URL, headers=headers, json=message)"),
('async def mcp(value, method, params=None):','async def mcp(value, method, params=None, endpoint=None):'),
("'clientInfo': {'name': 'propria-tool-runner', 'version': '1.0.0'}})","'clientInfo': {'name': 'propria-tool-runner', 'version': '0.2.0'}}, endpoint=endpoint)"),
("await rpc(client, headers, 'notifications/initialized', notification=True)","await rpc(client, headers, 'notifications/initialized', notification=True, endpoint=endpoint)"),
('return await rpc(client, headers, method, params)','return await rpc(client, headers, method, params, endpoint=endpoint)'),
("await rpc(client, headers, 'tools/list', {'cursor': cursor} if cursor else {})","await rpc(client, headers, 'tools/list', {'cursor': cursor} if cursor else {}, endpoint=endpoint)"),
("result = await mcp(value, 'tools/call', {'name': name, 'arguments': arguments})","if tool.get('_domain'):\n            import domains\n            result = await domains.invoke(value, tool['_domain'], name, arguments, confirmed=payload.get('confirmed', False))\n        else:\n            result = await mcp(value, 'tools/call', {'name': name, 'arguments': arguments})")]
for old,new in patches:
    if old not in s:raise RuntimeError('Source differs; refused patch at '+old[:80])
    s=s.replace(old,new)
s+='\n# Extend this same authenticated service; no duplicate application or identity.\nimport sys\nimport domains\ndomains.install(sys.modules[__name__])\n'
p.write_text(s,encoding='utf-8')
print('Runner domain routing patched; original OAuth, CSRF, and duplicate submission guards retained.')
