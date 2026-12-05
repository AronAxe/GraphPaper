"""Article import keeps author text, provenance and optimistic project boundaries."""
from __future__ import annotations

import io
import json
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from graphpaper.article import _attach_web, _retrieve_text, attach_record, prepare_article, refresh_article_graph, resolve_article
from graphpaper.article_models import ArticleMention, ArticleReference
from graphpaper.editorial import context
from graphpaper.ingest import digest
from graphpaper.models import Edge, Node, Project, Settings, Source
from graphpaper.pipeline import Job, build_graph, citation_audit
from graphpaper.providers import Cancelled
from graphpaper.science_models import ResearchAuthor, ResearchRecord, ScholarlyMeta
from graphpaper.storage import Conflict
from .conftest import ScriptedClients


ARTICLE = "# A work in progress\n\nMy own argument, still unfinished. Smith (2020) is relevant.\n\n## References\n\nSmith, A. (2020). A carefully identified research article. Journal of Examples. https://doi.org/10.1234/fixture\n"


def imported(client, app, *, text=ARTICLE, mode='nonfiction'):
    response = client.post('/api/article/file', data={'mode': mode, 'resolve_sources': 'false'},
                           files={'file': ('working.md', text.encode(), 'text/markdown')})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['job'] is None
    return app.state.store.get(result['project']['id'])


def paper(*, ident='fixture-paper', doi='10.1234/fixture', retracted=False):
    return ResearchRecord(id=ident, abstract='A controlled abstract for a software test, not a scientific finding.',
                          metadata=ScholarlyMeta(title='A carefully identified research article',
                                                authors=[ResearchAuthor(family='Smith', given='A')], year=2020,
                                                doi=doi, retracted=retracted, content_scope='abstract',
                                                metadata_sources=['crossref']))


def set_refs(p, count=1):
    p.article_import.references = [ArticleReference(id=f'r{i}', raw=f'Smith (2020), example {i}',
        title='A carefully identified research article', doi=f'10.1234/example{i}',
        mentions=[ArticleMention(start=ARTICLE.index('Smith (2020)'),
                                 end=ARTICLE.index('Smith (2020)') + len('Smith (2020)'), text='Smith (2020)')])
        for i in range(count)]
    refresh_article_graph(p)


def wait_job(app, job_id):
    deadline = time.monotonic() + 10
    while app.state.runner.jobs[job_id].state in {'queued', 'running'} and time.monotonic() < deadline:
        time.sleep(.01)
    return app.state.runner.jobs[job_id]


def test_new_markdown_article_preserves_exact_draft_and_original_file(client, app):
    p = imported(client, app)
    assert p.draft == ARTICLE
    assert p.article_import.original_hash == digest(ARTICLE)
    manuscript = next(s for s in p.sources if s.id == p.article_import.source_id)
    assert manuscript.text == ARTICLE and manuscript.role == 'inspiration' and manuscript.kind == 'manuscript'
    assert p.graph.nodes and p.graph.edges and p.outline
    assert any(e.relation == 'cites' for e in p.graph.edges)
    assert all(n.status == 'imported' for n in p.graph.nodes)
    for item in [*p.graph.nodes, *p.graph.edges]:
        for ev in item.evidence:
            assert ARTICLE[ev.start:ev.end] == ev.quote and ev.verified
    assert next((app.state.folders.path(p) / 'Originals').glob('*.md')).read_bytes() == ARTICLE.encode()
    assert app.state.store.revisions(p.id)[0]['draft'] == ARTICLE
    assert p.usage['calls'] == 0 and not app.state.runner.jobs
    assert client.get('/api/projects/' + p.id + '/article').json()['filename'] == 'working.md'
    assert client.get('/api/projects/' + p.id + '/export/md').content == ARTICLE.encode()


@pytest.mark.parametrize('mode', ['nonfiction', 'science', 'polemic', 'fiction'])
def test_article_available_in_all_modes(client, app, mode):
    p = imported(client, app, mode=mode)
    assert p.mode == mode and p.draft == ARTICLE and p.article_import


