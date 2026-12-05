"""Optional idea extraction preserves an already-written manuscript."""
import time

from graphpaper.models import Settings
from .conftest import ScriptedClients


def wait(app, ident):
    end = time.monotonic() + 10
    while app.state.runner.jobs[ident].state in {'queued', 'running'} and time.monotonic() < end:
        time.sleep(.01)
    return app.state.runner.jobs[ident]


def test_import_can_build_ideas_without_source_lookup(client, app):
    app.state.store.set_settings(Settings(model='fixture', allow_cloud=True, jev_provider='off').model_dump())
    app.state.runner.clients_factory = ScriptedClients
    text = '# My existing manuscript\n\nA complete paragraph in my own voice.\n'
    result = client.post('/api/article/file', data={'resolve_sources': 'false', 'build_graph': 'true'},
                        files={'file': ('my-draft.md', text.encode())})
    assert result.status_code == 200, result.text
    data = result.json()
    assert data['job']
    job = wait(app, data['job']['id'])
    assert job.state == 'completed', job.error
    p = app.state.store.get(data['project']['id'])
    assert p.draft == text
    assert p.selected_angle == data['project']['selected_angle']
    assert [s.title for s in p.outline] == ['My existing manuscript']
    assert any(n.kind == 'manuscript' for n in p.graph.nodes)
    assert any(n.label == 'Shared public space' for n in p.graph.nodes)
    assert p.usage['calls'] > 0


def test_model_failure_leaves_imported_article_recoverable(client, app):
    class Unavailable(ScriptedClients):
        def complete(self, *args, **kwargs):
            raise ValueError('Controlled model failure.')
    app.state.runner.clients_factory = Unavailable
    text = '# Already written\n\nKeep this article intact.'
    result = client.post('/api/article/file', data={'resolve_sources': 'false', 'build_graph': 'true'},
                        files={'file': ('saved.md', text.encode())}).json()
    job = wait(app, result['job']['id'])
    assert job.state == 'failed' and 'Controlled model failure' in job.error
    p = app.state.store.get(result['project']['id'])
    assert p.draft == text and p.graph.nodes and p.article_import
    assert app.state.store.revisions(p.id)[0]['draft'] == text


def test_metadata_only_papers_remain_citations_without_empty_extraction(client, app):
    from graphpaper.article import attach_record, prepare_article, refresh_article_graph
    from graphpaper.article_models import ArticleReference
    from graphpaper.models import Project
    from graphpaper.pipeline import Job, build_graph
    from graphpaper.science_models import ResearchRecord, ScholarlyMeta
    p = Project()
    prepare_article(p, '# Existing article\n\nThe argument cites [1].', 'article.md')
    ref = ArticleReference(id='one', raw='A bibliographic record only', doi='10.1234/only-metadata')
    p.article_import.references = [ref]
    attach_record(p, ref, ResearchRecord(id='metadata-record', metadata=ScholarlyMeta(
        title='A bibliographic record only', doi=ref.doi)))
    refresh_article_graph(p)
    app.state.store.create(p)
    class CarefulExtractor(ScriptedClients):
        def complete(self, system, prompt, **kwargs):
            assert 'No abstract or full text was available' not in prompt
            return super().complete(system, prompt, **kwargs)
    clients = CarefulExtractor(Settings(model='fixture', allow_cloud=True, jev_provider='off'))
    build_graph(p, clients, app.state.store, Job(p.id, 'graph'))
    assert any(n.kind == 'source' and ref.source_id in n.source_ids for n in p.graph.nodes)
    assert p.graph.coverage['sources'] == 1
    assert any('metadata only' in warning for warning in p.graph.warnings)
