"""Exercise the public Graphify CLI using synthetic text/provider fixtures."""
import threading
import time
import pytest
from graphpaper.models import Graph,Node,Project,Settings
from graphpaper.graphify_worker import PINNED_VERSION,probe
from .graphify_fixtures import FixtureClients,fixture_settings,add_sources


def wait_for_job(client,jid,seconds=50):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        result=client.get('/api/jobs/'+jid).json()
        if result['state'] not in {'queued','running'}:return result
        time.sleep(.1)
    raise AssertionError('The isolated extraction did not finish')


def prepare(client,app,cls=FixtureClients):
    if not probe()['available']:pytest.skip('Optional Graphify runtime not installed')
    cls.seen=[];cls.entered=threading.Event()
    app.state.runner.clients_factory=cls
    app.state.store.set_settings(fixture_settings().model_dump())
    project=client.post('/api/projects',json={'title':'Synthetic Graphify test'}).json()
    add_sources(client,project['id'])
    return project['id']


def test_public_graphify_action(client,app):
    pid=prepare(client,app)
    from graphpaper.science_models import ScholarlyMeta
    original=app.state.store.get(pid)
    original.sources[0].scholarly=ScholarlyMeta(title=original.sources[0].title,content_scope='abstract',retracted=True)
    original.sources[0].warnings=['Synthetic retraction flag for this extraction test.']
    app.state.store.save(original,original.version)
    settings=app.state.store.settings()
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    result=wait_for_job(client,job['id'])
    assert result['state']=='completed',result
    p=client.get('/api/projects/'+pid).json()
    assert p['graph']['coverage']['engine']=='external_graphify'
    assert p['graph']['coverage']['sources']==2
    assert p['graph']['nodes'] and p['graph']['edges']
    assert p['usage']['calls']==p['graph']['coverage']['model_requests']==len(FixtureClients.seen)
    assert all('voice sample' not in x['user'].lower() for x in FixtureClients.seen)
    assert all(x['model']=='extract-fixture' and x['effort']=='high' for x in FixtureClients.seen)
    assert any(n['source_ids'] for n in p['graph']['nodes'])
    assert any('"content_scope": "abstract"' in x['user'] and '"retracted": true' in x['user'] for x in FixtureClients.seen)
    assert p['graph']['warnings'].count('Synthetic retraction flag for this extraction test.')==1
    assert all(n['status']=='imported' for n in p['graph']['nodes'])
    assert app.state.store.settings()==settings


@pytest.mark.parametrize('model,explicit_extraction',[
    ('gpt-6.2-sol',True),('gpt-6.2-astra',False),
])
def test_codex_explicit_model_with_default_effort_is_not_blocked_by_old_catalog(client,app,monkeypatch,model,explicit_extraction):
    """The real Graphify CLI reaches Codex with the chosen ID, without guessed capabilities."""
    import json
    from types import SimpleNamespace
    from unittest.mock import Mock
    from graphpaper.providers import Clients

    pid=prepare(client,app)
    app.state.runner.clients_factory=Clients
    settings=fixture_settings().model_copy(update={
        'provider':'codex','allow_cloud':True,'model':'writer-fixture' if explicit_extraction else model,
        'extraction_model':model if explicit_extraction else '',
        'extraction_reasoning_effort':'default',
    })
    app.state.store.set_settings(settings.model_dump())
    seen=[]
    def complete(system,user,selected,job,max_calls,*,reasoning_effort,timeout_seconds):
        seen.append((selected,reasoning_effort))
        job.before_call('Synthetic Codex extraction',max_calls)
        job.record_usage('Synthetic Codex extraction',{'input_tokens':20,'output_tokens':10},selected)
        return json.dumps({'nodes':[
            {'id':'eva','label':'Eva','file_type':'document','source_file':'source-0001.md'},
            {'id':'observatory','label':'Observatory','file_type':'document','source_file':'source-0001.md'}],
            'edges':[{'source':'eva','target':'observatory','relation':'maintains',
                'confidence':'EXTRACTED','source_file':'source-0001.md'}]})
    bridge=SimpleNamespace(status=lambda:{'signed_in':True},
        models=Mock(return_value=[{'id':'gpt-6.1-sol','is_default':True,'reasoning_levels':['low','high']}]),
        complete=complete)
    monkeypatch.setattr('graphpaper.codex.get_codex',lambda *args:bridge)
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    result=wait_for_job(client,job['id'])
    assert result['state']=='completed',result
    project=client.get('/api/projects/'+pid).json()
    assert seen and all(call==(model,'default') for call in seen)
    assert project['graph']['coverage']['model']==model
    assert project['graph']['coverage']['reasoning_effort']=='default'
    assert project['graph']['coverage']['model_requests']==project['usage']['calls']==len(seen)
    assert project['graph']['nodes'] and project['graph']['edges']
    bridge.models.assert_not_called()
    assert app.state.store.settings()==settings.model_dump()


