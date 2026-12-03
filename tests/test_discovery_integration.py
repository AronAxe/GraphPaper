"""Shared source discovery respects project boundaries, provenance and atomic imports."""
from __future__ import annotations

import sys
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from graphpaper.models import Graph, Node, Project, Settings, Source
from graphpaper.pipeline import Job
from graphpaper.science_models import ResearchPlan, ScholarlyMeta
from .science_fixtures import papers


def seeded(app, *, mode='nonfiction', sources=0):
    p=Project(mode=mode)
    p.brief.direction='The author’s distinct writing purpose.'
    p.research.records=papers()
    p.graph=Graph(nodes=[Node(id='test-node',label='Stored graph')])
    p.sources=[Source(id=f'S{i+1}',title=f'Uploaded source {i+1}',text=f'Original passage {i+1}') for i in range(sources)]
    app.state.store.create(p)
    return p,'/api/projects/'+p.id


@pytest.mark.parametrize('mode',['nonfiction','polemic','fiction','science'])
def test_discovery_plan_works_in_every_mode_without_changing_general_brief(client,app,mode):
    p,base=seeded(app,mode=mode)
    response=client.put(base+'/research/plan',json={'version':p.version,'plan':{
        'question':'Which memory experiments used delayed recall?',
        'databases':['openalex','pubmed'],'open_access_only':True,'search_mode':'semantic'}})
    assert response.status_code==200,response.text
    result=response.json()
    assert result['brief']['direction']==('Which memory experiments used delayed recall?' if mode=='science' else p.brief.direction)
    assert result['research']['plan']['databases']==['openalex','pubmed']
    assert result['sources']==[]
    assert result['usage']['calls']==0
    assert result['research']['discovery']['stale']
    assert client.put(base+'/research/plan',json={'version':p.version,'plan':{}}).status_code==409


@pytest.mark.parametrize('mode',['nonfiction','polemic','fiction','science'])
def test_imported_results_retain_metadata_and_scope_without_ai(client,app,mode):
    p,base=seeded(app,mode=mode)
    before=p.brief.direction
    result=client.post(base+'/research/screen',json={'version':p.version,'ids':[r.id for r in p.research.records],'decision':'include'})
    assert result.status_code==200,result.text
    current=result.json()
    assert [s['id'] for s in current['sources']]==['S1','S2']
    assert current['sources'][0]['scholarly']['doi']==p.research.records[0].metadata.doi
    assert current['sources'][0]['scholarly']['content_scope']=='abstract'
    assert current['sources'][0]['text']==p.research.records[0].abstract
    assert current['brief']['direction']==before and current['usage']['calls']==0
    assert any('Sources changed' in warning for warning in current['graph']['warnings'])
    assert [r['source_id'] for r in current['research']['records']]==['S1','S2']


def test_selected_import_is_atomic_for_retraction_and_unknown_ids(client,app):
    p,base=seeded(app)
    p.research.records[1].metadata.retracted=True
    p=app.state.store.save(p,p.version)
    for ids in ([r.id for r in p.research.records],[p.research.records[0].id,'missing-paper']):
        result=client.post(base+'/research/screen',json={'version':p.version,'ids':ids,'decision':'include'})
        assert result.status_code==400
        current=app.state.store.get(p.id)
        assert current.version==p.version and not current.sources
        assert all(r.decision=='unscreened' and not r.source_id for r in current.research.records)


def test_source_limit_preflight_keeps_all_selected_records_unimported(client,app):
    p,base=seeded(app,sources=99)
    result=client.post(base+'/research/screen',json={'version':p.version,'ids':[r.id for r in p.research.records],'decision':'include'})
    assert result.status_code==400 and '100-source' in result.text
    current=app.state.store.get(p.id)
    assert len(current.sources)==99 and current.version==p.version
    assert all(r.decision=='unscreened' for r in current.research.records)
    body={'version':p.version,'ids':[p.research.records[0].id],'decision':'include'}
    current=client.post(base+'/research/screen',json=body).json()
    assert len(current['sources'])==100
    body['version']=current['version']
    again=client.post(base+'/research/screen',json=body)
    assert again.status_code==200 and len(again.json()['sources'])==100


def test_science_retains_600_source_limit(client,app):
    p,base=seeded(app,mode='science',sources=599)
    result=client.post(base+'/research/screen',json={'version':p.version,'ids':[r.id for r in p.research.records],'decision':'include'})
    assert result.status_code==400 and '600-source' in result.text
    assert len(app.state.store.get(p.id).sources)==599


def test_discovery_read_is_paginated_and_has_no_job_or_spend(client,app):
    p,base=seeded(app)
    result=client.get(base+'/research/discovery?limit=1').json()
    assert result['project_version']==p.version and result['records_total']==2
    assert len(result['records'])==1 and result['next_offset']==1
    assert result['records'][0]['abstract']==p.research.records[0].abstract
    assert not app.state.runner.jobs
    second=client.get(base+'/research/discovery?offset=1&limit=1').json()
    assert second['next_offset'] is None
    assert second['records'][0]['id']!=result['records'][0]['id']
    assert client.get(base+'/research/discovery?view=overview').json()['records']==[]
    assert client.get(base+'/research/discovery?limit=101').status_code==422
    assert client.get(base+'/research/discovery?offset=-1').status_code==422


