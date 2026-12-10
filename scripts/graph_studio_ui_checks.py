"""Actual graph UI interactions; synthetic data, no AI or user installation."""
from playwright.sync_api import expect
try:
    from .graph_map_ui_checks import exercise_map, open_connections
except ImportError:
    from graph_map_ui_checks import exercise_map, open_connections
try:
    from .ui_capture import capture
except ImportError:
    from ui_capture import capture


def assert_hub_painted(page,centered=False):
    """Check painted SVG geometry, not only renderer state or element counts."""
    result=page.evaluate('''centered => {
        const svg=document.querySelector('#graph-svg'),bounds=svg.getBoundingClientRect();
        const point=element=>new DOMPoint(0,0).matrixTransform(element.getScreenCTM());
        const inside=p=>p.x>=bounds.left+12&&p.x<=bounds.right-12&&p.y>=bounds.top+12&&p.y<=bounds.bottom-12;
        const ids=['hub',...Array.from({length:34},(_,i)=>'n'+i)],errors=[];
        const positions=new Map();
        const drawnEdges=new Map([...svg.querySelectorAll('.gs-link')].map(group=>[group.dataset.edgeId,group]));
        for(const id of ids){
            const node=svg.querySelector('[data-node="'+id+'"]');
            if(!node){errors.push('Missing node '+id);continue;}
            const p=point(node);positions.set(id,p);if(!inside(p))errors.push('Node outside canvas '+id);
        }
        for(let i=0;i<34;i++){
            // Import allocates fresh edge IDs. Resolve the saved relationship
            // by its exact endpoints, then inspect the path for that saved ID.
            const matches=state.p.graph.edges.filter(edge=>edge.source==='hub'&&edge.target==='n'+i);
            if(matches.length!==1){errors.push('Expected one stored relationship hub → n'+i);continue;}
            const edge=matches[0],name=edge.id+' (hub → n'+i+')',group=drawnEdges.get(edge.id),path=group?.querySelector('.graph-edge');
            if(edge.relation!==['supports','contradicts','cites'][i%3])errors.push('Unexpected stored relationship '+name);
            if(!path){errors.push('Missing relationship '+name);continue;}
            if(group.dataset.source!==edge.source||group.dataset.target!==edge.target)errors.push('Wrong rendered endpoints '+name);
            if(!group.classList.contains('active'))errors.push('Hub relationship not highlighted '+name);
            const length=path.getTotalLength(),matrix=path.getScreenCTM(),style=getComputedStyle(path);
            if(length<5||style.display==='none'||style.visibility!=='visible'||parseFloat(style.strokeWidth)<2.7||parseFloat(style.strokeOpacity)<.99)errors.push('Relationship not visibly painted '+name);
            const samples=[0,.25,.5,.75,1].map(f=>path.getPointAtLength(length*f).matrixTransform(matrix));
            if(samples.some(p=>!inside(p)))errors.push('Relationship outside canvas '+name);
            const source=positions.get('hub'),target=positions.get('n'+i);
            if(source&&Math.hypot(samples[0].x-source.x,samples[0].y-source.y)>26)errors.push('Detached source '+name);
            if(target&&Math.hypot(samples[4].x-target.x,samples[4].y-target.y)>26)errors.push('Detached target '+name);
        }
        if(centered){const hub=positions.get('hub');if(!hub||Math.abs(hub.x-(bounds.left+bounds.width/2))>1||Math.abs(hub.y-(bounds.top+bounds.height/2))>1)errors.push('Hub not centered');}
        return {errors,summary:document.querySelector('#graph-visibility').textContent};
    }''',centered)
    assert not result['errors'],result
    assert '34 of 34 connected ideas' in result['summary'],result
    assert '34 of 34 relationships shown' in result['summary'],result


