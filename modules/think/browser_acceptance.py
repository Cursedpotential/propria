from playwright.sync_api import sync_playwright
import json, tempfile
from pathlib import Path
from store import ThinkRouter, as_json

def test():
    methods = json.loads(Path("skills/think/methods.json").read_text())
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        store = ThinkRouter(Path(tmp) / "ui.skv", None)
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width":1280, "height":820})
        page.set_default_timeout(6500)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        def respond(msg):
            method, args = msg.get("method"),msg.get("params",{})
            if method=="ui/initialize":
                return {"protocolVersion":args["protocolVersion"],"hostInfo":{"name":"Think test","version":"1.0"},"hostCapabilities":{"serverTools":{}},"hostContext":{"theme":"dark","displayMode":"inline"}}
            if method!="tools/call": return {}
            op = args["name"].replace("think-private-upstream-", "").replace("-","_")
            inputs=args["arguments"]
            if op=="think_methods":
                data={"methods":[m for m in methods if inputs.get("query")=="all" or m.get("group")=="core"]}
            else:
                if op=="graph_list":inputs["storage"]="run"
                try: data=store.dispatch(op,inputs)
                except Exception as ex:
                    errors.append(op+": "+str(ex))
                    return {"isError":True,"content":[{"type":"text","text":str(ex)}]}
            return {"structuredContent":json.loads(json.dumps(data,default=as_json)), "content":[]}
        page.expose_function("respond", respond)
        page.set_content("""<style>body{margin:0}iframe{width:100vw;height:100vh;border:0}</style>
        <script>addEventListener('message',async e=>{let m=e.data;if(m.jsonrpc==='2.0' && m.id!==undefined && m.method){let result=await respond(m);e.source.postMessage({jsonrpc:'2.0',id:m.id,result},'*')}})</script><iframe></iframe>""")
        page.locator("iframe").evaluate("(f,html)=>f.srcdoc=html",Path("ui/dist/index.html").read_text())
        frame=page.frames[1]
        btn=lambda name:frame.get_by_role("button",name=name,exact=True)
        try:
            btn("Methods").click()
            frame.get_by_text("30 results",exact=True).wait_for()
            page.set_viewport_size({"width":390,"height":780})
            assert frame.evaluate("document.documentElement.scrollWidth <= innerWidth"), "mobile overflow"
            btn("Workflows").click()
            frame.get_by_text("6 results",exact=True).wait_for()
            frame.get_by_role("searchbox",name="Search methods").fill("monte carlo")
            frame.locator(".method-list button").first.click()
            meth=frame.locator('select[name="method"]')
            assert meth.input_value()=="monte-carlo-simulation"
            btn("Cancel").click()
            page.set_viewport_size({"width":1280,"height":820})
            btn("+ New reasoning run").click()
            assert meth.locator("option").count()==30 and meth.input_value()=="graph-thinking"
            frame.locator('input[name=title]').fill("Which processing schedule?")
            frame.locator('textarea[name=text]').fill("Check costs at fixed and variable load.")
            btn("Start run").click()
            frame.locator(".comparison").wait_for()
            def step(kind,title,body,option=None,source=None):
                btn("+ Record step").click()
                frame.locator(".graph-editor select").first.select_option(kind)
                if option is not None:
                    frame.locator('select[name=parent]').select_option(index=option)
                frame.locator("input[name=title]").fill(title)
                frame.locator("textarea[name=text]").fill(body)
                if source: frame.locator('input[name=source]').fill(source)
                btn("Save step").click()
                frame.locator(".graph-editor").wait_for(state="detached")
            step("branch","Fixed plan","Flat $10")
            step("branch","Usage based","One dollar per request")
            for name,base,changed in [("Fixed","$10 for 8 calls","$10 for 12 calls"),("Usage","$8 for 8 calls","$12 for 12 calls")]:
                step("action",name+" cost","Calculate price",1)
                step("observation",name+" amount",base,1,"Hypothetical / eight requests")
                step("critique",name+" under load",changed,1)
            step("merge","Compare","Fixed wins above 10, usage below 10.")
            step("conclusion","At twelve requests","Choose fixed when volume reaches twelve.")
            btn("Refresh").click()
            frame.locator(".comparison .finding").wait_for()
            for term in ("$10 for 8 calls","$12 for 12 calls","Choose fixed when volume reaches twelve."):
                assert term in frame.locator(".comparison").inner_text(),term
            print("PASS core, workflow, search, mobile width, new run, option reviews, comparison and reopened finding",flush=True)
            assert not errors,errors
        except Exception:
            print("UI diagnostics", errors, frame.locator("body").inner_text()[-1200:],flush=True)
            raise
        finally:browser.close()

if __name__ == "__main__": test()
