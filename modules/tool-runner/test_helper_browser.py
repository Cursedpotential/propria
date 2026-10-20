"""Exercise the real helper browser against isolated native-tool fixtures, never production data.

Inputs: locally running serve_fixture ASGI app. Outputs: assertions and optional
screenshots. Effects: marked fixture memory and local-byte reads only. The cold
agent audit is separate; this deterministic browser check is not an agent verdict.
"""
import hashlib,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE=os.getenv('HELPER_BROWSER_BASE','http://127.0.0.1:8848')
def run():
    """Verify manual discovery, schema forms, exact writes, copy receipts and client-side hashing."""
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,executable_path=os.getenv('CHROMIUM_PATH') or p.chromium.executable_path)
        context=browser.new_context(extra_http_headers={'Authorization':'Bearer fixture-owner'},viewport={'width':1440,'height':1100})
        page=context.new_page();errors=[];page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.goto(BASE+'/runner/helper');page.wait_for_function("document.querySelector('#coverage').textContent.includes('complete inventory')")
        assert page.locator('#operation-list button').count()==7
        assert page.locator('#operation-list button small').first.inner_text()
        page.get_by_role('button',name='Create a memory',exact=True).click()
        page.locator('[name="payload.kind"]').select_option(label='observation')
        claim='Marked browser acceptance note verifies the manual helper input form.'
        for name,value in [('payload.claim',claim),('payload.evidence','Synthetic browser acceptance test'),('payload.agent','Deterministic UI test')]:page.locator('[name="'+name+'"]').fill(value)
        page.locator('#run').click();assert 'confirm' in page.locator('#error').inner_text().lower()
        page.locator('#confirm').check();page.locator('#run').click()
        page.wait_for_function("document.querySelector('#stages').textContent.includes('verified')")
        memory=json.loads(page.locator('#result').inner_text());assert memory['verification']['readback']=='verified'
        assert page.locator('[name="payload.claim"]').input_value()==claim
        page.get_by_role('button',name='Find a local copy',exact=True).click()
        page.locator('[name="filename"]').fill('sample-note.md');page.locator('[name="device"]').select_option('fixture-device');page.locator('#run').click()
        page.wait_for_function("document.querySelector('#result').textContent.includes('candidates')")
        found=json.loads(page.locator('#result').inner_text());path=found['candidates'][0]['path']
        page.get_by_role('button',name='Verify a copy',exact=True).click()
        page.locator('[name="path"]').fill(path);page.locator('[name="device"]').select_option('fixture-device');page.locator('[name="hash_bytes"]').select_option('true');page.locator('#run').click()
        page.wait_for_function("document.querySelector('#result').textContent.includes('sha256')")
        copied=json.loads(page.locator('#result').inner_text());assert copied['readable'] and copied['sha256']==hashlib.sha256(b'copy verification fixture\n').hexdigest()
        assert not page.locator('#copy-path').is_disabled()
        page.locator('#browser-file').set_input_files({'name':'selected.txt','mimeType':'text/plain','buffer':b'local selected bytes'})
        page.wait_for_function("document.querySelector('#browser-result').textContent.includes('selected_bytes_readable')")
        receipt=json.loads(page.locator('#browser-result').inner_text());assert receipt['uploaded'] is False and receipt['full_path'] is None
        assert receipt['sha256']==hashlib.sha256(b'local selected bytes').hexdigest()
        page.get_by_role('button',name='Create a memory',exact=True).click()
        assert page.locator('[name="payload.claim"]').input_value()==claim,'Unsubmitted edits/drafts must survive changing tools'
        if os.getenv('HELPER_SCREENSHOT'):page.screenshot(path=os.environ['HELPER_SCREENSHOT'],full_page=True)
        assert not errors,errors
        print(json.dumps({'browser_checks':'passed','listed_choices':7,'source':'synthetic fixture','memory_readback':True,'real_file_sha256':True,'browser_file_not_uploaded':True,'draft_preserved':True,'page_errors':errors}))
        context.close();browser.close()
if __name__=='__main__':run()
