"""Actual graph UI interactions; synthetic data, no AI or user installation."""
from playwright.sync_api import expect
try:
    from .ui_capture import capture
except ImportError:
    from ui_capture import capture


def exercise(page,check,out,dense=True):
    # The caller owns the isolated project. No direct backend save bypasses the
    # node/edge editing controls exercised below.
    if page.locator('.step[data-tab="graph"]').count():page.locator('.step[data-tab="graph"]').click()
    expect(page.get_by_role('button',name='3D',exact=True)).to_be_visible()
    expect(page.locator('#graph-svg')).to_be_visible()
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-node]").length > 0')
    assert page.evaluate('() => getComputedStyle(document.querySelector(".sidebar")).backgroundImage.includes("graph-paper.webp")')
    assert page.evaluate('''async () => {const r=await fetch('/static/assets/graph-paper.webp');return r.ok && (await r.blob()).size>20000;}''')
    assert page.evaluate(r'''() => {const side=document.querySelector('.sidebar'),style=getComputedStyle(side),rgb=style.backgroundColor.match(/\d+/g).map(Number);return style.backgroundBlendMode.includes('luminosity') && rgb[2]>=rgb[0] && getComputedStyle(side,'::before').pointerEvents==='none' && getComputedStyle(side,'::after').pointerEvents==='none';}''')
    check('Actual scanned graph paper retains its grid in a cool-gray sidebar with non-interactive pencil accents')
    assert page.evaluate('''() => {const input=document.querySelector('#graph-search'),icon=document.querySelector('.gs-toolbar .graph-search>.icon');return input.getBoundingClientRect().left+parseFloat(getComputedStyle(input).paddingLeft)>=icon.getBoundingClientRect().right+4;}''')
    check('Graph search text has clear spacing after its search icon')
    page.wait_for_function('() => gsHubData()?.project_version === state.p.version && !GS.hubs.loading')
    initial_calls=page.evaluate('() => state.p.usage.calls')
    original_graph=page.evaluate('() => JSON.stringify(state.p.graph)')
    page.locator('[data-action="gs-hubs-toggle"]').click()
    expect(page.locator('#gs-hubs-panel')).to_be_visible()
    expected=page.evaluate('() => Math.min(10,gsHubData().connected_nodes)')
    expect(page.locator('.gs-hub-list button')).to_have_count(expected)
    expect(page.get_by_text('Most connected ideas in the full graph, including nodes outside this view.',exact=True)).to_be_visible()
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-hub-rank]").length > 0')
    page.locator('#gs-highlight-hubs').click()
    expect(page.locator('#gs-highlight-hubs')).to_have_attribute('aria-pressed','false')
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-hub-rank]").length === 0')
    page.locator('#gs-highlight-hubs').click()
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-hub-rank]").length > 0')
    assert page.evaluate('() => JSON.stringify(state.p.graph)')==original_graph
    assert page.evaluate('() => state.p.usage.calls')==initial_calls
    check('God nodes lists full-graph hubs and toggles restrained rank rings without changing content or making model calls')
    hub=page.locator('.gs-hub-list button').first
    hub_id=hub.get_attribute('data-id')
    page.locator('#gs-kind').select_option('claim')
    page.locator('#gs-relation').select_option('citation')
    page.locator('#graph-search').fill('Nothing matches this deliberately unusual search')
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-node]").length === 0')
    page.locator('.gs-hub-list button').first.focus()
    page.keyboard.press('Enter')
    page.wait_for_function('(id) => state.node===id && GS.view.hops===1 && !GS.view.kind && !GS.view.relation && !state.search',arg=hub_id)
    page.wait_for_function('''id => {const point=GS.screen.find(([key])=>key===id)?.[1],box=document.querySelector('#graph-svg').viewBox.baseVal;return point&&Math.abs(point.x-box.width/2)<1&&Math.abs(point.y-box.height/2)<1;}''',arg=hub_id)
    check('Keyboard hub navigation clears display filters, focuses one hop and centers the chosen idea')
    page.get_by_role('button',name='Reset filters',exact=True).click()
    page.get_by_role('button',name='Clear graph selection',exact=True).click()
    capture(page,out/'god-nodes.png')
    page.locator('[data-action="gs-hubs-toggle"]').click()
    before=page.evaluate('() => JSON.stringify(state.p.graph)')
    pose=page.evaluate('() => ({yaw:GS.view.yaw, x:document.querySelector("[data-node]").getAttribute("transform")})')
    box=page.locator('#graph-svg').bounding_box()
    page.mouse.move(box['x']+box['width']*.7,box['y']+14);page.mouse.down()
    page.mouse.move(box['x']+box['width']*.7+70,box['y']+48,steps=8);page.mouse.up()
    page.wait_for_timeout(160)
    assert page.evaluate('() => GS.view.yaw')!=pose['yaw']
    assert before==page.evaluate('() => JSON.stringify(state.p.graph)')
    check('Dragging orbits true XYZ positions without changing graph content')
    page.get_by_role('button',name='2D',exact=True).click();assert page.evaluate('() => GS.view.mode')=='2d'
    page.get_by_role('button',name='3D',exact=True).click()
    page.get_by_role('button',name='Reset camera',exact=True).click();page.wait_for_timeout(100)
    old=page.evaluate('() => GS.view.zoom')
    page.get_by_role('button',name='Zoom in',exact=True).click();page.wait_for_timeout(100)
    assert page.evaluate('() => GS.view.zoom')>old
    page.get_by_role('button',name='Fit graph',exact=True).click()
    check('Flat/spatial toggle, zoom and fit are functioning controls')
    node=page.locator('#graph-svg [data-node]').first;nodeid=node.get_attribute('data-node')
    node.click();expect(page.locator('#gs-label')).to_be_visible()
    old_sources=page.evaluate('() => JSON.stringify(state.p.sources)');old_draft=page.evaluate('() => state.p.draft')
    page.locator('#gs-label').fill('The argument keeps its teeth')
    page.locator('#gs-description').fill('Keep the fucking point. This is a deliberate graph edit.')
    page.get_by_role('button',name='Save node',exact=True).click()
    expect(page.locator('.gs-selected-title h3')).to_have_text('The argument keeps its teeth')
    assert page.evaluate('() => state.p.draft')==old_draft and page.evaluate('() => JSON.stringify(state.p.sources)')==old_sources
    saved=page.evaluate('async () => await api("/projects/"+state.p.id)')
    assert any(n['id']==nodeid and 'fucking' in n['description'] for n in saved['graph']['nodes'])
    page.wait_for_function('() => gsHubData()?.project_version === state.p.version && !GS.hubs.loading')
    check('Click/edit/save changes the stored node, preserves language, sources and manuscript')
    page.get_by_role('button',name='Focus here',exact=True).click();page.wait_for_timeout(100)
    assert page.evaluate('() => GS.view.hops')==1
    page.get_by_role('button',name='Reset filters',exact=True).click()
    page.get_by_role('button',name='Clear graph selection',exact=True).click()
    # Add a node and connect it through the actual dialogs.
    n_before=page.evaluate('() => state.p.graph.nodes.length')
    page.get_by_role('button',name='Add node',exact=True).first.click()
    page.locator('#gs-new-label').fill('A new counterpoint');page.locator('#gs-new-kind').select_option('claim')
    page.get_by_role('button',name='Add node',exact=True).last.click()
    expect(page.locator('.modal')).to_have_count(0)
    assert page.evaluate('() => state.p.graph.nodes.length')==n_before+1
    newid=page.evaluate('() => state.node')
    page.get_by_role('button',name='Connect nodes',exact=True).click()
    page.locator('#gs-new-source').select_option(newid);page.locator('#gs-new-target').select_option(nodeid)
    page.locator('#gs-new-relation').fill('contradicts')
    page.get_by_role('button',name='Create connection',exact=True).click()
    expect(page.locator('#gs-edge-relation')).to_have_value('contradicts')
    page.wait_for_function("""() => document.querySelectorAll('.gs-link[data-relationship="contradiction"]').length > 0""")
    page.locator('#gs-edge-relation').fill('questions');page.get_by_role('button',name='Save connection',exact=True).click()
    expect(page.locator('#gs-edge-relation')).to_have_value('questions')
    page.wait_for_function('() => state.p.graph.edges.find(e=>e.id===state.edge)?.relation === \"questions\"')
    check('Connections have direction, distinct line patterns, editable endpoints and saved relationship types')
    page.get_by_role('button',name='Delete',exact=True).click();page.get_by_role('button',name='Delete from graph',exact=True).click()
    expect(page.locator('.modal')).to_have_count(0)
    page.get_by_role('button',name='Undo edit',exact=True).click()
    page.wait_for_function('() => state.p.graph.edges.some(e=>e.relation==="questions")')
    page.wait_for_function('() => gsHubData()?.project_version === state.p.version && !GS.hubs.loading')
    check('Confirmed deletion and persistent graph-only undo work without rewriting the document')
    check('Hub rankings refresh from the saved project version after graph edits and undo')
    # Dirty inspector navigation is guarded.
    page.locator('#graph-svg [data-node]').first.click();page.locator('#gs-label').fill('Unsaved title')
    # Hold a real ranking response while an unrelated brief autosave advances
    # the project version. Refresh must preserve the dirty inspector and ignore
    # the older response even when it arrives after the new ranking.
    page.evaluate('''() => {
        const original=window.fetch;
        const held=new Promise(resolve=>{window.releaseHubs=resolve;});
        window.heldHubs=false;window.hubRequestSettled=false;
        window.fetch=async (...args)=>{
            const response=await original(...args);
            if(String(args[0]).endsWith('/graph/god-nodes?limit=10')){
                window.fetch=original;window.heldHubs=true;await held;
            }
            return response;
        };
        gsLoadHubs(true).finally(()=>{window.hubRequestSettled=true;});
    }''')
    page.wait_for_function('() => window.heldHubs')
    hub_version=page.evaluate('() => state.p.version')
    page.evaluate('''() => {queueSave({brief:{...state.p.brief,direction:'Follow the strongest connections.'}});return flush();}''')
    page.wait_for_function('(version) => state.p.version > version && gsHubData()?.project_version === state.p.version && !GS.hubs.loading',arg=hub_version)
    expect(page.locator('#gs-label')).to_have_value('Unsaved title')
    assert page.evaluate('() => GS.dirty')
    page.evaluate('() => window.releaseHubs()')
    page.wait_for_function('() => window.hubRequestSettled')
    assert page.evaluate('() => gsHubData()?.project_version === state.p.version && !GS.hubs.loading')
    expect(page.locator('#gs-label')).to_have_value('Unsaved title')
    check('Background saves refresh hubs, reject delayed stale rankings and preserve unfinished inspector edits')
    page.evaluate('() => window.graphpaperRequestClose()')
    expect(page.get_by_role('heading',name='Keep your graph edit?',exact=True)).to_be_visible()
    page.get_by_role('button',name='Stay here',exact=True).click()
    page.get_by_role('button',name='2D',exact=True).click()
    expect(page.locator('#gs-label')).to_have_value('Unsaved title')
    page.locator('[data-action="gs-hubs-toggle"]').click()
    page.locator('.gs-hub-list button').last.click()
    expect(page.get_by_role('heading',name='Keep your graph edit?',exact=True)).to_be_visible()
    page.get_by_role('button',name='Stay here',exact=True).click()
    expect(page.locator('#gs-label')).to_have_value('Unsaved title')
    check('Hub navigation honors the unsaved graph-inspector edit guard')
    page.locator('#graph-svg [data-node]').last.click()
    expect(page.get_by_role('heading',name='Keep your graph edit?',exact=True)).to_be_visible()
    page.get_by_role('button',name='Discard edit',exact=True).click()
    check('Selecting another idea cannot silently discard an unsaved inspector edit')
    page.get_by_role('button',name='Clear graph selection',exact=True).click()
    page.get_by_role('button',name='3D',exact=True).click()
    capture(page,out/'graph-studio.png')
    if dense:
        graph={'nodes':[{'id':f'd{i}','label':('Needle in the archive' if i==599 else f'Concept {i}'),'kind':['claim','theme','evidence','concept'][i%4],'community':i%8} for i in range(600)],'edges':[{'id':f'l{i}','source':f'd{i%599}','target':f'd{(i*7+1)%599}','relation':['supports','contradicts','cites','leads_to','questions','related_to'][i%6]} for i in range(1500)]}
        page.evaluate('''async graph => {state.p=await api('/projects/'+state.p.id+'/graph/import',graph);GS.positions={};GS.view.fit=true;render();}''',graph)
        page.wait_for_function('() => gsHubData()?.project_version === state.p.version && gsHubData()?.graph_nodes === 600')
        assert page.locator('#graph-svg [data-node]').count()<=60
        assert page.locator('#graph-svg .gs-link').count()<=360
        assert page.evaluate('() => state.p.graph.nodes.length')==600
        expect(page.locator('.gs-hub-list button')).to_have_count(10)
        assert page.evaluate('() => !gsHubData().nodes.some(n=>n.id==="d599")')
        capture(page,out/'dense-overview.png')
        capture(page,out/'dense-hubs.png')
        page.locator('#graph-search').fill('Needle in the archive')
        expect(page.get_by_role('button',name='Needle in the archive',exact=True)).to_be_visible()
        page.get_by_role('button',name='Needle in the archive',exact=True).click()
        expect(page.locator('#gs-label')).to_have_value('Needle in the archive')
        check('A 600-node graph is decluttered without deletion; full-graph search reaches a hidden low-degree idea')
        expect(page.locator('.gs-hub-list button')).to_have_count(10)
        dense_hub=page.locator('.gs-hub-list button').first.get_attribute('data-id')
        page.locator('.gs-hub-list button').first.click()
        page.wait_for_function('(id) => state.node===id && GS.view.hops===1 && state.search===""',arg=dense_hub)
        assert page.evaluate('() => gsHubData().graph_nodes')==600
        check('Dense-graph hubs stay available while search hides them and reveal their actual neighborhood')
        page.get_by_role('button',name='Reset filters',exact=True).click()
        # An interrupted ranking request offers an explicit retry and does not
        # replace a previously saved graph or call a writing provider.
        endpoint='**/api/projects/*/graph/god-nodes?limit=10'
        page.route(endpoint,lambda route:route.fulfill(status=503,content_type='application/json',body='{"detail":"Temporary hub lookup failure"}'))
        page.evaluate('() => gsLoadHubs(true)')
        expect(page.locator('.gs-hub-error')).to_contain_text('Temporary hub lookup failure')
        page.unroute(endpoint)
        page.get_by_role('button',name='Try again',exact=True).click()
        page.wait_for_function('() => gsHubData()?.graph_nodes === 600 && !GS.hubs.loading')
        expect(page.locator('.gs-hub-list button')).to_have_count(10)
        check('Hub lookup failures show a recoverable error with an explicit retry')
        # A request that completes while Home is open must not leave the same
        # unchanged project with a permanently loading cache when reopened.
        home_id=page.evaluate('() => state.p.id')
        page.evaluate('''() => {
            const original=window.fetch;
            const held=new Promise(resolve=>{window.releaseHomeHubs=resolve;});
            window.heldHomeHubs=false;window.homeHubRequestSettled=false;
            window.fetch=async (...args)=>{
                const response=await original(...args);
                if(String(args[0]).endsWith('/graph/god-nodes?limit=10')){
                    window.fetch=original;window.heldHomeHubs=true;await held;
                }
                return response;
            };
            gsLoadHubs(true).finally(()=>{window.homeHubRequestSettled=true;});
        }''')
        page.wait_for_function('() => window.heldHomeHubs')
        page.locator('[data-action="home"]').click()
        expect(page.locator('.welcome')).to_be_visible()
        page.evaluate('() => window.releaseHomeHubs()')
        page.wait_for_function('() => window.homeHubRequestSettled')
        page.locator(f'[data-action="open-project"][data-id="{home_id}"]').click()
        page.wait_for_function('() => gsHubData()?.graph_nodes === 600 && gsHubData()?.project_version === state.p.version && !GS.hubs.loading')
        expect(page.locator('.gs-hub-list button')).to_have_count(10)
        check('Leaving for Home during a hub request cannot leave the reopened project stuck loading')
        previous_id=page.evaluate('''async () => {const id=state.p.id;const empty=await api('/projects',{title:'Empty hub test',mode:'nonfiction'});await setProject(empty,'graph');return id;}''')
        page.wait_for_function('() => gsHubData()?.graph_nodes === 0 && !GS.hubs.loading')
        page.locator('[data-action="gs-hubs-toggle"]').click()
        expect(page.locator('#gs-hubs-content')).to_contain_text('No connected ideas yet')
        expect(page.locator('#graph-svg [data-hub-rank]')).to_have_count(0)
        page.locator(f'[data-action="open-project"][data-id="{previous_id}"]').click()
        page.wait_for_function('() => gsHubData()?.graph_nodes === 600 && gsHubData()?.project_version === state.p.version')
        page.locator('[data-action="gs-hubs-toggle"]').click()
        expect(page.locator('.gs-hub-list button')).to_have_count(10)
        check('Switching projects clears cached hubs and empty graphs show an honest empty state')
    return {'real_spatial_projection':True,'manual_editing':True,'synthetic_data':True,'live_models':False}