def test_bad_file_does_not_create_empty_project(client, app):
    before = app.state.store.list()
    result = client.post('/api/article/file', data={'resolve_sources': 'false'},
                         files={'file': ('broken.pdf', b'not a PDF', 'application/pdf')})
    assert result.status_code == 400
    assert app.state.store.list() == before


def test_replace_is_explicit_versioned_and_keeps_old_draft(client, app):
    p = Project(title='Current project', draft='Keep this original draft.')
    app.state.store.create(p)
    base = '/api/projects/' + p.id + '/article/file'
    fields = {'version': p.version, 'resolve_sources': 'false'}
    file = {'file': ('article.md', ARTICLE.encode(), 'text/markdown')}
    result = client.post(base, data=fields, files=file)
    assert result.status_code == 400
    assert app.state.store.get(p.id).draft == 'Keep this original draft.'
    result = client.post(base, data={**fields, 'replace_draft': 'true', 'version': 999}, files=file)
    assert result.status_code == 409
    result = client.post(base, data={**fields, 'replace_draft': 'true'}, files=file)
    assert result.status_code == 200, result.text
    assert result.json()['project']['draft'] == ARTICLE
    assert {r['draft'] for r in app.state.store.revisions(p.id)} == {ARTICLE, 'Keep this original draft.'}


def test_edit_during_extraction_is_not_overwritten(client, app, monkeypatch):
    from graphpaper import article_documents
    p = Project(title='Concurrent project')
    app.state.store.create(p)
    original = article_documents.extract_article
    def raced(data, name):
        current = app.state.store.get(p.id)
        current.draft = 'New work typed during import.'
        app.state.store.save(current, current.version)
        return original(data, name)
    monkeypatch.setattr(article_documents, 'extract_article', raced)
    result = client.post('/api/projects/' + p.id + '/article/file',
        data={'version': p.version, 'resolve_sources': 'false'}, files={'file': ('article.md', ARTICLE.encode())})
    assert result.status_code == 409
    assert app.state.store.get(p.id).draft == 'New work typed during import.'
    assert app.state.store.get(p.id).article_import is None


def test_matching_adds_source_once_and_keeps_authored_text(client, app, monkeypatch):
    from graphpaper import article_references
    p = imported(client, app)
    set_refs(p, 2)
    app.state.store.save(p, p.version)
    calls = []
    def match(ref, net, store=None):
        calls.append(ref.id)
        return ref.model_copy(update={'status': 'matched', 'candidates': [paper()], 'match_method': 'doi'}), []
    monkeypatch.setattr(article_references, 'resolve_reference', match)
    response = client.post('/api/projects/' + p.id + '/article/resolve', json={'version': p.version})
    assert response.status_code == 200, response.text
    job = wait_job(app, response.json()['id'])
    assert job.state == 'completed', job.error
    current = app.state.store.get(p.id)
    assert current.draft == ARTICLE and current.usage['calls'] == 0
    assert len(current.sources) == 2 and len(current.research.records) == 1
    assert len({r.source_id for r in current.article_import.references}) == 1
    assert all(r.status == 'matched' for r in current.article_import.references)
    assert len([n for n in current.graph.nodes if n.kind == 'source']) == 1
    again = client.post('/api/projects/' + p.id + '/article/resolve', json={'version': current.version})
    assert wait_job(app, again.json()['id']).state == 'completed'
    assert len(calls) == 2
    assert len(app.state.store.get(p.id).sources) == 2


def test_failed_lookup_keeps_article_and_separate_unavailable_state(client, app, monkeypatch):
    from graphpaper import article_references
    p = imported(client, app)
    set_refs(p)
    app.state.store.save(p, p.version)
    monkeypatch.setattr(article_references, 'resolve_reference', lambda ref, *_: (
        ref.model_copy(update={'status': 'unavailable', 'reason': 'Fixture provider timed out.'}),
        [{'database': 'crossref', 'status': 'failed', 'error': 'Fixture provider timed out.'}]))
    r = client.post('/api/projects/' + p.id + '/article/resolve', json={'version': p.version})
    job = wait_job(app, r.json()['id'])
    assert job.state == 'completed', job.error
    current = app.state.store.get(p.id)
    assert current.draft == ARTICLE and len(current.sources) == 1
    assert current.article_import.references[0].status == 'unavailable'
    assert current.article_import.lookup_log[0]['status'] == 'failed'


