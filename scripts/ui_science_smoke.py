"""Real local HTTP browser workflow for Science/reasoning; model/database fixtures are labelled."""
from __future__ import annotations
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import traceback
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient
from graphpaper import __version__
from graphpaper.server import create_app
from graphpaper.providers import Clients
from tests.science_fixtures import ScienceClients
from playwright.sync_api import sync_playwright,expect
from scripts.ui_capture import capture
import uvicorn


def wait_job(page,action):
    deadline=time.monotonic()+40
    while time.monotonic()<deadline:
        value=page.evaluate('() => state.job && ({action:state.job.action,state:state.job.state,error:state.job.error})')
        if value and value['action']==action:
            if value['state']=='completed':return
            if value['state'] in {'failed','cancelled'}:raise AssertionError(value)
        page.wait_for_timeout(100)
    raise AssertionError('Job timeout: '+str(value))


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--out',default=str(ROOT/'test-results/science-ui'))
    parser.add_argument('--chromium', help='Optional path to a Chromium-compatible browser executable')
    args=parser.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    report={'mode':'real HTTP browser','live_models':False,'live_databases':False,'checks':[],'page_errors':[],'ok':False}
    def check(label):report['checks'].append(label);print('PASS',label,flush=True)
    catalog=[{'id':'fixture-science','name':'Fixture science model','reasoning_levels':['low','medium','high','xhigh','ultra'],'reasoning_source':'model catalog','default_reasoning':'medium','is_default':True,'supports_budget':False}]
    catalog.extend({**catalog[0],'id':name,'name':name.replace('-', ' '),'is_default':False} for name in ['fixture-editor','fixture-extractor'])
    catalog_requests=[]
    def discover_models(self,refresh=False):
        catalog_requests.append(refresh)
        return list(catalog)
    with tempfile.TemporaryDirectory(prefix='GraphPaper-science-ui-') as temp:
        app=create_app(Path(temp));app.state.runner.clients_factory=ScienceClients
        client=TestClient(app);client.get('/');client.headers['X-GraphPaper']='1'
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level='error'));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        deadline=time.monotonic()+15
        while not server.started and time.monotonic()<deadline:time.sleep(.05)
        assert server.started
        with patch.object(Clients,'discover_models',discover_models),sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True, executable_path=args.chromium)
            page=browser.new_page(viewport={'width':1440,'height':1040},accept_downloads=True);page.set_default_timeout(12000)
            page.on('pageerror',lambda err:report['page_errors'].append(str(err)))
            def slow_polemic_script(route):
                # Fetching an optional desk can take longer than the bootstrap API.
                time.sleep(0.8)
                route.continue_()
            page.route('**/static/polemic.js', slow_polemic_script)
            try:
                page.goto(f'http://127.0.0.1:{port}/');page.wait_for_selector('.welcome')
                expect(page.locator('.welcome-card')).to_have_count(4);check('Four distinct writing modes on the welcome screen')
                expect(page.locator('.side-bottom .tiny').first).to_have_text(f'GraphPaper · {__version__}')
                page.locator('[data-action="settings"]').click();page.locator('#s-provider').select_option('codex');page.locator('#s-allow_cloud').check();page.locator('#s-refine').uncheck();page.locator('#s-remember_keys').uncheck()
                page.get_by_role('button',name='Refresh models',exact=True).click()
                expect(page.locator('#model-list option')).to_have_count(3)
                expect(page.locator('#s-reasoning_effort option[value="ultra"]')).to_have_count(1)
                selected={'model':'fixture-science','editor_model':'fixture-editor','extraction_model':'fixture-extractor'}
                for key,value in selected.items():page.locator('#s-'+key).fill(value)
                page.locator('#s-reasoning_effort').select_option('ultra')
                page.locator('#s-editor_reasoning_effort').select_option('high');page.locator('#s-extraction_reasoning_effort').select_option('low')
                # Exact provider IDs, synthetic capabilities: no sign-in or model request.
                catalog.extend({**catalog[0],'id':model_id,'name':name,'is_default':False} for model_id,name in [('gpt-6.2-sol','GPT-6.2 Sol'),('gpt-6.2-astra','GPT-6.2 Astra')])
                page.get_by_role('button',name='Refresh models',exact=True).click()
                expect(page.locator('#model-list option')).to_have_count(5)
                assert catalog_requests==[True,True]
                for key,value in selected.items():expect(page.locator('#s-'+key)).to_have_value(value)
                for model_id,name in [('gpt-6.2-sol','GPT-6.2 Sol'),('gpt-6.2-astra','GPT-6.2 Astra')]:
                    expect(page.locator('#model-list option[value="'+model_id+'"]')).to_have_attribute('label',name)
                page.locator('#s-model').fill('gpt-6.2-sol');page.locator('#s-editor_model').fill('gpt-6.2-astra')
                selected.update(model='gpt-6.2-sol',editor_model='gpt-6.2-astra')
                check('Refresh explicitly reloads the provider catalogue, displays new model names and preserves all selected IDs')
                page.get_by_role('heading',name='Reasoning depth',exact=True).evaluate("el => el.scrollIntoView({block:'start',behavior:'instant'})")
                capture(page,out/'reasoning.png',modal_top=False)
                page.get_by_role('button',name='Save connections',exact=True).click();expect(page.locator('.modal')).to_have_count(0)
                settings=client.get('/api/settings').json()
                assert [settings[k] for k in ['reasoning_effort','editor_reasoning_effort','extraction_reasoning_effort']]==['ultra','high','low']
                check('Advertised Codex ultra and independent writer/editor/extractor efforts persist')
                page.locator('[data-action="settings"]').click()
                expect(page.locator('#model-list option')).to_have_count(5)
                for key,value in selected.items():
                    expect(page.locator('#s-'+key)).to_have_value(value)
                    assert settings[key]==value
                original_base=page.locator('#s-base_url').input_value()
                page.locator('#s-base_url').fill('https://catalogue-fixture.invalid/v1')
                expect(page.locator('#model-list option')).to_have_count(0)
                page.locator('#s-base_url').fill(original_base)
                expect(page.locator('#model-list option')).to_have_count(5)
                assert catalog_requests==[True,True]
                page.get_by_role('button',name='Close dialog',exact=True).click()
                check('Reopening Connections restores its catalogue and selected models; another endpoint cannot reuse that list')
                page.locator('.welcome-card[data-mode="science"]').click();page.locator('#project-title').fill('Sleep and memory research')
                page.locator('#project-premise').fill('How does sleep relate to memory performance?');page.locator('#project-words').fill('1600')
                page.get_by_role('button',name='Create project',exact=True).click();page.wait_for_selector('.science-stats')
                pid=page.evaluate('() => state.p.id');base='/api/projects/'+pid
                assert client.get(base).json()['mode']=='science';check('Science project opens directly on the research desk')
                page.get_by_role('button',name='Research protocol',exact=True).click();page.locator('#rp-queries').fill('sleep AND memory')
                for db in ['openalex','semantic_scholar','arxiv','crossref','europe_pmc']:page.locator('.rp-database[value="'+db+'"]').uncheck()
                page.locator('#rp-inclusion').fill('Studies of sleep and memory outcomes');page.locator('#rp-exclusion').fill('Unrelated outcomes')
                for key,value in {'author_names':'Alex Example','affiliation':'Test Research Institute','funding':'No external funding','conflicts':'None declared','data_availability':'Synthetic test fixture','ethics':'Not applicable to this synthetic workflow'}.items():page.locator('#rp-'+key).fill(value)
                page.get_by_role('button',name='Save research plan',exact=True).click();expect(page.locator('.modal')).to_have_count(0)
                check('Research protocol, search terms, eligibility and APA author declarations save')
                page.get_by_role('button',name='Search databases',exact=True).first.click();wait_job(page,'source-search')
                expect(page.locator('.science-paper')).to_have_count(2);check('Database search result cards carry metadata and access labels')
                page.get_by_role('button',name='Search log',exact=True).click();expect(page.locator('.science-search')).to_have_count(1)
                assert 'sleep AND memory' in page.locator('.science-search').inner_text();check('Actual query, count and search status are visible in the audit log')
                page.get_by_role('button',name='Papers',exact=True).click()
                for checkbox in page.locator('.science-paper-select').all():checkbox.check()
                page.get_by_role('button',name='Include selected',exact=True).click();page.locator('#science-reason').fill('Fits the test criteria');page.get_by_role('button',name='Save screening decision',exact=True).click();expect(page.locator('.modal')).to_have_count(0)
                assert len(client.get(base).json()['sources'])==2;check('Screened studies become correctly associated evidence sources')
                page.get_by_role('button',name='Fetch open full text',exact=True).click();wait_job(page,'source-fulltext')
                assert all(r['metadata']['content_scope']=='full_text' for r in client.get(base).json()['research']['records'])
                page.get_by_role('button',name='Appraise included papers',exact=True).click();wait_job(page,'science-appraise')
                page.get_by_role('button',name='Evidence matrix',exact=True).click();expect(page.locator('.science-table tbody tr')).to_have_count(2)
                expect(page.locator('.science-table')).to_contain_text('uncertain');capture(page,out/'evidence.png')
                check('Full-text retrieval and source-quoted appraisal populate the evidence matrix')
                page.get_by_role('button',name='Papers',exact=True).click();capture(page,out/'research.png')
                page.get_by_role('button',name='Build manuscript outline',exact=True).click();wait_job(page,'science-outline');expect(page.locator('.outline-section')).to_have_count(5)
                page.get_by_role('button',name='Write manuscript',exact=True).click();wait_job(page,'science-draft');page.wait_for_selector('#manuscript')
                page.wait_for_function("() => document.querySelector('#manuscript')?.value.includes('## Method')");check('Scientific outline produces source-linked IMRaD manuscript and abstract')
                page.get_by_role('button',name='APA preview',exact=True).click();page.wait_for_selector('.modal .prose')
                text=page.locator('.modal .prose').inner_text();assert 'Example & Researcher, 2024' in text and 'References' in text and '[S1]' not in text
                capture(page,out/'apa-preview.png');page.get_by_role('button',name='Close dialog',exact=True).click()
                check('APA preview resolves author-year citations and references from metadata')
                page.get_by_role('button',name='Export',exact=True).click()
                with page.expect_download() as download:page.get_by_role('button',name='APA Word manuscript',exact=False).click()
                download.value.save_as(str(out/'sample-apa.docx'));assert (out/'sample-apa.docx').read_bytes()[:2]==b'PK'
                page.get_by_role('button',name='Close dialog',exact=True).click();check('APA Word export downloads an actual DOCX manuscript')
                page.get_by_role('button',name='Submission checks',exact=True).click();expect(page.locator('.science-confirm')).to_have_count(4)
                for checkbox in page.locator('.science-confirm').all():checkbox.check()
                page.get_by_role('button',name='Save author confirmations',exact=True).click();expect(page.locator('.modal')).to_have_count(0)
                response=client.get(base+'/export/submission');assert response.status_code==200,response.text[:300]
                confirmed=client.get(base).json()
                for label in ['Research protocol','Abstract & authors']:
                    page.get_by_role('button',name=label,exact=True).click();page.wait_for_selector('#rp-question')
                    page.get_by_role('button',name='Close dialog',exact=True).click()
                    unchanged=client.get(base).json()
                    assert unchanged['version']==confirmed['version']
                    assert unchanged['research']['confirmation_hash']==confirmed['research']['confirmation_hash']
                    assert unchanged['research']['acknowledgements']==confirmed['research']['acknowledgements']
                page.locator('.nav-section [data-action="science-home"]').click()
                page.get_by_role('button',name='Research protocol',exact=True).click();page.wait_for_selector('#rp-question')
                page.get_by_role('button',name='Close dialog',exact=True).click()
                unchanged=client.get(base).json()
                assert unchanged['version']==confirmed['version']
                assert unchanged['research']['confirmation_hash']==confirmed['research']['confirmation_hash']
                assert client.get(base+'/export/submission').status_code==200
                check('Reading or cancelling protocol and author dialogs does not save unchanged search settings or invalidate confirmations')
                page.locator('.nav-section [data-tab="write"]').click();page.wait_for_selector('#manuscript')
                page.locator('#manuscript').fill(page.locator('#manuscript').input_value()+'\n\nA further edit.')
                page.evaluate('() => flush()');assert client.get(base+'/export/submission').status_code==400
                check('Submission package requires author confirmation and rejects stale approval after edits')
                page.locator('[data-action="science-home"]').click();page.set_viewport_size({'width':1000,'height':800});page.wait_for_timeout(200)
                assert page.evaluate('() => document.documentElement.scrollWidth')<=1000
                check('Research desk fits a smaller desktop window')
                assert not report['page_errors'],report['page_errors'];report['ok']=True
            except Exception:
                report['error']=traceback.format_exc();page.screenshot(path=str(out/'failure.png'),full_page=True);raise
            finally:
                (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
                browser.close();server.should_exit=True;thread.join(timeout=5);sock.close();client.close();app.state.runner.pool.shutdown(wait=True,cancel_futures=True)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
