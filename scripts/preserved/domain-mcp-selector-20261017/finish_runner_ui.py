"""Separate full human tool selection from domain-package selection in the existing runner.
Inputs: isolated static UI and compose source. Outputs: a domain filter, marketplace tab and short-route labels.
Effects: source changes only; does not deploy or alter existing authentication.
"""
from pathlib import Path
R=Path(__file__).parent/'modules/tool-runner'
p=R/'static/app.js';s=p.read_text(encoding='utf-8')
s=s.replace("'memsearch','octopoda','docstore'","'memsearch','docstore'")
s=s.replace('const groupOf = tool => groups.find','const groupOf = tool => tool._domain || groups.find')
s=s.replace('(!group||groupOf(t)===group)','(!group||(t._domains||[groupOf(t)]).includes(group))')
s=s.replace("new Option('All services','')","new Option('All domains','')")
s=s.replace('new Set(tools.map(groupOf))','new Set(tools.flatMap(t=>t._domains||[groupOf(t)]))')
s=s.replace("}renderList();\n  }catch", "}renderList();const missing=(result.coverage||[]).filter(x=>x.state==='unavailable');if(missing.length)error('Unavailable domains: '+missing.map(x=>x.domain).join(', ')+'. Available tools remain selectable.');\n  }catch")
p.write_text(s,encoding='utf-8')
p=R/'static/connections.js';s=p.read_text(encoding='utf-8')
s=s.replace("import {api} from './app.js';", "async function api(path,data){let headers={};if(data){const me=await fetch('api/session').then(r=>r.json());headers={'Content-Type':'application/json','X-CSRF-Token':me.csrf};}const r=await fetch('api/'+path,{method:data?'POST':'GET',headers,body:data?JSON.stringify(data):undefined});const value=await r.json();if(!r.ok)throw new Error(value.error||'Sign in to manage domain packages.');return value;}")
p.write_text(s,encoding='utf-8')
p=R/'static/index.html';s=p.read_text(encoding='utf-8')
s=s.replace('data-pr-theme="light"','data-pr-theme="dark"')
s=s.replace('</head>','<link rel="stylesheet" href="static/connections.css"><script type="module" src="static/connections.js"></script></head>')
s=s.replace('All services','All domains').replace('>Service</label>','>Domain</label>')
s=s.replace('Search your connected services, fill in the inputs, and run.','All tools and Think processes are listed here. Filter or select directly; no agent discovery steps required.')
p.write_text(s,encoding='utf-8')
p=R/'compose.yaml';s=p.read_text(encoding='utf-8')
old='Host(`mcp.mitechconsult.com`) && PathPrefix(`/runner`)'
new='Host(`mcp.mitechconsult.com`) && (PathPrefix(`/runner`) || Path(`/mcp`) || PathRegexp(`^/(n8n|docstore|storage|platform|think|search|admin)/mcp$`) || PathRegexp(`^/.well-known/oauth-protected-resource/(mcp|(n8n|docstore|storage|platform|think|search|admin)/mcp)$`))'
if old not in s:raise RuntimeError('Runner routing label differs; no compose edit made.')
p.write_text(s.replace(old,new),encoding='utf-8')
print('Full human catalog, independent package marketplace, dark theme and scoped URL routes wired in source.')