def test_manual_candidate_selection_and_stale_review(client, app):
    p = imported(client, app)
    set_refs(p)
    ref = p.article_import.references[0]
    ref.status, ref.candidates = 'ambiguous', [paper()]
    app.state.store.save(p, p.version)
    path = '/api/projects/' + p.id + '/article/references/' + ref.id
    result = client.post(path, json={'version': p.version, 'action': 'select', 'record_id': paper().id})
    assert result.status_code == 200, result.text
    current = result.json()
    assert current['article_import']['references'][0]['status'] == 'manual'
    assert current['draft'] == ARTICLE
    assert client.post(path, json={'version': p.version, 'action': 'ignore'}).status_code == 409
    result = client.post(path, json={'version': current['version'], 'action': 'ignore'})
    assert result.status_code == 200
    assert result.json()['draft'] == ARTICLE and len(result.json()['sources']) == 2
    assert not any(n['kind'] == 'source' for n in result.json()['graph']['nodes'])


def test_existing_uploaded_paper_reused_and_exclusions_are_preserved(client, app):
    p = imported(client, app)
    set_refs(p)
    record = paper()
    supplied = Source(id='S2', title=record.metadata.title, text='Actual uploaded paper text.',
                      scholarly=record.metadata.model_copy(update={'content_scope': 'user_supplied'}),
                      digest=digest('Actual uploaded paper text.'))
    p.sources.append(supplied)
    attach_record(p, p.article_import.references[0], record)
    assert len(p.sources) == 2 and p.article_import.references[0].source_id == 'S2'
    assert p.sources[1].text == 'Actual uploaded paper text.'
    p.research.records[0].decision = 'exclude'
    p.article_import.references[0].source_id = ''
    attach_record(p, p.article_import.references[0], record)
    assert p.article_import.references[0].status == 'ambiguous'
    assert p.research.records[0].decision == 'exclude'
    assert not p.article_import.references[0].source_id


def test_retracted_candidate_is_never_added_as_evidence(client, app):
    p = imported(client, app)
    set_refs(p)
    attach_record(p, p.article_import.references[0], paper(retracted=True))
    assert p.article_import.references[0].status == 'ambiguous'
    assert len(p.sources) == 1


@pytest.mark.parametrize('existing_flag', ['record_retracted', 'source_retracted', 'source_disabled', 'source_role'])
def test_existing_source_restrictions_cannot_be_bypassed_by_new_metadata(client, app, existing_flag):
    p = imported(client, app)
    set_refs(p)
    original = paper()
    attach_record(p, p.article_import.references[0], original)
    canonical, source = p.research.records[0], p.sources[-1]
    if existing_flag == 'record_retracted':
        canonical.metadata.retracted = True
    elif existing_flag == 'source_retracted':
        source.scholarly.retracted = True
    elif existing_flag == 'source_disabled':
        source.enabled = False
    else:
        source.role = 'voice'
    ref = p.article_import.references[0]
    attach_record(p, ref, paper())
    assert ref.status == 'ambiguous' and not ref.source_id
    assert len(p.sources) == 2
    if existing_flag == 'source_disabled':
        assert not source.enabled
    if existing_flag == 'source_role':
        assert source.role == 'voice'


