"""Inspect only native-result shape and error flags after a real read; never print credentials or source bodies."""
import asyncio,importlib.util,json
from pathlib import Path
import httpx
spec=importlib.util.spec_from_file_location('catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
async def main():
    async with httpx.AsyncClient(timeout=60) as client:
        response=await client.post('https://mcp.mitechconsult.com/n8n/mcp',headers={'Authorization':'Bearer '+c.cf_token()},json={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'read','arguments':{'name':'n8n-search-workflows','arguments':{'limit':1}}}})
    root=response.json();findings=[]
    def visit(value,path,depth=0):
        if depth>7:return
        if isinstance(value,dict):
            findings.append({'path':path,'keys':list(value),'error':value.get('isError',value.get('is_error'))})
            for key,item in value.items():
                if isinstance(item,(dict,list)):visit(item,path+'.'+key,depth+1)
                elif key=='text' and isinstance(item,str):
                    try:visit(json.loads(item),path+'.decoded_text',depth+1)
                    except ValueError:findings.append({'path':path+'.text','characters':len(item),'looks_error':any(s in item.lower() for s in ['unauthorized','error','not found'])})
        elif isinstance(value,list):
            findings.append({'path':path,'count':len(value)})
            for i,item in enumerate(value[:1]):visit(item,path+'['+str(i)+']',depth+1)
    visit(root,'rpc')
    print(json.dumps({'http':response.status_code,'shape':findings}))
asyncio.run(main())