def test_codex_unknown_extraction_effort_still_needs_catalog_capabilities(client,app,monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from graphpaper.providers import Clients

    pid=prepare(client,app)
    app.state.runner.clients_factory=Clients
    settings=fixture_settings().model_copy(update={
        'provider':'codex','allow_cloud':True,'extraction_model':'gpt-6.2-astra',
        'extraction_reasoning_effort':'high',
    })
    app.state.store.set_settings(settings.model_dump())
    project=app.state.store.get(pid)
    project.graph=Graph(nodes=[Node(id='prior',label='Prior graph')])
    app.state.store.save(project,project.version)
    bridge=SimpleNamespace(status=lambda:{'signed_in':True},
        models=Mock(return_value=[{'id':'gpt-6.1-sol','is_default':True,'reasoning_levels':['high']}]),
        complete=Mock(side_effect=AssertionError('No unvalidated inference is allowed')))
    monkeypatch.setattr('graphpaper.codex.get_codex',lambda *args:bridge)
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    result=wait_for_job(client,job['id'])
    assert result['state']=='failed',result
    assert "Load this model's capabilities" in result['error']
    assert app.state.store.get(pid).graph==project.graph
    assert app.state.store.get(pid).usage.get('calls',0)==0
    bridge.complete.assert_not_called()


def test_public_graphify_semantic_schema_through_http_provider(client,app,monkeypatch):
    """The real CLI keeps parallel relations, direction and exact attribution."""
    import graphpaper.graphify_adapter as adapter
    from graphpaper.providers import Clients
    from .graphify_http_fixture import FixtureServer

    quote='Eva maintains the Observatory.'
    funding_quote='A research grant funds the Observatory.'
    response={'nodes':[
        {'id':'eva','label':'Éva','kind':'person','file_type':'document',
            'source_file':'source-0001.md','description':quote,'quote':quote},
        {'id':'observatory','label':'Observatory','kind':'place','file_type':'document',
            'source_file':'source-0001.md','source_files':['source-0001.md','source-0002.md']},
        {'id':'grant','label':'Research grant','file_type':'document','source_file':'source-0002.md'}],
        'edges':[
            {'source':'eva','target':'observatory','relation':'maintains','confidence':'EXTRACTED',
                'source_file':'source-0001.md','reason':quote,'quote':quote},
            {'source':'eva','target':'observatory','relation':'visits','confidence':'INFERRED',
                'source_file':'source-0001.md','quote':'An invented visit absent from the source.'},
            {'source':'observatory','target':'eva','relation':'maintained_by','confidence':'EXTRACTED',
                'source_file':'source-0001.md','evidence':[{'quote':quote}]},
            {'source':'grant','target':'observatory','relation':'funds','confidence':'EXTRACTED',
                'source_file':'source-0002.md','quote':funding_quote}],
        'hyperedges':[{'id':'project','label':'Observatory project','nodes':['eva','observatory','grant'],
            'relation':'participate_in','source_file':'source-0001.md'}]}
    raw_results=[]
    original_load=adapter.load_graph

    def capture_output(path,workspace):
        raw=original_load(path,workspace)
        raw_results.append(raw)
        return raw

    monkeypatch.setattr(adapter,'load_graph',capture_output)
    with FixtureServer(graph=response) as provider:
        pid=prepare(client,app)
        app.state.runner.clients_factory=Clients
        settings=fixture_settings().model_copy(update={'base_url':provider.url})
        app.state.store.set_settings(settings.model_dump())
        job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
        result=wait_for_job(client,job['id'])
        assert result['state']=='completed',result
        project=client.get('/api/projects/'+pid).json()
        graph=project['graph'];nodes={n['id']:n for n in graph['nodes']}
        edges={(e['source'],e['target'],e['relation']):e for e in graph['edges']}
        sources={s['title']:s for s in project['sources']}
        assert nodes['eva']['label']=='Éva' and nodes['eva']['kind']=='person'
        assert nodes['eva']['description']==quote
        assert nodes['eva']['source_ids']==[sources['Operations']['id']]
        assert set(nodes['observatory']['source_ids'])=={sources['Operations']['id'],sources['Funding']['id']}
        assert nodes['grant']['source_ids']==[sources['Funding']['id']]
        assert set(edges)=={('eva','observatory','maintains'),('eva','observatory','visits'),
            ('observatory','eva','maintained_by'),('grant','observatory','funds')}
        assert edges['eva','observatory','maintains']['description']==quote
        assert edges['eva','observatory','visits']['evidence']==[]
        for key,source_title,expected in [
            (('eva','observatory','maintains'),'Operations',quote),
            (('observatory','eva','maintained_by'),'Operations',quote),
            (('grant','observatory','funds'),'Funding',funding_quote)]:
            evidence=edges[key]['evidence']
            assert len(evidence)==1 and evidence[0]['verified'] is True
            assert evidence[0]['source_id']==sources[source_title]['id']
            assert evidence[0]['quote']==expected
            assert sources[source_title]['text'][evidence[0]['start']:evidence[0]['end']]==expected
        assert all(item['status']=='imported' for item in [*nodes.values(),*edges.values()])
        assert len(raw_results)==1 and raw_results[0]['multigraph'] is True
        assert 'edges' in raw_results[0]
        assert graph['coverage']['runtime_version']==PINNED_VERSION
        assert graph['coverage']['hyperedge_count']==1
        assert any('pairwise edges' in warning for warning in graph['warnings'])
        assert graph['coverage']['model_requests']==project['usage']['calls']==len(provider.requests)>0
        assert all(r['model']=='extract-fixture' and r['reasoning_effort']=='high' for r in provider.requests)
        assert all('voice sample' not in str(r).lower() for r in provider.requests)
        assert app.state.store.settings()==settings.model_dump()


@pytest.mark.parametrize('behavior',['malformed','error'])
def test_failed_extraction_keeps_prior_project(client,app,behavior):
    class Failed(FixtureClients):pass
    Failed.behavior=behavior
    pid=prepare(client,app,Failed)
    p=app.state.store.get(pid)
    p.graph=Graph(nodes=[Node(id='prior',label='Prior graph')])
    app.state.store.save(p,p.version)
    before=app.state.store.get(pid);settings=app.state.store.settings()
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    result=wait_for_job(client,job['id'])
    assert result['state']=='failed',result
    after=app.state.store.get(pid)
    assert after.graph==before.graph and after.sources==before.sources
    assert after.draft==before.draft and app.state.store.settings()==settings


def test_previous_release_data_has_compatible_defaults():
    p=Project.model_validate({'id':'old','title':'Existing project','graph':{'nodes':[{'id':'n','label':'Existing'}]}})
    assert p.graph.nodes[0].source_ids==[]
    settings=Settings.model_validate({'provider':'codex','extraction_reasoning_effort':'high'})
    assert settings.graphify_timeout_seconds==1200


def test_cancel_running_graphify_job(client,app,monkeypatch):
    import graphpaper.graphify_adapter as adapter
    original_owner=adapter.OwnedProcess
    owners=[]
    class ObservedOwner(original_owner):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs);owners.append(self)
    monkeypatch.setattr(adapter,'OwnedProcess',ObservedOwner)
    class Slow(FixtureClients):behavior='slow'
    pid=prepare(client,app,Slow)
    before=app.state.store.get(pid)
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    # Wait for actual inference readiness, not a fixed cold-start assumption.
    # Fail immediately with the backend error if startup fails.
    ready_deadline=time.monotonic()+60
    while not Slow.entered.wait(.1):
        startup=client.get('/api/jobs/'+job['id']).json()
        assert startup['state'] in {'queued','running'},startup
        assert time.monotonic()<ready_deadline, startup

    response=client.post('/api/jobs/'+job['id']+'/cancel')
    assert response.status_code==200
    result=wait_for_job(client,job['id'],15)
    assert result['state']=='cancelled',result
    assert owners and all(owner.proc.poll() is not None for owner in owners)
    after=app.state.store.get(pid)
    assert after.graph==before.graph and after.sources==before.sources


