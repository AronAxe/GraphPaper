"""Independent regressions for search orchestration, context and publication scope."""
from __future__ import annotations

import copy
import json
import time

import httpx
import pytest

from graphpaper.discovery import rank_sources, search_sources
from graphpaper.models import Project, Settings
from graphpaper.pipeline import Job, build_graph, source_pack
from graphpaper.providers import Clients
from graphpaper.science import record_source
from graphpaper.science_models import ResearchPlan
from graphpaper.scholarly import stamp
from graphpaper.storage import Store
from .conftest import ScriptedClients
from .test_discovery_integration import seeded
from .test_source_discovery import Client, Scholar, paper, project, reset_scholar
from .test_system_one_workflow import answer


def test_current_provider_order_survives_an_older_library_in_different_order():
    p=project()
    p.research.plan.databases=['openalex']
    p.research.records=[paper(2),paper(1)]
    Scholar.rows=[paper(1),paper(2)]
    search_sources(p,Client(),None,Job(p.id,'source-search'))
    assert p.research.discovery['result_ids']==[paper(1).id,paper(2).id]
    assert p.research.searches[-1]['record_ids']==[paper(1).id,paper(2).id]
    assert [r.id for r in p.research.records]==[paper(2).id,paper(1).id]


def test_bounded_smart_shortlist_samples_each_provider_instead_of_only_the_first():
    p=project(per_database=100)
    p.research.plan.databases=['openalex','pubmed','semantic_scholar']
    class DistinctScholar(Scholar):
        def search(self,database,query,plan):
            offset={'openalex':0,'pubmed':1000,'semantic_scholar':2000}[database]
            rows=[paper(offset+i) for i in range(100)]
            return rows,{'database':database,'query':query,'requested_query':query,'total_hits':100,
                         'retrieved':100,'limit':100,'truncated':False,'searched_at':stamp(),'status':'ok','error':''}
    c=Client(Settings(allow_cloud=True,jev_provider='typesafe'))
    c.scholarly_factory=DistinctScholar
    search_sources(p,c,None,Job(p.id,'source-smart-search'),smart=True)
    relevance=next(call for call in c.calls if any(key.endswith('_relevance') for key in call[2]))
    nominated={row['id'] for row in relevance[1]['candidates']}
    assert len(nominated)==80
    for offset in (0,1000,2000):
        assert len(nominated & {paper(offset+i).id for i in range(100)})>=26
    assert p.research.discovery['result_count']==300
    assert all(r.decision=='unscreened' for r in p.research.records)


def test_changed_population_forces_a_new_context_specific_jev_assessment(tmp_path):
    p=project()
    p.research.records=[paper()]
    c=Client(Settings(allow_cloud=True,jev_provider='typesafe'))
    c.system_one_store=Store(tmp_path)
    rank_sources(p,c,Job(p.id,'source-rank'))
    old_hash=p.research.discovery['ranking'][paper().id]['assessment_hash']
    p.research.plan.population='Adults over 70'
    rank_sources(p,c,Job(p.id,'source-rank'))
    assert len(c.calls)==2
    assert c.calls[-1][1]['population']=='Adults over 70'
    assert p.research.discovery['ranking'][paper().id]['assessment_hash']!=old_hash


def test_followup_keeps_completed_judgments_when_no_budget_remains_for_new_papers():
    p=project()
    p.research.plan.databases=['openalex']
    class ExpandedScholar(Scholar):
        def search(self,database,query,plan):
            rows=[paper(1)] if plan.search_mode=='keywords' else [paper(1),paper(2)]
            return rows,{'database':database,'query':query,'requested_query':query,'total_hits':len(rows),
                         'retrieved':len(rows),'limit':plan.per_database,'truncated':False,
                         'searched_at':stamp(),'status':'ok','error':''}
    c=Client(Settings(allow_cloud=True,jev_provider='typesafe',max_calls=5))
    c.scholarly_factory=ExpandedScholar
    job=Job(p.id,'source-smart-search')
    c.job=job
    def judge(state,key,q):
        if 'coverage' in [item['id'] for item in state.get('candidates',[])]:
            job.usage['calls']=5
        return answer(q,.95)
    c.judge=judge
    search_sources(p,c,None,job,smart=True)
    rows=p.research.discovery['ranking']
    assert len(p.research.records)==2 and p.research.discovery['smart']['followup']['status']=='ran'
    assert rows[paper(1).id]['method']=='jev' and rows[paper(1).id]['relevance']==.95
    assert rows[paper(2).id]['method']=='unscored'
    assert p.research.discovery['smart']['assessed']==1
    assert any(receipt['status']=='budget_exhausted' for receipt in p.system_one['decisions'])