@pytest.mark.parametrize('restriction', ['retracted_source', 'retracted_record', 'excluded_record'])
def test_exact_url_reuse_observes_canonical_restrictions(client, app, restriction):
    p = imported(client, app)
    set_refs(p)
    record = paper()
    record.metadata.url = 'https://example.org/study'
    attach_record(p, p.article_import.references[0], record)
    if restriction == 'retracted_source':
        p.sources[-1].scholarly.retracted = True
    elif restriction == 'retracted_record':
        p.research.records[0].metadata.retracted = True
    else:
        p.research.records[0].decision = 'exclude'
    ref = ArticleReference(id='web', raw='https://example.org/study', url='https://example.org/study')
    with pytest.raises(ValueError):
        _attach_web(p, ref, Job(p.id, 'article-resolve'))
    assert not ref.source_id and len(p.sources) == 2


def test_graph_refresh_retains_user_edits_and_rebuild_keeps_citations(client, app):
    p = imported(client, app)
    authored = Node(id='author-node', label='My own graph note', status='proposed')
    p.graph.nodes.append(authored)
    generated = next(n for n in p.graph.nodes if n.kind == 'section')
    generated.label, generated.status = 'Author-edited section label', 'proposed'
    p.graph.edges.append(Edge(id='author-edge', source=authored.id, target=generated.id, status='proposed'))
    refresh_article_graph(p)
    assert next(n for n in p.graph.nodes if n.id == generated.id).label == 'Author-edited section label'
    assert any(e.id == 'author-edge' for e in p.graph.edges)
    clients = ScriptedClients(Settings(model='fixture', allow_cloud=True, jev_provider='off'))
    build_graph(p, clients, app.state.store, Job(p.id, 'graph'))
    assert any(n.kind == 'manuscript' for n in p.graph.nodes)
    assert any(e.relation == 'cites' for e in p.graph.edges)
    assert p.draft == ARTICLE


def test_resolving_duplicate_references_migrates_author_edges_pins_and_notes(client, app):
    p = imported(client, app)
    set_refs(p, 2)
    refs = p.article_import.references
    old_ids = [p.article_import.id + '_reference_' + ref.id for ref in refs]
    p.graph.nodes.append(Node(id='my-note', label='Independent author note', status='proposed'))
    for index, ident in enumerate(old_ids):
        node = next(n for n in p.graph.nodes if n.id == ident)
        node.label, node.description, node.status = f'My source label {index}', f'My retained source notes {index}', 'proposed'
        p.graph.edges.append(Edge(id=f'my-link-{index}', source='my-note', target=ident,
                                 relation='author_connection', description=f'My connection {index}', status='proposed'))
    p.brief.pinned_nodes, p.brief.excluded_nodes = [old_ids[0]], [old_ids[1]]
    for ref in refs:
        attach_record(p, ref, paper())
    refresh_article_graph(p)
    canonical = p.article_import.id + '_source_' + refs[0].source_id
    assert p.brief.pinned_nodes == [canonical] and p.brief.excluded_nodes == [canonical]
    assert all(next(e for e in p.graph.edges if e.id == f'my-link-{index}').target == canonical for index in range(2))
    assert next(n for n in p.graph.nodes if n.id == canonical).label == 'My source label 0'
    assert any(n.label == 'My source label 1' and n.description == 'My retained source notes 1' for n in p.graph.nodes)
    assert len([n for n in p.graph.nodes if n.kind == 'source']) == 1
    before = p.graph.model_dump()
    refresh_article_graph(p)
    assert p.graph.model_dump() | {'built': ''} == before | {'built': ''}
    known = {n.id for n in p.graph.nodes}
    assert all(e.source in known and e.target in known for e in p.graph.edges)


def test_relinking_canonical_source_migrates_incident_edges(client, app):
    p = imported(client, app)
    set_refs(p)
    ref = p.article_import.references[0]
    attach_record(p, ref, paper())
    refresh_article_graph(p)
    old_id = p.article_import.id + '_source_' + ref.source_id
    p.graph.nodes.append(Node(id='my-note', label='My note', status='proposed'))
    p.graph.edges.append(Edge(id='my-link', source='my-note', target=old_id, status='proposed'))
    p.brief.pinned_nodes = [old_id]
    attach_record(p, ref, paper(ident='corrected-paper', doi='10.1234/another'))
    refresh_article_graph(p)
    new_id = p.article_import.id + '_source_' + ref.source_id
    assert new_id != old_id
    assert next(e for e in p.graph.edges if e.id == 'my-link').target == new_id
    assert p.brief.pinned_nodes == [new_id]
    assert all(n.id != old_id for n in p.graph.nodes)