def assert_graph_paint(page,selected=False):
    result=page.evaluate('''selected => {
        const errors=[],svg=document.querySelector('#graph-svg'),stage=svg.parentElement;
        const color=s=>{const values=s.match(/[\\d.]+/g)?.map(Number)||[];return values.length>=3?values.slice(0,3):[0,0,0];};
        const composite=(fg,bg,a)=>fg.map((v,i)=>v*a+bg[i]*(1-a));
        const luminance=rgb=>rgb.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
        const contrast=(a,b)=>{a=luminance(a);b=luminance(b);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);};
        const opacity=element=>{let alpha=1;for(let e=element;e&&e!==stage;e=e.parentElement){const s=getComputedStyle(e);alpha*=Number(s.opacity);if(s.display==='none'||s.visibility==='hidden')return 0;}return alpha;};
        const background=color(getComputedStyle(stage).backgroundColor);
        const links=[...svg.querySelectorAll(selected?'.gs-link.muted-link .graph-edge':'.gs-link .graph-edge')];
        if(!links.length)errors.push('No '+(selected?'unselected':'baseline')+' connections to inspect');
        for(const path of links){
            const style=getComputedStyle(path),alpha=opacity(path)*Number(style.strokeOpacity);
            if(alpha<(selected?.7:.85)||parseFloat(style.strokeWidth)<1.7)errors.push('Connection faded below readable paint threshold');
            if(contrast(composite(color(style.stroke),background,alpha),background)<3)errors.push('Connection contrast below 3:1');
        }
        const nodes=[...svg.querySelectorAll(selected?'.gs-node.gs-dim':'.gs-node')];
        if(!nodes.length)errors.push('No context nodes to inspect');
        for(const node of nodes)if(opacity(node)<.8)errors.push('Context node faded below readable opacity');
        const captions=[...svg.querySelectorAll('.gs-node:not(.active) .gs-node-caption text')];
        if(!captions.length)errors.push('No context labels to inspect');
        for(const text of captions){const alpha=opacity(text),fill=color(getComputedStyle(text).fill),rect=text.parentElement.querySelector('rect'),paper=color(getComputedStyle(rect).fill);if(contrast(composite(fill,background,alpha),composite(paper,background,alpha))<4.5)errors.push('Label contrast below 4.5:1');}
        return {errors,links:links.length,nodes:nodes.length,labels:captions.length,theme:document.documentElement.dataset.theme};
    }''',selected)
    assert not result['errors'],result


