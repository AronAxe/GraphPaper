"""Agent discovery uses the same saved records and version-checked source import as the UI."""
import asyncio

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from .test_agent_mcp import loopback, parameters
from .test_discovery_integration import seeded


def test_agent_can_preview_configure_and_import_saved_research(app,loopback):
    p,_=seeded(app)

    async def flow():
        async with stdio_client(parameters(loopback,app.state.store.root)) as (read,write), ClientSession(read,write) as session:
            await session.initialize()
            tools={tool.name:tool for tool in (await session.list_tools()).tools}
            assert tools['read_discovery'].annotations.readOnlyHint
            assert not tools['configure_source_search'].annotations.readOnlyHint
            assert not tools['add_research_sources'].annotations.readOnlyHint
            assert 'source-search' in tools['start_job'].inputSchema['properties']['action']['enum']

            async def call(name,**arguments):
                result=await session.call_tool(name,arguments)
                assert not result.isError,result.content
                return result.structuredContent

            preview=await call('read_discovery',project_id=p.id,view='records',limit=1,abstract_chars=24)
            assert preview['records_total']==2 and preview['next_offset']==1
            row=preview['records'][0]
            assert row['abstract']==p.research.records[0].abstract[:24] and row['abstract_clipped']
            configured=await call('configure_source_search',project_id=p.id,version=p.version,
                question='A focused evidence question',databases=['openalex','pubmed'],open_access_only=True)
            assert configured['plan']['queries']==[] and configured['plan']['databases']==['openalex','pubmed']
            assert (await call('read_project',project_id=p.id))['brief']['direction']==p.brief.direction
            conflict=await session.call_tool('add_research_sources',{'project_id':p.id,'version':p.version,'record_ids':[row['id']]})
            assert conflict.isError and '409' in str(conflict.content)
            imported=await call('add_research_sources',project_id=p.id,version=configured['version'],record_ids=[row['id']])
            assert imported['source_count']==1 and imported['imported'][0]['content_scope']=='abstract'
            source=await call('read_source',project_id=p.id,source_id=imported['imported'][0]['source_id'])
            assert source['text']==p.research.records[0].abstract
            assert source['url']==p.research.records[0].metadata.url
            assert source['scholarly']['doi']==p.research.records[0].metadata.doi
            assert source['scholarly']['content_scope']=='abstract'
            overview=await call('read_discovery',project_id=p.id)
            assert overview['plan']['question']=='A focused evidence question'
            assert not overview['records'] and overview['discovery']['stale']
            assert not app.state.runner.jobs

    asyncio.run(flow())


def test_read_only_agent_cannot_configure_or_import_discovered_sources(app,loopback):
    async def flow():
        async with stdio_client(parameters(loopback,app.state.store.root,'--read-only')) as (read,write), ClientSession(read,write) as session:
            await session.initialize()
            names={tool.name for tool in (await session.list_tools()).tools}
            assert 'read_discovery' in names
            assert not {'configure_source_search','add_research_sources','start_job'} & names
    asyncio.run(flow())