def test_reference_batches_survive_cancellation(client, app, monkeypatch):
    from graphpaper import article_references
    p = imported(client, app)
    set_refs(p, 6)
    app.state.store.save(p, p.version)
    calls = []
    def match(ref, *_):
        calls.append(ref.id)
        if len(calls) == 6:
            raise Cancelled('Controlled cancellation')
        return ref.model_copy(update={'status': 'matched', 'candidates': [paper(ident=ref.id, doi=ref.doi)]}), []
    monkeypatch.setattr(article_references, 'resolve_reference', match)
    with pytest.raises(Cancelled):
        resolve_article(p, SimpleNamespace(vault=None), app.state.store, Job(p.id, 'article-resolve'))
    stored = app.state.store.get(p.id)
    assert stored.draft == ARTICLE
    assert sum(r.status == 'matched' for r in stored.article_import.references) == 5
    assert len(stored.sources) == 6


def test_fulltext_can_be_requested_after_identity_lookup(client, app):
    p = imported(client, app)
    set_refs(p)
    record = paper()
    record.metadata.fulltext_url = 'https://example.org/paper.pdf'
    attach_record(p, p.article_import.references[0], record)
    app.state.store.save(p, p.version)
    class FullText:
        def __init__(self, *_): pass
        def fulltext(self, _): return 'Accessible full text from a controlled fixture.', 'https://example.org/paper.pdf', False
    clients = SimpleNamespace(vault=None, scholarly_factory=FullText)
    resolve_article(p, clients, app.state.store, Job(p.id, 'article-resolve'), fetch_fulltext=True)
    assert p.sources[-1].scholarly.content_scope == 'full_text'
    assert p.sources[-1].text == 'Accessible full text from a controlled fixture.'
    assert p.draft == ARTICLE


def test_fulltext_refresh_invalidates_old_appraisal_confirmations_and_graph(client, app):
    p = imported(client, app, mode='science')
    set_refs(p)
    record = paper()
    record.metadata.fulltext_url = 'https://example.org/paper.pdf'
    ref = p.article_import.references[0]
    attach_record(p, ref, record)
    canonical = p.research.records[0]
    canonical.appraisal, canonical.appraisal_source_hash = {'abstract_only': True}, p.sources[-1].digest
    p.research.readiness = {'old': True}
    p.research.acknowledgements, p.research.confirmation_hash = {'author_checked': True}, 'old-confirmation'
    class FullText:
        def fulltext(self, _): return 'New accessible full text.', 'https://example.org/paper.pdf', False
    _retrieve_text(p, ref, FullText())
    assert p.sources[-1].text == 'New accessible full text.'
    assert not canonical.appraisal and not canonical.appraisal_source_hash
    assert not p.research.readiness and not p.research.acknowledgements and not p.research.confirmation_hash
    assert any('full-text retrieval' in warning for warning in p.graph.warnings)


@pytest.mark.parametrize('scope', ['user_supplied', 'full_text'])
def test_fetch_fulltext_preserves_existing_author_attached_text(client, app, scope):
    p = imported(client, app)
    set_refs(p)
    record = paper()
    record.metadata.fulltext_url = 'https://example.org/paper.pdf'
    source = Source(id='S2', title=record.metadata.title, text='My annotated upload, including my notes.',
                    scholarly=record.metadata.model_copy(update={'content_scope': scope}))
    p.sources.append(source)
    ref = p.article_import.references[0]
    attach_record(p, ref, record)
    class NoCalls:
        def fulltext(self, _): raise AssertionError('Author-supplied text must not be fetched over.')
        def search(self, *_): raise AssertionError('Author-supplied text must not trigger enrichment.')
    _retrieve_text(p, ref, NoCalls())
    assert source.text == 'My annotated upload, including my notes.'
    assert source.scholarly.content_scope == scope