def test_smart_empty_success_can_try_one_meaning_search_without_writer():
    p=project()
    p.research.plan.databases=['openalex']
    class EmptyThenResult(Scholar):
        calls=[]
        def search(self,database,query,plan):
            self.calls.append(plan.search_mode)
            rows=[] if plan.search_mode=='keywords' else [paper(1)]
            return rows,{'database':database,'query':query,'requested_query':query,'total_hits':len(rows),
                         'retrieved':len(rows),'limit':plan.per_database,'truncated':False,
                         'searched_at':stamp(),'status':'ok','error':''}
    c=Client(Settings(allow_cloud=True,jev_provider='typesafe'),judge=lambda s,k,q:answer(q,.95))
    c.scholarly_factory=EmptyThenResult
    search_sources(p,c,None,Job(p.id,'source-smart-search'),smart=True)
    assert EmptyThenResult.calls==['keywords','semantic']
    assert len(p.research.records)==1
    assert all(call[0]=='decide' for call in c.calls)


def wait_job(client,ident):
    for _ in range(250):
        result=client.get('/api/jobs/'+ident).json()
        if result['state'] not in {'queued','running'}:
            return result
        time.sleep(.02)
    raise AssertionError('Discovery job did not finish')


@pytest.mark.parametrize('smart',[False,True])
def test_real_runner_discovery_uses_database_or_jev_only_without_writer_setup(client,app,smart):
    wire=[]
    def transport(request):
        wire.append(request)
        assert request.url.host=='api.typesafe.ai' and request.url.path=='/v1/systemone'
        payload=json.loads(request.content)
        assert 'questions' in payload and 'messages' not in payload
        return httpx.Response(200,json={'answers':{
            key:answer(q,.1 if key.endswith('different_terms') else .9)
            for key,q in payload['questions'].items()},'usage':{'input_tokens':100,'output_tokens':20,'cost':0.001}})
    class ActualClients(Clients):
        scholarly_factory=Scholar
        def __init__(self,settings,vault,job):
            super().__init__(settings,vault,job,transport=httpx.MockTransport(transport))
        def complete(self,*args,**kwargs):
            raise AssertionError('Neither basic nor smart source discovery may call a writer')
    app.state.runner.clients_factory=ActualClients
    app.state.vault.set('typesafe','fixture-key',False)
    app.state.store.set_settings(Settings(model='',allow_cloud=smart,jev_provider='typesafe').model_dump())
    p,base=seeded(app)
    p.research.plan=ResearchPlan(question='Memory and sleep',databases=['pubmed','openalex'])
    p.research.records=[]
    p=app.state.store.save(p,p.version)
    action='source-smart-search' if smart else 'source-search'
    response=client.post(base+'/jobs',json={'version':p.version,'action':action})
    assert response.status_code==200
    job=wait_job(client,response.json()['id'])
    assert job['state']=='completed',job
    current=app.state.store.get(p.id)
    assert current.research.records and not current.sources
    assert current.brief.direction==p.brief.direction and current.draft==p.draft
    assert current.research.discovery['mode']==('smart' if smart else 'basic')
    assert bool(wire)==smart
    assert job['usage']['calls']==len(wire)
    assert all(receipt['stage']=='JEV' for receipt in job['receipts'])