def exercise_hub_visibility(page,check,out):
    """Runs in Chromium and the installed desktop package, including dense=False."""
    original_id=page.evaluate('() => state.p.id')
    original_graph=page.evaluate('() => JSON.stringify(state.p.graph)')
    original_theme=page.evaluate('() => state.settings.theme')
    original_hubs_open=page.evaluate('() => GS.hubsOpen')
    # The hub has 34 degree-one neighbours. A separate 565-node ring outranks
    # those leaves in the initial overview: the old renderer selected the hub
    # without any of its links, while continuing to draw unrelated ring edges.
    graph={'nodes':[{'id':'hub','label':'Hub with 34 connected ideas','kind':'concept'}]
           +[{'id':f'n{i}','label':f'Connected idea {i}','kind':'concept'} for i in range(34)]
           +[{'id':f'r{i}','label':f'Background idea {i}','kind':'concept'} for i in range(565)],
           'edges':[{'source':'hub','target':f'n{i}','relation':['supports','contradicts','cites'][i%3]} for i in range(34)]
           +[{'source':f'r{i}','target':f'r{(i+1)%565}','relation':'related_to'} for i in range(565)]}
    page.evaluate('''async graph => {
        let project=await api('/projects',{title:'Visible hub regression',mode:'nonfiction'});
        project=await api('/projects/'+project.id+'/graph/import',graph);
        await setProject(project,'graph');
    }''',graph)
    open_connections(page)
    page.wait_for_function('() => gsHubData()?.graph_nodes===600 && !GS.hubs.loading && document.querySelector("#graph-svg [data-node=hub][data-hub-rank]")')
    fixture_graph=page.evaluate('() => JSON.stringify(state.p.graph)')
    fixture_calls=page.evaluate('() => state.p.usage.calls')
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-source=hub] .graph-edge").length>=1')
    if page.evaluate('() => state.settings.theme')!='dark':page.get_by_role('button',name='Switch theme',exact=True).click()
    assert_graph_paint(page)
    check('A highlighted hub has a real visible connection in the initial overview before it is selected')
    capture(page,out/'hub-initial-overview.png')
    # Click the visible sphere itself, not the God nodes list or gsSelect().
    page.locator('#graph-svg [data-node="hub"] > circle:not([class])').click()
    page.wait_for_function('() => state.node==="hub" && document.querySelectorAll("#graph-svg [data-source=hub]").length===34')
    assert_hub_painted(page)
    check('Clicking a highlighted hub sphere in a 600-node overview visibly paints all 34 incident lines with their real endpoints')
    # Relayout can move a path under the old pointer position. Keep hover out
    # of this keyboard-focus check; hover is also allowed to reveal the label.
    page.mouse.move(0,0)
    expect(page.locator('#graph-svg [data-source="hub"] .gs-link-label.shown')).to_have_count(0)
    relationship=page.locator('#graph-svg [data-source="hub"]').first
    relationship_id=relationship.get_attribute('data-edge-id')
    expected_relation=page.evaluate('id => state.p.graph.edges.find(edge=>edge.id===id).relation.replaceAll("_"," ")',relationship_id)
    hit=relationship.locator('.gs-link-hit');label=relationship.locator('.gs-link-label')
    expect(label).not_to_be_visible()
    hit.focus()
    expect(label).to_be_visible();expect(label).to_have_text(expected_relation)
    assert page.evaluate('() => state.node==="hub" && state.edge===null')
    hit.evaluate('element => element.blur()')
    expect(label).not_to_be_visible()
    check('A 34-link hub avoids overlapping persistent relationship labels; focusing a real line reveals its exact relation without changing selection')
    for theme in ['dark','light']:
        if page.evaluate('() => state.settings.theme')!=theme:page.get_by_role('button',name='Switch theme',exact=True).click()
        page.wait_for_function('theme => document.documentElement.dataset.theme===theme',arg=theme)
        assert_graph_paint(page,selected=True)
    check('Unselected connections retain readable composite opacity, stroke width and contrast; context nodes and labels stay legible in both themes')
    page.get_by_role('button',name='Switch theme',exact=True).click()
    page.wait_for_function('() => document.documentElement.dataset.theme==="dark"')
    capture(page,out/'hub-visible-overview.png')
    page.locator('[data-action="gs-hubs-toggle"]').click()
    page.locator('.gs-hub-list [data-id="hub"]').click()
    page.wait_for_function('() => state.node==="hub" && GS.view.hops===1 && document.querySelectorAll("#graph-svg [data-node]").length===35')
    assert_hub_painted(page,centered=True)
    check('God nodes list focuses the complete 34-neighbour subgraph and keeps all painted connectors inside the canvas')
    capture(page,out/'hub-visible-neighborhood.png')
    # This legitimate saved hand-arrangement reproduces the old fit-then-pan
    # defect: all 34 leaves were inside the first fit, then all moved offscreen.
    page.evaluate('''() => {
        const manual={hub:{x:-800,y:0,z:0}};
        for(let i=0;i<34;i++)manual['n'+i]={x:800+i%7*58,y:(Math.floor(i/7)-2)*50,z:(i%3-1)*35};
        GS.manualPositions['3d']=manual;GS.layoutKey='';GS.positions={};
    }''')
    page.locator('.gs-hub-list [data-id="hub"]').click()
    page.wait_for_function('() => GS.positions.hub?.x===-800 && !GS.view.fit')
    assert_hub_painted(page,centered=True)
    check('Hub-centred camera fitting contains every endpoint and curve in a lopsided saved manual arrangement')
    # Reset is explicit; it affects this dimension only and never source data.
    page.locator('[data-action="gs-reset-layout"]').click()
    page.locator('[data-action="gs-confirm-layout-reset"]').click()
    page.wait_for_function('() => Object.keys(GS.manualPositions["3d"]).length===0 && GS.positions.hub && GS.positions.hub.x!==-800 && Object.keys(GS.positions).length===35')
    assert page.evaluate('''() => {
        const points=Object.values(GS.positions),span=axis=>Math.max(...points.map(p=>p[axis]))-Math.min(...points.map(p=>p[axis]));
        return span('z')>Math.max(span('x'),span('y'))*.45;
    }''')
    page.locator('[data-action="gs-hubs-toggle"]').click()
    page.locator('#graph-svg').scroll_into_view_if_needed()
    before=page.evaluate('() => ({points:Object.fromEntries(GS.screen),order:[...document.querySelectorAll("#graph-svg [data-node]")].map(n=>n.dataset.node)})')
    box=page.locator('#graph-svg').bounding_box()
    page.mouse.move(box['x']+box['width']-25,box['y']+25);page.mouse.down()
    page.mouse.move(box['x']+box['width']-145,box['y']+65,steps=10);page.mouse.up()
    page.wait_for_function('''before => {
        const shifted=GS.screen.filter(([id,p])=>Math.hypot(p.x-before.points[id].x,p.y-before.points[id].y)>10).length;
        const order=[...document.querySelectorAll('#graph-svg [data-node]')].map(n=>n.dataset.node);
        return shifted>10 && JSON.stringify(order)!==JSON.stringify(before.order);
    }''',arg=before)
    assert page.evaluate('() => Math.max(...GS.screen.map(([,p])=>p.scale))-Math.min(...GS.screen.map(([,p])=>p.scale))>.1')
    check('Fresh 3D geometry has substantial depth; actual orbiting changes on-screen positions, perspective sizes and front-to-back draw order')
    capture(page,out/'hub-depth-orbit.png')
    # Node dragging follows the pointer at depth, including spread; its manual
    # location survives mode changes instead of mixing generated subset layouts.
    page.get_by_role('button',name='Spread nodes apart',exact=True).click()
    page.get_by_role('button',name='Spread nodes apart',exact=True).click()
    page.get_by_role('button',name='Fit graph',exact=True).click()
    page.wait_for_timeout(100)
    sphere=page.locator('#graph-svg [data-node="hub"] > circle:not([class])')
    sphere.scroll_into_view_if_needed();box=sphere.bounding_box()
    before=page.evaluate('() => GS.screen.find(([id])=>id==="hub")[1]')
    page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2);page.mouse.down()
    page.mouse.move(box['x']+box['width']/2+35,box['y']+box['height']/2-24,steps=8);page.mouse.up()
    page.wait_for_function('''before => {
        const point=GS.screen.find(([id])=>id==='hub')?.[1];
        return GS.manualPositions['3d'].hub && point && Math.abs(point.x-before.x-35)<1.5 && Math.abs(point.y-before.y+24)<1.5;
    }''',arg=before)
    after=page.evaluate('() => GS.screen.find(([id])=>id==="hub")[1]')
    assert abs(after['x']-before['x']-35)<1.5 and abs(after['y']-before['y']+24)<1.5,(before,after)
    manual=page.evaluate('() => GS.manualPositions["3d"].hub')
    page.locator('.gs-mode [data-action="gs-2d"]').click()
    page.wait_for_function('() => Object.values(GS.positions).every(p=>p.z===0)')
    page.locator('.gs-mode [data-action="gs-3d"]').click()
    page.wait_for_function('manual => GS.pid===state.p.id && JSON.stringify(GS.positions.hub)===JSON.stringify(manual)',arg=manual)
    page.wait_for_function('''manual => {
        const saved=JSON.parse(storage.getItem('graphpaper.spatial.'+state.p.id)||'null');
        return saved?.layoutVersion===GraphMath.LAYOUT_VERSION && JSON.stringify(saved.manualPositions?.['3d']?.hub)===JSON.stringify(manual);
    }''',arg=manual)
    page.evaluate('() => {GS.pid="";render();}')
    page.wait_for_function('manual => GS.pid===state.p.id && JSON.stringify(GS.positions.hub)===JSON.stringify(manual)',arg=manual)
    check('Dragging at depth and spread follows the pointer; separate 2D/3D arrangements and reopening retain manually moved nodes')
    # Migrate the real old storage format. Its planar coordinates remain
    # recoverable through the normal 2D toggle while 3D gets fresh volume.
    page.evaluate('''() => {
        clearTimeout(GS.saveTimer);const positions={hub:{x:-640,y:75,z:0}};
        for(let i=0;i<34;i++)positions['n'+i]={x:100+i%7*80,y:Math.floor(i/7)*90,z:0};
        storage.setItem('graphpaper.spatial.'+state.p.id,JSON.stringify({view:{...GS.view,mode:'3d'},positions}));
        GS.pid='';render();
    }''')
    page.wait_for_function('() => GS.legacyLayout && GS.positions.hub?.x!==-640 && Object.values(GS.positions).some(p=>Math.abs(p.z)>100)')
    expect(page.locator('.gs-layout-note')).to_contain_text('previous arrangement is preserved')
    page.locator('.gs-mode [data-action="gs-2d"]').click()
    page.wait_for_function('() => GS.positions.hub?.x===-640 && GS.positions.hub?.y===75 && Object.values(GS.positions).every(p=>p.z===0)')
    page.locator('.gs-mode [data-action="gs-3d"]').click()
    page.wait_for_function('() => GS.view.mode==="3d" && GS.positions.hub?.x!==-640')
    assert page.evaluate('() => JSON.stringify(state.p.graph)')==fixture_graph
    assert page.evaluate('() => state.p.usage.calls')==fixture_calls
    check('Old flat caches migrate to fresh 3D while preserving the previous 2D arrangement, graph content and model-call count')
    if page.evaluate('() => state.settings.theme')!=original_theme:page.get_by_role('button',name='Switch theme',exact=True).click()
    page.evaluate('async id => {await setProject(await api("/projects/"+id),"graph");}',original_id)
    open_connections(page)
    page.wait_for_function('id => state.p.id===id && gsHubData()?.project_version===state.p.version && !GS.hubs.loading',arg=original_id)
    page.evaluate('open => {GS.hubsOpen=open;gsUpdateHubs();}',original_hubs_open)
    assert page.evaluate('() => JSON.stringify(state.p.graph)')==original_graph