def test_shared_discovery_keeps_auth_and_science_submission_boundaries(client,app):
    p,base=seeded(app)
    with TestClient(app) as unauthenticated:
        assert unauthenticated.get(base+'/research/discovery').status_code==403
    assert client.get(base+'/research/discovery',headers={'Origin':'https://external.example'}).status_code==403
    assert client.get(base+'/research/readiness').status_code==400
    assert client.post(base+'/research/confirm',json={'version':p.version,'checks':{}}).status_code==400
    job=Job(p.id,'source-search')
    app.state.runner.jobs[job.id]=job
    assert client.put(base+'/research/plan',json={'version':p.version,'plan':{}}).status_code==400
    assert client.get(base+'/research/discovery').status_code==200
    app.state.runner.jobs.pop(job.id)


def test_general_project_can_correct_reference_and_attach_uploaded_text(client,app):
    p,base=seeded(app,sources=1)
    metadata=p.research.records[0].metadata.model_dump()
    metadata['journal']='Author-corrected journal'
    r=client.patch(base+'/research/records/'+p.research.records[0].id,json={'version':p.version,'metadata':metadata})
    assert r.status_code==200
    current=r.json()
    attached=client.post(base+'/research/records/'+p.research.records[0].id+'/attach',json={
        'version':current['version'],'source_id':'S1','confirm_identity':True,'full_text':True})
    assert attached.status_code==200
    current=attached.json()
    assert current['sources'][0]['scholarly']['journal']=='Author-corrected journal'
    assert current['research']['records'][0]['metadata']['content_scope']=='full_text'
    assert not current['sources'][0]['enabled']


def test_openalex_key_uses_existing_vault_and_never_appears_in_project(client,app,monkeypatch):
    monkeypatch.delenv('OPENALEX_API_KEY',raising=False)
    result=client.put('/api/settings',json={'remember_keys':False,'api_keys':{'openalex':'fixture-private-key'}})
    assert result.status_code==200 and result.json()['keys']['openalex']
    assert 'fixture-private-key' not in result.text
    assert app.state.vault.get('openalex')=='fixture-private-key'
    p,base=seeded(app)
    assert 'fixture-private-key' not in client.get(base).text
    result=client.put('/api/settings',json={'remember_keys':False,'api_keys':{'openalex':''}})
    assert result.status_code==200 and not result.json()['keys']['openalex']


def test_scholarly_model_bounds_and_backward_compatible_defaults():
    meta=ScholarlyMeta(title='An existing paper')
    assert meta.open_access is None and meta.citations is None and not meta.keywords
    assert 'openalex' in ResearchPlan().databases
    with pytest.raises(ValidationError):ScholarlyMeta(title='Too many keywords',keywords=['x']*101)
    with pytest.raises(ValidationError):ScholarlyMeta(title='Invalid count',citations=-1)
    with pytest.raises(ValidationError):ResearchPlan(search_mode='unsupported')


def test_manuscript_metadata_edits_do_not_invalidate_current_discovery(client,app):
    p,base=seeded(app,mode='science')
    p.research.discovery={'stale':False,'status':'completed'}
    p=app.state.store.save(p,p.version)
    plan=p.research.plan.model_dump()
    plan['author_names']='An author'
    saved=client.put(base+'/research/plan',json={'version':p.version,'plan':plan}).json()
    assert saved['research']['discovery']['stale'] is False
    plan['inclusion']='Randomized experiments'
    saved=client.put(base+'/research/plan',json={'version':saved['version'],'plan':plan}).json()
    assert saved['research']['discovery']['stale'] is True


@pytest.mark.parametrize('action',['source-search','source-smart-search','source-plan','source-rank','source-fulltext'])
def test_generic_job_dispatch_accepts_every_project_without_writer_setup(client,app,monkeypatch,action):
    import graphpaper
    calls=[]
    def search(p,c,s,j,smart=False):calls.append(('search',smart));p.research.discovery={'tested':action}
    def plan(p,c,j):calls.append(('plan',False))
    def rank(p,c,j):calls.append(('rank',False))
    def fulltext(p,c,s,j):calls.append(('fulltext',False))
    module=SimpleNamespace(search_sources=search,plan_sources=plan,rank_sources=rank)
    monkeypatch.setitem(sys.modules,'graphpaper.discovery',module)
    monkeypatch.setattr(graphpaper,'discovery',module,raising=False)
    monkeypatch.setattr('graphpaper.science.fetch_fulltexts',fulltext)
    app.state.store.set_settings(Settings(model='',allow_cloud=False,jev_provider='off').model_dump())
    p,base=seeded(app)
    submitted=client.post(base+'/jobs',json={'version':p.version,'action':action})
    assert submitted.status_code==200,submitted.text
    for _ in range(100):
        job=client.get('/api/jobs/'+submitted.json()['id']).json()
        if job['state'] not in {'queued','running'}:break
        time.sleep(.02)
    assert job['state']=='completed',job
    assert calls and job['usage']['calls']==0
    assert app.state.store.get(p.id).brief.direction==p.brief.direction