def test_real_runner_blank_topic_makes_no_database_or_ai_call(client,app):
    class NoModels(Clients):
        scholarly_factory=Scholar
        def complete(self,*args,**kwargs):raise AssertionError('No model expected')
        def decide(self,*args,**kwargs):raise AssertionError('No model expected')
    app.state.runner.clients_factory=NoModels
    p=Project()
    p.research.plan=ResearchPlan(question=' ',queries=[' '],databases=['pubmed'])
    app.state.store.create(p)
    response=client.post('/api/projects/'+p.id+'/jobs',json={'version':p.version,'action':'source-search'})
    job=wait_job(client,response.json()['id'])
    assert job['state']=='failed' and 'Enter a topic' in job['error']
    assert not Scholar.calls and job['usage']['calls']==0
    assert not app.state.store.get(p.id).research.records


def test_reference_corrections_mark_old_judgments_stale_and_reach_general_exports(client,app):
    p,base=seeded(app)
    r=p.research.records[0]
    r.decision='include'
    source=record_source(p,r)
    p.draft='An attributed finding. [S1]'
    p.research.discovery={'stale':False,'ranking':{r.id:{'method':'jev','relevance':.9}}}
    p=app.state.store.save(p,p.version)
    metadata=r.metadata.model_dump()
    metadata.update(title='Corrected paper title',year=2022,url='https://example.org/corrected')
    metadata['authors']=[{'family':'Changed','given':'Alex','literal':''}]
    updated=client.patch(base+'/research/records/'+r.id,json={'version':p.version,'metadata':metadata})
    assert updated.status_code==200
    current=updated.json()
    assert current['research']['discovery']['stale']
    assert current['sources'][0]['title']=='Corrected paper title'
    assert current['sources'][0]['published']=='2022' and current['sources'][0]['author']=='Alex Changed'
    assert current['sources'][0]['text']==source.text
    exported=client.get(base+'/export/md').text
    assert 'Corrected paper title' in exported and 'Alex Changed (2022)' in exported


@pytest.mark.parametrize('bad_version',[None,True,'0'])
def test_discovery_mutations_cannot_bypass_version_check_with_non_integer(client,app,bad_version):
    p,base=seeded(app)
    result=client.put(base+'/research/plan',json={'version':bad_version,'plan':{}})
    assert result.status_code==409
    assert app.state.store.get(p.id).version==p.version


def test_unconfirmed_text_attachment_is_not_mislabeled_full_text(client,app):
    p,base=seeded(app,sources=1)
    endpoint=base+'/research/records/'+p.research.records[0].id+'/attach'
    for identity,fulltext in [('false',True),(True,'false')]:
        result=client.post(endpoint,json={'version':p.version,'source_id':'S1','confirm_identity':identity,'full_text':fulltext})
        assert result.status_code==400
        assert app.state.store.get(p.id).version==p.version


def test_scope_and_retraction_travel_with_writer_passages_and_invalidate_native_cache(tmp_path):
    p=project('nonfiction')
    r=paper(1)
    r.decision='include'
    p.research.records=[r]
    source=record_source(p,r)
    c=ScriptedClients()
    store=Store(tmp_path)
    build_graph(p,c,store,Job(p.id,'graph'))
    first_extract=[call for call in c.calls if call[0]=='complete'][-1][2]
    assert 'SOURCE ACCESS:' in first_extract and '"content_scope": "abstract"' in first_extract
    assert any(evidence.verified for node in p.graph.nodes for evidence in node.evidence)
    source.scholarly.retracted=True
    source.warnings.append('Retraction reported by a research database.')
    build_graph(p,c,store,Job(p.id,'graph'))
    extracts=[call for call in c.calls if call[0]=='complete']
    assert len(extracts)==2
    assert '"retracted": true' in extracts[-1][2]
    passage=source_pack(p,'memory')['passages'][0]
    assert passage['content_scope']=='abstract' and passage['retracted']
    assert 'Retraction reported by a research database.' in passage['warnings']