def test_total_extraction_timeout_is_effective(client,app,monkeypatch):
    import graphpaper.graphify_adapter as adapter
    original_scope=adapter.JobScope
    monkeypatch.setattr(adapter,'JobScope',lambda parent,seconds:original_scope(parent,.3))
    pid=prepare(client,app)
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    result=wait_for_job(client,job['id'],15)
    assert result['state']=='failed' and 'timeout' in result['error'].lower(),result
    assert app.state.store.get(pid).graph.nodes==[]


def test_missing_backend_does_not_change_the_existing_graph(client,app,tmp_path):
    pid=prepare(client,app)
    settings=fixture_settings().model_copy(update={'graphify_executable':str(tmp_path/'not-installed.exe')})
    app.state.store.set_settings(settings.model_dump())
    p=app.state.store.get(pid);p.graph=Graph(nodes=[Node(id='prior',label='Prior graph')]);app.state.store.save(p,p.version)
    before=app.state.store.get(pid)
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    result=wait_for_job(client,job['id'],15)
    assert result['state']=='failed'
    assert app.state.store.get(pid).graph==before.graph
    assert app.state.store.settings()==settings.model_dump()


def test_public_console_entry_point_as_custom_runtime(client,app):
    from pathlib import Path
    import os,sys,sysconfig
    pid=prepare(client,app)
    executable=Path(sysconfig.get_path('scripts'))/('graphify.exe' if os.name=='nt' else 'graphify')
    assert executable.is_file()
    settings=fixture_settings().model_copy(update={'graphify_executable':str(executable)})
    app.state.store.set_settings(settings.model_dump())
    job=client.post('/api/projects/'+pid+'/jobs',json={'action':'graph'}).json()
    result=wait_for_job(client,job['id'])
    assert result['state']=='completed',result
    p=client.get('/api/projects/'+pid).json()
    assert p['graph']['coverage']['runtime_selection']=='custom'
    assert p['graph']['nodes'] and p['graph']['coverage']['model_requests']>0