def test_fulltext_enriches_crossref_identity_from_europe_pmc_without_replacing_author_metadata(client, app):
    p = imported(client, app)
    set_refs(p)
    ref = p.article_import.references[0]
    record = paper()
    attach_record(p, ref, record)
    p.research.records[0].metadata.title = 'Author-corrected title'
    class Access:
        calls = []
        def search(self, database, query, plan):
            self.calls.append(database)
            assert database == 'europe_pmc' and query == 'DOI:"10.1234/fixture"' and plan.per_database == 5
            hit = paper(ident='europe-paper')
            hit.metadata.pmcid = 'PMC1234567'
            hit.metadata.metadata_sources = ['europe_pmc']
            return [hit], {'database': database, 'status': 'ok', 'query': query}
        def fulltext(self, hit):
            self.calls.append('fulltext')
            assert hit.metadata.pmcid == 'PMC1234567'
            assert hit.metadata.title == 'Author-corrected title'
            return 'Accessible article text.', 'https://europepmc.org/articles/PMC1234567', False
    net = Access()
    _retrieve_text(p, ref, net)
    assert net.calls == ['europe_pmc', 'fulltext']
    assert p.research.records[0].metadata.title == 'Author-corrected title'
    assert p.sources[-1].scholarly.content_scope == 'full_text'
    assert p.article_import.lookup_log[-1]['purpose'] == 'article_fulltext_location'


def test_fulltext_openalex_fallback_rejects_wrong_doi_and_conflicting_ids(client, app):
    p = imported(client, app)
    set_refs(p)
    ref = p.article_import.references[0]
    record = paper()
    record.metadata.pmid = '12345'
    attach_record(p, ref, record)
    class Access:
        calls = []
        def search(self, database, query, plan):
            self.calls.append(database)
            bad = paper(doi='10.1234/wrong')
            bad.metadata.pmcid = 'PMC99999'
            conflicting = paper()
            conflicting.metadata.pmid, conflicting.metadata.pmcid = '99999', 'PMC88888'
            return [bad, conflicting], {'status': 'ok'}
        def key(self, name): return ''
        def get_json(self, database, url, params, headers):
            self.calls.append(database)
            assert params['filter'] == 'doi:https://doi.org/10.1234/fixture'
            assert params['per_page'] == 5
            return {'results': [{'id': 'https://openalex.org/W12345', 'title': record.metadata.title,
                'doi': 'https://doi.org/10.1234/fixture', 'ids': {'pmid': 'https://pubmed.ncbi.nlm.nih.gov/12345'},
                'open_access': {'is_oa': True}, 'best_oa_location': {'is_oa': True, 'pdf_url': 'https://example.org/actual.pdf'}}]}
        def fulltext(self, hit):
            self.calls.append('fulltext')
            assert hit.metadata.fulltext_url == 'https://example.org/actual.pdf'
            assert hit.metadata.pmid == '12345' and not hit.metadata.pmcid
            return 'Retrieved correct source.', hit.metadata.fulltext_url, False
    net = Access()
    _retrieve_text(p, ref, net)
    assert net.calls == ['europe_pmc', 'openalex', 'fulltext']
    assert p.sources[-1].text == 'Retrieved correct source.'


@pytest.mark.parametrize('failure', [False, True])
def test_unavailable_access_locations_never_upgrade_metadata_to_fulltext(client, app, failure):
    p = imported(client, app)
    set_refs(p)
    ref = p.article_import.references[0]
    attach_record(p, ref, paper())
    original = p.sources[-1].text
    class Missing:
        def search(self, *_):
            if failure: raise ValueError('Controlled Europe PMC unavailability.')
            return [], {'status': 'ok'}
        def key(self, name): return ''
        def get_json(self, *_):
            if failure: raise ValueError('Controlled OpenAlex unavailability.')
            return {'results': []}
        def fulltext(self, _): raise AssertionError('No verified access location.')
    _retrieve_text(p, ref, Missing())
    assert p.sources[-1].text == original and p.sources[-1].scholarly.content_scope == 'abstract'
    assert 'No accessible full-text location' in p.research.records[0].fulltext_error
    assert len(p.article_import.lookup_log) == 2
    if failure:
        assert all(log['status'] == 'failed' for log in p.article_import.lookup_log)
        assert any('unavailability' in warning for warning in ref.warnings)


