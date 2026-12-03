"""Shared source discovery and Science manuscript routes; no implicit model spending."""
from __future__ import annotations
from typing import Literal
from fastapi import Query, Request
from .science_models import ResearchPlan, ScholarlyMeta
from .science import record_source, mark_changed, readiness, research_fingerprint
from .ingest import digest
from .storage import Conflict
from .apa import markdown, citation_map


def install(app,store,vault,runner,settings):
    async def payload(request):
        value=await request.json()
        if not isinstance(value,dict):raise ValueError('Use a JSON object for this request.')
        return value

    def project(pid,version,*,science_only=False):
        if runner.active(pid):raise ValueError('Finish or cancel the active project job before changing the research workspace.')
        p=store.get(pid)
        if science_only and p.mode!='science':raise ValueError('This workspace belongs to a Science project.')
        if type(version) is not int or version!=p.version:raise Conflict('Read the current project version before saving research changes.')
        return p

    @app.get('/api/projects/{pid}/research/discovery')
    def discovery(pid:str,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),
                  view:Literal['overview','records','searches']='records',
                  decision:Literal['all','unscreened','include','exclude']='all'):
        p=store.get(pid)
        records=[r for r in p.research.records if decision=='all' or r.decision==decision]
        items=records if view=='records' else p.research.searches if view=='searches' else []
        end=min(offset+limit,len(items))
        return {'project_id':p.id,'project_version':p.version,'mode':p.mode,
                'plan':p.research.plan,'discovery':p.research.discovery,
                'records':items[offset:end] if view=='records' else [],'records_total':len(records),
                'searches':items[offset:end] if view=='searches' else [],'searches_total':len(p.research.searches),
                'next_offset':end if end<len(items) else None}

    @app.put('/api/projects/{pid}/research/plan')
    async def plan(pid:str,request:Request):
        raw=await payload(request)
        with runner.lock,store.lock:
            p=project(pid,raw.get('version',-1))
            proposed=ResearchPlan.model_validate(raw.get('plan',{}))
            search_fields=('question','queries','database_queries','databases','year_from','year_to',
                           'per_database','preprints','open_access_only','search_mode','inclusion','exclusion',
                           'population','intervention','comparator','outcomes')
            if any(getattr(proposed,key)!=getattr(p.research.plan,key) for key in search_fields):
                p.research.discovery['stale']=True
            p.research.plan=proposed
            if 'abstract' in raw:p.research.abstract=str(raw['abstract'])[:12000]
            if 'keywords' in raw:p.research.keywords=[str(x)[:100] for x in raw['keywords'][:12]]
            if p.mode=='science':p.brief.direction=p.research.plan.question
            mark_changed(p)
            return store.save(p,p.version)

    @app.post('/api/projects/{pid}/research/screen')
    async def screen(pid:str,request:Request):
        raw=await payload(request)
        with runner.lock,store.lock:
            p=project(pid,raw.get('version',-1))
            requested=raw.get('ids',[]);decision=raw.get('decision')
            if not isinstance(requested,list) or not requested or len(requested)>600 or any(not isinstance(ident,str) for ident in requested) or not isinstance(decision,str) or decision not in {'include','exclude','unscreened'}:
                raise ValueError('Select papers and a valid screening decision.')
            ids=set(requested)
            if not ids<={r.id for r in p.research.records}:raise ValueError('Unknown paper ID.')
            reason=str(raw.get('reason',''))[:3000]
            if decision=='exclude' and not reason.strip():raise ValueError('Record an exclusion reason for the search audit.')
            selected=[r for r in p.research.records if r.id in ids]
            # Validate the entire selection before changing any screening/source state.
            if decision=='include':
                if any(r.metadata.retracted for r in selected):raise ValueError('A selected paper is flagged retracted. Do not include it as supporting evidence.')
                source_ids={s.id for s in p.sources}
                additions=sum(r.source_id not in source_ids for r in selected)
                limit=600 if p.mode=='science' else 100
                if additions and len(p.sources)+additions>limit:
                    raise ValueError(f'This selection exceeds the {limit}-source project limit. Select fewer papers or use another project.')
            for r in p.research.records:
                if r.id not in ids:continue
                r.decision=decision;r.reason=reason
                if decision=='include':record_source(p,r)
            active_ids={r.source_id for r in p.research.records if r.decision=='include'}
            inactive={r.source_id for r in p.research.records if r.id in ids and r.decision!='include'}-active_ids
            for s in p.sources:
                if s.id in inactive:s.enabled=False
            mark_changed(p)
            if p.graph.nodes:p.graph.warnings=list(dict.fromkeys(p.graph.warnings+['Sources changed after research screening. Rebuild the graph.']))
            return store.save(p,p.version)

    @app.patch('/api/projects/{pid}/research/records/{rid}')
    async def update_record(pid:str,rid:str,request:Request):
        raw=await payload(request)
        with runner.lock,store.lock:
            p=project(pid,raw.get('version',-1));r=next((r for r in p.research.records if r.id==rid),None)
            if not r:raise ValueError('Paper not found.')
            if 'metadata' in raw:
                candidate=ScholarlyMeta.model_validate(raw['metadata'])
                candidate.retracted = candidate.retracted or r.metadata.retracted
                candidate.content_scope=r.metadata.content_scope
                candidate.metadata_sources=list(dict.fromkeys(r.metadata.metadata_sources+['author-corrected']))
                candidate.retrieved_at=r.metadata.retrieved_at
                if candidate!=r.metadata:p.research.discovery['stale']=True
                r.metadata=candidate
                if r.source_id:
                    s=next((s for s in p.sources if s.id==r.source_id),None)
                    if s:
                        s.scholarly=candidate.model_copy(deep=True)
                        s.title=candidate.title[:300]
                        s.author='; '.join(a.literal or (a.given+' '+a.family).strip() for a in candidate.authors)
                        s.published=str(candidate.year or '')
                        s.url=candidate.url
                        if candidate.retracted:
                            s.warnings=list(dict.fromkeys(s.warnings+['Retraction flag: do not treat this paper as supporting evidence. Its stored text and your screening decision are retained for review.']))
                        if p.graph.nodes:p.graph.warnings=list(dict.fromkeys(p.graph.warnings+['Sources changed after reference correction. Rebuild the graph.']))
            if 'reason' in raw:r.reason=str(raw['reason'])[:3000]
            if 'appraisal_note' in raw:r.appraisal['author_note']=str(raw['appraisal_note'])[:6000]
            mark_changed(p);return store.save(p,p.version)

    @app.post('/api/projects/{pid}/research/records/{rid}/attach')
    async def attach(pid:str,rid:str,request:Request):
        raw=await payload(request)
        with runner.lock,store.lock:
            p=project(pid,raw.get('version',-1));r=next((r for r in p.research.records if r.id==rid),None)
            source=next((s for s in p.sources if s.id==raw.get('source_id') and s.role=='evidence'),None)
            if not r or not source:raise ValueError('Select a paper and an existing evidence-role source.')
            if any(other.id != rid and other.source_id == source.id for other in p.research.records):raise ValueError('That source is already linked to a different paper. Upload the correct paper as a separate source.')
            if raw.get('confirm_identity') is not True:raise ValueError('Confirm that the uploaded text is this exact paper.')
            if type(raw.get('full_text',False)) is not bool:raise ValueError('Full-text confirmation must be true or false.')
            old_id=r.source_id;r.source_id=source.id;r.metadata.content_scope='full_text' if raw.get('full_text') else 'user_supplied'
            source.scholarly=r.metadata.model_copy(deep=True);source.enabled=r.decision=='include'
            if r.metadata.retracted:
                source.warnings=list(dict.fromkeys(source.warnings+['Retraction flag: do not treat this paper as supporting evidence. Its stored text and your screening decision are retained for review.']))
            r.appraisal={};r.appraisal_source_hash='';r.fulltext_error=''
            for s in p.sources:
                if s.id==old_id and old_id!=source.id and not any(o.source_id==old_id and o.decision=='include' for o in p.research.records):s.enabled=False
            p.research.discovery['stale']=True
            if p.graph.nodes:p.graph.warnings=list(dict.fromkeys(p.graph.warnings+['Sources changed after attaching paper text. Rebuild the graph.']))
            mark_changed(p);return store.save(p,p.version)

    @app.get('/api/projects/{pid}/research/readiness')
    def get_readiness(pid:str):
        p=store.get(pid)
        if p.mode!='science':raise ValueError('Not a Science project.')
        return readiness(p)

    @app.post('/api/projects/{pid}/research/confirm')
    async def confirm(pid:str,request:Request):
        raw=await payload(request)
        with runner.lock,store.lock:
            p=project(pid,raw.get('version',-1),science_only=True);allowed=readiness(p)['author_checks']
            checks=raw.get('checks',{})
            if set(checks)-set(allowed) or any(type(v)!=bool for v in checks.values()):raise ValueError('Invalid author confirmations.')
            p.research.acknowledgements=checks
            p.research.confirmation_hash=digest(research_fingerprint(p)+p.draft+p.research.abstract)
            return store.save(p,p.version)

    @app.get('/api/projects/{pid}/research/preview')
    def preview(pid:str):
        p=store.get(pid)
        return {'markdown':markdown(p),'citations':citation_map(p)}