def exercise(page,check,out,dense=True):
    # The caller owns the isolated project. No direct backend save bypasses the
    # node/edge editing controls exercised below.
    if page.locator('.nav-link[data-tab="graph"]').count():page.locator('.nav-link[data-tab="graph"]').click()
    layered=exercise_map(page,check,out)
    open_connections(page)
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
    page.get_by_role('button',name='Show direct links',exact=True).click();page.wait_for_timeout(100)
    assert page.evaluate('() => GS.view.hops')==1
    page.get_by_role('button',name='Reset filters',exact=True).click()
    page.get_by_role('button',name='Clear graph selection',exact=True).click()
    # Add a node and connect it through the actual dialogs.
    n_before=page.evaluate('() => state.p.graph.nodes.length')
    page.get_by_role('button',name='Add idea',exact=True).first.click()
    page.locator('#gs-new-label').fill('A new counterpoint');page.locator('#gs-new-kind').select_option('claim')
    page.get_by_role('button',name='Add node',exact=True).last.click()
    expect(page.locator('.modal')).to_have_count(0)
    assert page.evaluate('() => state.p.graph.nodes.length')==n_before+1
    newid=page.evaluate('() => state.node')
    page.get_by_role('button',name='Add a relationship',exact=True).click()
    page.locator('#gs-new-source').select_option(newid);page.locator('#gs-new-target').select_option(nodeid)
    page.locator('#gs-new-relation').fill('contradicts')
    page.get_by_role('button',name='Save relationship',exact=True).click()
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
    exercise_hub_visibility(page,check,out)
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
        page.wait_for_function('id => state.p?.id===id && GM.pid===id',arg=home_id)
        open_connections(page)
        page.wait_for_function('() => gsHubData()?.graph_nodes === 600 && gsHubData()?.project_version === state.p.version && !GS.hubs.loading')
        expect(page.locator('.gs-hub-list button')).to_have_count(10)
        check('Leaving for Home during a hub request cannot leave the reopened project stuck loading')
        previous_id=page.evaluate('''async () => {const id=state.p.id;const empty=await api('/projects',{title:'Empty hub test',mode:'nonfiction'});await setProject(empty,'graph');return id;}''')
        open_connections(page)
        page.wait_for_function('() => gsHubData()?.graph_nodes === 0 && !GS.hubs.loading')
        page.locator('[data-action="gs-hubs-toggle"]').click()
        expect(page.locator('#gs-hubs-content')).to_contain_text('No connected ideas yet')
        expect(page.locator('#graph-svg [data-hub-rank]')).to_have_count(0)
        page.locator(f'[data-action="open-project"][data-id="{previous_id}"]').click()
        # The old project's SVG can still exist while open-project awaits HTTP.
        # Enter Connections only after the requested project has rendered Map.
        page.wait_for_function('id => state.p?.id===id && GM.pid===id',arg=previous_id)
        open_connections(page)
        page.wait_for_function('() => gsHubData()?.graph_nodes === 600 && gsHubData()?.project_version === state.p.version')
        page.locator('[data-action="gs-hubs-toggle"]').click()
        expect(page.locator('.gs-hub-list button')).to_have_count(10)
        check('Switching projects clears cached hubs and empty graphs show an honest empty state')
    return {'real_spatial_projection':True,'manual_editing':True,'synthetic_data':True,'live_models':False,'layered_map':layered}