def test_existing_citation_style_reaches_editor_and_integrity_audit(client, app):
    p = imported(client, app)
    set_refs(p)
    attach_record(p, p.article_import.references[0], paper())
    audit = citation_audit(p, p.draft)
    assert audit['valid_references'] == ['S2'] and not audit['missing_all_citations']
    assert context(p)['imported_article_citations']['references'][0]['source_id'] == 'S2'
    assert not citation_audit(p, 'A completely different new draft.')['valid_references']


def test_article_routes_keep_local_auth_and_active_job_guards(client, app):
    p = imported(client, app)
    with TestClient(app) as visitor:
        assert visitor.get('/api/projects/' + p.id + '/article').status_code == 403
    assert client.get('/api/projects/' + p.id + '/article', headers={'Origin': 'https://external.example'}).status_code == 403
    job = Job(p.id, 'source-search')
    app.state.runner.jobs[job.id] = job
    assert client.post('/api/projects/' + p.id + '/article/resolve', json={'version': p.version}).status_code == 400
    app.state.runner.jobs.pop(job.id)


def test_project_backup_restores_import_state_without_new_lookups(client, app):
    p = imported(client, app)
    raw = client.get('/api/projects/' + p.id + '/export/json').json()
    result = client.post('/api/import', json=raw)
    assert result.status_code == 200, result.text
    assert result.json()['id'] != p.id
    assert result.json()['draft'] == ARTICLE
    assert result.json()['article_import']['source_id'] == p.article_import.source_id
    assert not app.state.runner.jobs


def test_same_text_word_reimport_retains_each_original_file(client, app):
    from docx import Document
    def word_bytes(subject):
        document = Document()
        document.add_paragraph('The same authored words.')
        document.core_properties.subject = subject
        output = io.BytesIO()
        document.save(output)
        return output.getvalue()
    first, second = word_bytes('First original'), word_bytes('Revised formatting metadata')
    response = client.post('/api/article/file', data={'resolve_sources': 'false'},
        files={'file': ('working.docx', first)})
    assert response.status_code == 200, response.text
    p = response.json()['project']
    response = client.post('/api/projects/' + p['id'] + '/article/file',
        data={'version': p['version'], 'replace_draft': 'true', 'resolve_sources': 'false'},
        files={'file': ('working.docx', second)})
    assert response.status_code == 200, response.text
    current = app.state.store.get(p['id'])
    originals = list((app.state.folders.path(current) / 'Originals').glob('*.docx'))
    assert len(originals) == 2
    assert {path.read_bytes() for path in originals} == {first, second}
    assert len(current.sources) == 1


def test_manual_link_obeys_exclusion_and_invalidates_old_review(client, app):
    from graphpaper.models import Review
    p = imported(client, app)
    set_refs(p)
    attach_record(p, p.article_import.references[0], paper())
    p.research.records[0].decision = 'exclude'
    p.review = Review(summary='Old missing-citation advice.', draft_hash=digest(p.draft))
    p.research.acknowledgements = {'evidence_checked': True}
    app.state.store.save(p, p.version)
    path = '/api/projects/' + p.id + '/article/references/r0'
    result = client.post(path, json={'version': p.version, 'action': 'link', 'source_id': 'S2'})
    assert result.status_code == 400
    assert app.state.store.get(p.id).review.summary == 'Old missing-citation advice.'
    result = client.post(path, json={'version': p.version, 'action': 'ignore'})
    assert result.status_code == 200, result.text
    assert not result.json()['review']['summary']
    assert not result.json()['research']['acknowledgements']
