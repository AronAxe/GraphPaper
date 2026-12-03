"""Real browser coverage of shared source discovery; all papers and providers are fixtures.

No scholarly service or writing model is contacted. The application, persistence,
HTTP routes, source import, shared desk, and optional System One harness are real.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
import uvicorn

from graphpaper.models import Settings
from graphpaper.science_models import ResearchAuthor, ScholarlyMeta
from graphpaper.scholarly import record, stamp
from graphpaper.server import create_app
from scripts.ui_capture import capture
from tests.conftest import ScriptedClients


class DiscoveryScholar:
    calls: list[dict] = []

    def __init__(self, *_args, **_kwargs):
        pass

    def search(self, database, query, plan):
        self.calls.append({'database': database, 'query': query, 'plan': plan.model_dump()})
        if database == 'openalex' and 'Smart coverage' not in query:
            raise ValueError('OpenAlex fixture: anonymous allowance exceeded; retry later or connect an optional free key.')
        unique = hashlib.sha256(query.encode()).hexdigest()[:10]
        items = [
            ('abstract', 'Synthetic discovery fixture: memory and sleep',
             'This synthetic abstract tests source discovery. Its uncertain memory result is not an actual scientific finding.'),
            ('metadata', 'Synthetic discovery fixture: bibliography only', ''),
        ]
        if 'New topic' in query:
            items = [('abstract', 'Synthetic discovery fixture: a different topic',
                      'This is a new synthetic record for testing that earlier searches remain separate.')]
        rows = []
        for suffix, title, abstract in items:
            meta = ScholarlyMeta(
                title=title, authors=[ResearchAuthor(family='Example', given='Alex')],
                year=2025, journal='Synthetic fixture journal',
                doi=f'10.9999/discovery-{unique}-{suffix}',
                url=f'https://example.org/discovery-fixture/{unique}/{suffix}',
                metadata_sources=[database], retrieved_at=stamp(),
                content_scope='abstract' if abstract else 'metadata', open_access=True,
                keywords=['synthetic fixture', 'memory'],
            )
            rows.append(record(meta, abstract))
        return rows, {'database': database, 'query': query, 'requested_query': query,
                      'total_hits': len(rows), 'retrieved': len(rows), 'limit': plan.per_database,
                      'truncated': False, 'searched_at': stamp(), 'status': 'ok', 'error': ''}

    def fulltext(self, paper):
        return ('Synthetic full text for a browser test. No actual experiment is described.\n\n'
                + paper.abstract, 'https://example.org/discovery-fixture/fulltext', False)


class DiscoveryClients(ScriptedClients):
    scholarly_factory = DiscoveryScholar
    writer_calls = 0
    allow_planner = False

    def complete(self, _system, user, **_kwargs):
        type(self).writer_calls += 1
        if self.allow_planner and json.loads(user).get('task', '').startswith('Propose a reproducible'):
            self._record('extraction')
            return {'queries': ['memory consolidation', 'sleep recall'],
                    'database_queries': {'pubmed': 'memory[Title/Abstract] AND sleep[Title/Abstract]'},
                    'rationale': 'Synthetic query-planning fixture: compare complementary memory terminology.'}
        raise AssertionError('Source search and smart ranking must not invoke a writing model.')

    def decide(self, state, questions):
        answers = super().decide(state, questions)
        for key in answers or {}:
            if 'leading' in key and answers[key]['type'] == 'noul':
                answers[key]['noul'] = .1
        return answers


def wait_job(page, action):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        value = page.evaluate('() => state.job && ({action:state.job.action,state:state.job.state,error:state.job.error})')
        if value and value['action'] == action:
            if value['state'] == 'completed':
                # poll() reloads the project immediately after receiving job completion.
                page.wait_for_function("() => state.job?.state === 'completed' && document.querySelector('#discovery-form [data-action=\"run-source-search\"]')?.disabled === false")
                return
            if value['state'] in {'failed', 'cancelled'}:
                raise AssertionError(value)
        page.wait_for_timeout(100)
    raise AssertionError('Source job timed out: ' + str(value))


def select_databases(page, names):
    for key in ['openalex', 'pubmed', 'semantic_scholar', 'arxiv', 'crossref', 'europe_pmc']:
        page.locator('.discovery-database[value="' + key + '"]').set_checked(key in names)


def open_desk(page):
    page.locator('.nav-section [data-action="science-home"]').click()
    page.wait_for_selector('#discovery-form')


def create_project(page, mode, title):
    page.get_by_role('button', name='New project', exact=True).click()
    page.locator('#project-mode').select_option(mode)
    page.locator('#project-title').fill(title)
    page.locator('#project-premise').fill('Keep this original writing brief unchanged by source searches.')
    page.get_by_role('button', name='Create project', exact=True).click()
    expect(page.locator('.modal')).to_have_count(0)
    page.wait_for_function('(mode) => state.p?.mode === mode', arg=mode)
    return page.evaluate('() => state.p.id')


def capture_discovery(page, path):
    # Use the actual compact default view; screenshots are never edited afterward.
    for ident in ['discovery-filters', 'discovery-query-details']:
        details = page.locator('#' + ident)
        if details.get_attribute('open') is not None:
            details.locator('summary').first.click()
    page.locator('.sidebar').evaluate('el => {el.scrollTop=0;}')
    capture(page, path)


def run_checks(page, client, out, check, base_url):
    page.goto(base_url)
    page.wait_for_selector('.welcome')
    pid = create_project(page, 'nonfiction', 'Sources for a nonfiction article')
    expect(page.locator('.discovery-entry')).to_contain_text('Need sources?')
    assert page.locator('.project-list').bounding_box()['height'] >= 52
    page.locator('.discovery-entry [data-action="science-home"]').click()
    expect(page.locator('#discovery-question')).to_be_visible()
    expect(page.locator('.discovery-database')).to_have_count(6)
    assert page.evaluate('() => state.settings.model') == ''
    check('Find sources is visible beside manual uploads and opens a six-database search desk')

    page.locator('#discovery-question').fill('Sleep and memory discovery')
    select_databases(page, {'pubmed', 'crossref', 'openalex'})
    page.locator('#discovery-filters summary').first.click()
    page.locator('#discovery-per_database').fill('5')
    page.locator('#discovery-year_from').fill('2020')
    page.locator('#discovery-open_access_only').check()
    page.evaluate('() => render()')
    expect(page.locator('#discovery-question')).to_have_value('Sleep and memory discovery')
    expect(page.locator('#discovery-year_from')).to_have_value('2020')
    expect(page.locator('#discovery-open_access_only')).to_be_checked()
    check('Topic, selected providers, dates and access filters survive rendering')

    page.get_by_role('button', name='Search databases', exact=True).click()
    wait_job(page, 'source-search')
    expect(page.locator('.science-paper')).to_have_count(2)
    expect(page.locator('.discovery-run')).to_contain_text('partial')
    expect(page.locator('.discovery-failures')).to_contain_text('OpenAlex fixture')
    project = client.get('/api/projects/' + pid).json()
    assert project['brief']['direction'] == 'Keep this original writing brief unchanged by source searches.'
    assert not project['sources']
    assert page.evaluate('() => state.job.usage.calls') == 0
    assert DiscoveryClients.writer_calls == 0
    check('Basic search needs no AI connection, deduplicates papers, preserves the brief and reports provider failure')

    paper = page.locator('.science-paper').filter(has=page.get_by_role('heading', name='Synthetic discovery fixture: memory and sleep', exact=True))
    paper.get_by_role('button', name='Inspect paper', exact=True).click()
    expect(page.locator('.modal .source-text')).to_contain_text('synthetic abstract')
    page.locator('.modal').get_by_role('button', name='Add to sources', exact=True).click()
    expect(page.locator('.modal')).to_have_count(0)
    expect(paper).to_contain_text('Added as S1')
    project = client.get('/api/projects/' + pid).json()
    assert len(project['sources']) == 1
    assert project['sources'][0]['scholarly']['doi'].startswith('10.9999/discovery-')
    assert project['sources'][0]['text'].startswith('This synthetic abstract')
    paper.get_by_role('button', name='Read imported text', exact=True).click()
    expect(page.locator('.modal .source-text')).to_contain_text('synthetic abstract')
    page.get_by_role('button', name='Close dialog', exact=True).click()
    check('Inspect and Add imports the actual abstract and reference metadata directly, with an S1 source link')

    metadata = page.locator('.science-paper').filter(has=page.get_by_role('heading', name='Synthetic discovery fixture: bibliography only', exact=True))
    expect(metadata).to_contain_text('metadata only')
    metadata.get_by_role('button', name='Add to sources', exact=True).click()
    expect(metadata).to_contain_text('Added as S2')
    project = client.get('/api/projects/' + pid).json()
    assert len(project['sources']) == 2
    assert project['sources'][1]['scholarly']['content_scope'] == 'metadata'
    assert 'Do not infer study findings' in project['sources'][1]['text']
    check('Metadata-only papers stay explicitly metadata-only after import')
    capture_discovery(page, out / 'source-discovery.png')

    page.locator('#discovery-question').fill('An unfinished search draft')
    page.locator('.steps [data-tab="sources"]').click()
    expect(page.locator('#dropzone')).to_be_visible()
    expect(page.locator('.source-card')).to_have_count(2)
    open_desk(page)
    expect(page.locator('#discovery-question')).to_have_value('An unfinished search draft')
    check('Search drafts survive a visit to Sources; imported papers coexist with uploads and folders')

    project_ids = {'nonfiction': pid}
    for mode in ['fiction', 'polemic', 'science']:
        project_ids[mode] = create_project(page, mode, mode.title() + ' source discovery')
        if mode != 'science':
            expect(page.locator('.discovery-entry')).to_be_visible()
            open_desk(page)
        else:
            expect(page.locator('#discovery-form')).to_be_visible()
            expect(page.get_by_role('button', name='Research protocol', exact=True)).to_be_visible()
        page.locator('#discovery-question').fill(mode + ' memory question')
        select_databases(page, {'pubmed'})
        page.get_by_role('button', name='Search databases', exact=True).click()
        wait_job(page, 'source-search')
        expect(page.locator('.science-paper')).to_have_count(2)
        assert page.evaluate('() => state.p.mode') == mode
        assert page.evaluate('() => state.job.usage.calls') == 0
    check('Nonfiction, Fiction, Polemic and Science all search in place without changing writing mode')

    page.locator('.project-item[data-id="' + pid + '"]').click()
    open_desk(page)
    expect(page.locator('#discovery-question')).to_have_value('An unfinished search draft')
    page.locator('#discovery-question').fill('New topic for a separate search')
    select_databases(page, {'pubmed'})
    page.get_by_role('button', name='Save search settings', exact=True).click()
    expect(page.locator('.discovery-run')).to_contain_text('earlier search setup')
    page.get_by_role('button', name='Search databases', exact=True).click()
    wait_job(page, 'source-search')
    expect(page.locator('.science-paper')).to_have_count(1)
    page.locator('#discovery-scope').select_option('all')
    expect(page.locator('.science-paper')).to_have_count(3)
    assert len(client.get('/api/projects/' + pid).json()['sources']) == 2
    check('Project switching preserves its draft; new search results stay distinct from the retained library')

    # This optional JEV connection is a deterministic provider fixture, never a live account.
    settings = client.get('/api/settings').json()
    settings.update(jev_provider='openrouter', allow_cloud=True, system_one_enabled=True)
    response = client.put('/api/settings', json=settings)
    assert response.status_code == 200, response.text
    page.evaluate('async () => {state.settings=await api("/settings");render();}')
    page.locator('#discovery-question').fill('Smart coverage of memory terminology')
    select_databases(page, {'openalex', 'pubmed'})
    if not page.locator('#discovery-search_mode').is_visible():
        page.locator('#discovery-filters summary').first.click()
    page.locator('#discovery-search_mode').select_option('keywords')
    before = len(DiscoveryScholar.calls)
    page.get_by_role('button', name='Smart search', exact=True).click()
    wait_job(page, 'source-smart-search')
    expect(page.locator('.discovery-relevance')).to_have_count(2)
    expect(page.locator('.discovery-relevance').first).to_contain_text('not a quality score')
    page.locator('.discovery-smart-summary summary').click()
    expect(page.locator('.discovery-smart-summary')).to_contain_text('JEV assessed')
    assert len(DiscoveryScholar.calls) - before <= 3
    project = client.get('/api/projects/' + pid).json()
    assert project['research']['discovery']['smart']['status'] == 'evaluated'
    assert any(d['stage'] == 'source discovery relevance' for d in project['system_one']['decisions'])
    assert DiscoveryClients.writer_calls == 0
    assert len(project['sources']) == 2
    check('Smart search records typed JEV relevance and bounded follow-up without calling a writer or importing papers automatically')
    capture_discovery(page, out / 'smart-source-discovery.png')

    before = len(DiscoveryScholar.calls)
    page.locator('#discovery-query-details summary').first.click()
    page.get_by_role('button', name='Rank retrieved papers with JEV', exact=True).click()
    wait_job(page, 'source-rank')
    assert len(DiscoveryScholar.calls) == before
    expect(page.locator('.discovery-relevance')).to_have_count(2)
    check('Reranking uses the saved records and makes no additional database requests')

    page.get_by_role('button', name='Fetch open full text', exact=True).click()
    wait_job(page, 'source-fulltext')
    project = client.get('/api/projects/' + pid).json()
    assert all(source['scholarly']['content_scope'] == 'full_text' for source in project['sources'])
    assert all('Synthetic full text' in source['text'] for source in project['sources'])
    page.locator('#discovery-scope').select_option('added')
    upgraded = page.locator('.science-paper').filter(has=page.get_by_role('heading', name='Synthetic discovery fixture: bibliography only', exact=True))
    expect(upgraded).to_contain_text('Imported full text excerpt')
    expect(upgraded.locator('.discovery-abstract')).to_contain_text('Synthetic full text')
    expect(upgraded.locator('.discovery-abstract')).not_to_contain_text('metadata only')
    check('Open full text upgrades the already imported sources without duplicate sources or uploads')

    settings = client.get('/api/settings').json()
    settings.update(jev_provider='off')
    assert client.put('/api/settings', json=settings).status_code == 200
    page.evaluate('async () => {state.settings=await api("/settings");render();}')
    page.locator('#discovery-question').fill('Smart coverage without a JEV connection')
    select_databases(page, {'pubmed'})
    page.get_by_role('button', name='Smart search', exact=True).click()
    wait_job(page, 'source-smart-search')
    expect(page.locator('.science-paper')).to_have_count(2)
    expect(page.locator('.discovery-relevance')).to_have_count(0)
    expect(page.locator('.discovery-run')).to_contain_text('JEV is not connected')
    check('Smart search retains real database records with explicit unscored fallback when JEV is off')

    page.locator('#discovery-question').fill('All providers fail in this fixture')
    select_databases(page, {'openalex'})
    page.get_by_role('button', name='Search databases', exact=True).click()
    wait_job(page, 'source-search')
    expect(page.locator('.discovery-run')).to_contain_text('failed')
    expect(page.locator('.discovery-failures')).to_contain_text('OpenAlex fixture')
    expect(page.locator('.science-paper')).to_have_count(0)
    page.get_by_role('button', name='Search log', exact=True).click()
    expect(page.locator('.science-search')).to_have_count(1)
    expect(page.locator('.science-search')).to_contain_text('failed')
    page.get_by_role('button', name='Papers', exact=True).click()
    page.locator('#discovery-scope').select_option('all')
    assert page.locator('.science-paper').count() >= 3
    check('A total provider failure is explicit; saved papers remain reachable in the library')

    assert DiscoveryClients.writer_calls == 0
    settings = client.get('/api/settings').json()
    settings.update(model='fixture/query-planner', jev_provider='openrouter', allow_cloud=True)
    assert client.put('/api/settings', json=settings).status_code == 200
    page.evaluate('async () => {state.settings=await api("/settings");render();}')
    page.locator('#discovery-question').fill('Memory planning fixture')
    select_databases(page, {'pubmed'})
    if not page.get_by_role('button', name='Plan search queries', exact=True).is_visible():
        page.locator('#discovery-query-details summary').first.click()
    before = len(DiscoveryScholar.calls)
    DiscoveryClients.allow_planner = True
    page.get_by_role('button', name='Plan search queries', exact=True).click()
    wait_job(page, 'source-plan')
    DiscoveryClients.allow_planner = False
    assert DiscoveryClients.writer_calls == 1
    assert len(DiscoveryScholar.calls) == before
    expect(page.locator('#discovery-queries')).to_have_value('memory consolidation\nsleep recall')
    expect(page.locator('.discovery-query-plan')).to_contain_text('Synthetic query-planning fixture')
    expect(page.locator('.discovery-query-plan')).to_contain_text('No databases have been searched')
    project = client.get('/api/projects/' + pid).json()
    assert not project['research']['plan']['database_queries']
    page.get_by_role('button', name='Use for PubMed', exact=True).click()
    expect(page.locator('#discovery-query-pubmed')).to_have_value('memory[Title/Abstract] AND sleep[Title/Abstract]')
    assert len(DiscoveryScholar.calls) == before
    page.get_by_role('button', name='Save search settings', exact=True).click()
    page.wait_for_function('() => state.p.research.plan.database_queries.pubmed?.includes("Title/Abstract")')
    page.locator('#discovery-question').fill('A changed topic clears the old planned overrides')
    expect(page.locator('#discovery-queries')).to_have_value('')
    expect(page.locator('#discovery-query-pubmed')).to_have_value('')
    expect(page.locator('.discovery-query-plan')).not_to_be_visible()
    check('Explicit query planning makes one writer call, no search; provider suggestions require author selection and clear on topic changes')

    # Keep the documentation capture representative after the deliberately failed cases.
    page.locator('#discovery-question').fill('New topic: evidence for an article')
    page.get_by_role('button', name='Search databases', exact=True).click()
    wait_job(page, 'source-search')
    expect(page.locator('.science-paper')).to_have_count(1)
    page.set_viewport_size({'width': 1000, 'height': 850})
    assert page.evaluate('() => document.documentElement.scrollWidth') <= 1000
    ids = page.locator('[id]').evaluate_all('(elements) => elements.map(el => el.id)')
    assert len(ids) == len(set(ids))
    page.locator('[data-action="theme"]').first.click()
    expect(page.locator('html')).to_have_attribute('data-theme', 'light')
    capture_discovery(page, out / 'source-discovery-light.png')
    assert DiscoveryClients.writer_calls == 1
    check('Shared discovery fits a smaller window, works in light mode, and has unique DOM identifiers')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(ROOT / 'test-results/source-discovery-ui'))
    parser.add_argument('--chromium', help='Optional Chromium executable')
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {'mode': 'real HTTP browser', 'live_models': False, 'live_databases': False,
              'checks': [], 'page_errors': [], 'ok': False}

    def check(label):
        report['checks'].append(label)
        print('PASS', label, flush=True)

    DiscoveryScholar.calls = []
    DiscoveryClients.writer_calls = 0
    DiscoveryClients.allow_planner = False
    with tempfile.TemporaryDirectory(prefix='GraphPaper-source-discovery-') as temp:
        app = create_app(Path(temp))
        app.state.runner.clients_factory = DiscoveryClients
        app.state.store.set_settings(Settings(model='', allow_cloud=False, jev_provider='off', remember_keys=False).model_dump())
        client = TestClient(app)
        client.get('/')
        client.headers['X-GraphPaper'] = '1'
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level='error'))
        thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started and time.monotonic() < deadline:
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, executable_path=args.chromium)
            page = browser.new_page(viewport={'width': 1440, 'height': 1040})
            page.set_default_timeout(12000)
            page.on('pageerror', lambda error: report['page_errors'].append(str(error)))
            try:
                run_checks(page, client, out, check, f'http://127.0.0.1:{port}/')
                assert not report['page_errors'], report['page_errors']
                report['ok'] = True
            except Exception:
                report['error'] = traceback.format_exc()
                page.screenshot(path=str(out / 'failure.png'), full_page=True)
                raise
            finally:
                (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
                browser.close()
                server.should_exit = True
                thread.join(timeout=5)
                sock.close()
                client.close()
                app.state.runner.pool.shutdown(wait=True, cancel_futures=True)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
