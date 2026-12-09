"""Layered research-map acceptance in Chromium and the compiled Windows app.

Only synthetic material is imported. Navigation uses the actual controls and
never substitutes fixture DOM or a simplified renderer for the application.
"""
from __future__ import annotations

from playwright.sync_api import expect

try:
    from .ui_capture import capture
except ImportError:
    from ui_capture import capture


ABSTRACT = (
    "This synthetic article examines how reports of experience differ from observable behaviour. "
    "It compares competing explanations, identifies what each measurement can establish, and "
    "separates claims about consciousness from evidence about task performance."
)
NEEDLE = "nightingale anomaly alpha"
THEMES = [
    "Reports of experience and observable behaviour",
    "Measurement, interpretation and alternative explanations",
    "Memory, attention and the limits of a task",
    "Ethical decisions under uncertainty",
    "Replication and the interpretation of disagreement",
    "Open questions and proposed follow-up studies",
]


def research_fixture():
    """Dense source hubs, long titles, real notes, cross-links and isolated ideas."""
    sources, nodes, edges = [], [], []
    for article in range(12):
        sid = f"S{article + 1}"
        title = (
            f"Synthetic study {article + 1}: {THEMES[article % len(THEMES)]} — "
            "a comparison of the evidence, competing interpretations and unresolved questions"
        )
        excerpt = (
            f"Source {article + 1} examines {THEMES[article % len(THEMES)].lower()}. "
            "Its discussion distinguishes the recorded observations from their interpretation. "
            "The material is a synthetic acceptance-test example, not a published finding."
        )
        sources.append({
            "id": sid, "title": title, "text": excerpt + "\n\n" + ABSTRACT,
            "role": "evidence", "author": f"Example Researcher {article + 1}",
            "published": str(2020 + article % 6),
            "scholarly": {"title": title, "year": 2020 + article % 6,
                          "authors": [{"literal": f"Example Researcher {article + 1}"}],
                          "content_scope": "user_supplied"},
        })
        community = 0 if article < 4 else 1 + (article - 4) // 2
        root = f"article-{article}"
        nodes.append({"id": root, "label": title[:200], "kind": "source",
                      "description": excerpt, "community": community,
                      "source_ids": [sid]})
        for idea in range(30):
            ident = f"a{article}-idea-{idea}"
            label = f"{THEMES[article % len(THEMES)]}: research question {idea + 1}"
            description = (
                f"Study {article + 1} asks whether explanation {idea + 1} follows from the reported observations. "
                "The proposed interpretation remains distinct from the measurement, and the source describes "
                "an alternative account that a follow-up study could compare."
            )
            nodes.append({"id": ident, "label": label, "kind": ["claim", "concept", "evidence"][idea % 3],
                          "description": description, "community": community,
                          "source_ids": [sid]})
            edges.append({"id": f"source-{article}-{idea}", "source": root, "target": ident,
                          "relation": "cites", "source_ids": [sid],
                          "description": "The article discusses this research question."})
            if idea:
                edges.append({"id": f"within-{article}-{idea}", "source": f"a{article}-idea-{idea - 1}",
                              "target": ident, "relation": ["supports", "questions", "contradicts"][idea % 3],
                              "description": "An explicitly stored relationship between two different ideas."})
            if article and idea % 5 == 0:
                edges.append({"id": f"cross-{article}-{idea}", "source": f"a{article - 1}-idea-{idea}",
                              "target": ident, "relation": "questions",
                              "description": "A question connecting two synthetic articles."})
    for idea in range(12):
        nodes.append({"id": f"unlinked-{idea}", "label": f"Unresolved question {idea + 1}",
                      "kind": "question", "community": 5,
                      "description": (f"Search-only detail: {NEEDLE}." if idea == 11 else
                                      "An open research question with no stored connections yet.")})
    return {
        "title": "Reading a dense research collection", "mode": "nonfiction",
        "brief": {"thesis": "Distinguish behavioural evidence from claims about experience.",
                  "direction": "Compare the articles before choosing which claims belong in the essay."},
        "draft": "This existing draft must survive every map navigation and graph edit.",
        "sources": sources, "graph": {"nodes": nodes, "edges": edges},
        "research": {"records": [{"id": "fixture-record-1", "source_id": "S1",
                                   "metadata": sources[0]["scholarly"], "abstract": ABSTRACT}]},
    }


def wait_graph(page):
    """Graph-tab readiness without assuming the optional spatial view opens."""
    page.wait_for_function("() => document.querySelector('#graph-map') || document.querySelector('#graph-svg')")


def open_connections(page):
    """Old spatial tests opt into the actual Connections view through its control."""
    wait_graph(page)
    button = page.locator('[data-action="gm-connections"]')
    if button.count():
        button.click()
    page.wait_for_selector('#graph-svg')


def open_map(page):
    wait_graph(page)
    if not page.locator('#graph-map').count():
        page.locator('[data-action="gm-map"]').click()
    page.wait_for_selector('#graph-map')


def assert_readable_cards(page, selector):
    result = page.locator(selector).evaluate_all("""cards => {
        const errors=[];
        for(const card of cards){
            const heading=card.querySelector('h2,h3,h4'),title=heading?.querySelector('button')||heading,style=title&&getComputedStyle(title);
            if(!title||!title.textContent.trim())errors.push('Missing descriptive title');
            if(style&&(style.textOverflow==='ellipsis'||style.whiteSpace==='nowrap'))errors.push('Title is truncated');
            if(style&&style.webkitLineClamp&&style.webkitLineClamp!=='none'&&style.webkitLineClamp!=='0')errors.push('Title has a line limit');
            if(title&&title.scrollWidth>title.clientWidth+2)errors.push('Title overflows its card');
            const bounds=card.getBoundingClientRect();
            if(bounds.width<200)errors.push('Reading card is too narrow');
        }
        return {count:cards.length,errors};
    }""")
    assert result['count'] > 0, result
    assert not result['errors'], result


def assert_overview_starts_with_material(page):
    """The opening screen must show usable material, not only its controls."""
    viewport = page.viewport_size
    heights = [viewport['height'], 675] if viewport else [None]
    try:
        for height in heights:
            if viewport:
                page.set_viewport_size({'width': viewport['width'], 'height': height})
            page.evaluate("() => window.scrollTo({top:0,left:0,behavior:'instant'})")
            position = page.locator('.gm-group-card').first.evaluate('''card => {
                const title=card.querySelector('h3').getBoundingClientRect();
                const description=card.querySelector('.gm-card-description').getBoundingClientRect();
                return {top:card.getBoundingClientRect().top+window.scrollY,
                        titleBottom:title.bottom,descriptionTop:description.top,height:window.innerHeight};
            }''')
            assert position['top'] <= 450, position
            assert position['titleBottom'] <= position['height'], position
            assert position['descriptionTop'] + 24 <= position['height'], position
    finally:
        if viewport:
            page.set_viewport_size(viewport)


def exercise_map(page, check, out):
    """Called by the existing graph workflow, also in native dense=False mode."""
    original_id = page.evaluate('() => state.p.id')
    original_graph = page.evaluate('() => JSON.stringify(state.p.graph)')
    original_draft = page.evaluate('() => state.p.draft')
    fixture = research_fixture()
    page.evaluate("""async fixture => {
        const project=await api('/import',fixture);
        await setProject(project,'graph');
    }""", fixture)
    page.wait_for_selector('#graph-map')
    expect(page.locator('#graph-svg')).to_have_count(0)
    saved = page.evaluate('() => ({id:state.p.id,graph:JSON.stringify(state.p.graph),sources:JSON.stringify(state.p.sources),draft:state.p.draft,calls:state.p.usage.calls})')
    expect(page.locator('#graph-map')).to_contain_text(fixture['brief']['thesis'])
    roots = page.locator('.gm-group-card')
    assert 1 <= roots.count() <= 8
    assert_readable_cards(page, '.gm-group-card')
    assert_overview_starts_with_material(page)
    routes = page.evaluate('''() => {
        const found=[],visited=new Set(),pending=[GM.model.root],errors=[];
        while(pending.length){
            const id=pending.pop(),group=GM.model.groups[id];
            if(!group||visited.has(id)){errors.push('Missing or repeated group');continue;}
            visited.add(id);
            if(group.children.length>8||group.leafIds.length>12)errors.push('Unbounded layer');
            pending.push(...group.children);found.push(...group.leafIds);
        }
        return {found,errors};
    }''')
    assert not routes['errors'], routes['errors']
    assert sorted(routes['found']) == sorted(node['id'] for node in fixture['graph']['nodes'])
    check('A dense 384-node research collection opens as at most eight named groups, with the article direction visible and no sphere cloud')
    capture(page, out / 'map-overview.png')

    first_group = roots.first.locator('[data-action="gm-open-group"]').first.get_attribute('data-id')
    roots.first.locator('[data-action="gm-open-group"]').first.click()
    page.wait_for_function('id => GM.groupId===id', arg=first_group)
    expect(page.locator('.gm-breadcrumb')).to_be_visible()
    for _ in range(8):
        children = page.locator('.gm-group-card')
        if not children.count():
            break
        assert children.count() <= 8
        children.first.locator('[data-action="gm-open-group"]').first.click()
    leaves = page.locator('.gm-node-card')
    assert 1 <= leaves.count() <= 12
    assert_readable_cards(page, '.gm-node-card')
    capture(page, out / 'map-expanded-group.png')
    check('Expanding a group reveals bounded deeper layers and readable idea cards rather than all remaining nodes at once')
    group_members = page.evaluate('() => GM.model.groups[GM.groupId].nodeIds')
    page.locator('[data-action="gm-scope"]').click()
    page.wait_for_selector('#graph-svg')
    page.wait_for_function('count => document.querySelectorAll("#graph-svg [data-node]").length===count', arg=len(group_members))
    assert set(page.evaluate('() => GS.scopeIds')) == set(group_members)
    assert set(page.locator('#graph-svg [data-node]').evaluate_all('nodes => nodes.map(n=>n.dataset.node)')) == set(group_members)
    expect(page.locator('#graph-visibility')).to_contain_text('of 384 nodes')
    open_map(page)
    expect(page.locator('.gm-node-card')).to_have_count(len(group_members))
    check('View these connections limits the spatial canvas to the opened group while retaining honest counts for the complete graph')
    page.locator('[data-action="gm-back"]').click()
    expect(page.locator('.gm-breadcrumb')).to_be_visible()
    page.locator('[data-action="gm-home"]').click()
    page.wait_for_function('() => !GM.groupId || GM.groupId===GM.model.root')
    assert page.locator('.gm-group-card').count() <= 8

    page.locator('[data-action="gm-sources"]').click()
    page.wait_for_function('() => GM.section==="sources"')
    assert 1 <= page.locator('.gm-source-card').count() <= 12
    assert_readable_cards(page, '.gm-source-card')
    page.locator('[data-action="gm-open-source"][data-id="S1"]').first.click()
    expect(page.locator('#gm-source-detail')).to_contain_text(fixture['sources'][0]['title'])
    expect(page.locator('#gm-source-detail .gm-source-description')).to_contain_text(ABSTRACT)
    expect(page.locator('#gm-source-detail')).to_contain_text('Example Researcher 1')
    capture(page, out / 'map-source-article.png')
    page.locator('[data-action="gm-read-source"]').click()
    expect(page.locator('.source-text')).to_contain_text('Source 1 examines')
    page.get_by_role('button', name='Close dialog', exact=True).click()
    check('An article opens with its complete title, author and stored abstract; Read source opens the original material')
    linked_idea = page.locator('#gm-source-detail .gm-node-card [data-action="gm-open-node"]').first
    linked_id = linked_idea.get_attribute('data-id')
    linked_idea.click()
    page.wait_for_function('id => GM.nodeId===id && GM.sourceId==="S1" && GM.section==="sources"', arg=linked_id)
    expect(page.locator('#gm-node-detail')).to_be_visible()
    expect(page.locator('.gm-breadcrumb')).to_contain_text(fixture['sources'][0]['title'])
    page.locator('[data-action="gm-back"]').click()
    page.wait_for_function('() => !GM.nodeId && GM.sourceId==="S1"')
    expect(page.locator('#gm-source-detail .gm-source-description')).to_contain_text(ABSTRACT)
    check('Opening an article-linked idea retains its article breadcrumb, and Back returns directly to that article')
    source_members = page.evaluate('() => GM.model.sourceById.S1.nodeIds')
    shown_members = set()
    while True:
        cards = page.locator('.gm-node-card')
        assert 1 <= cards.count() <= 12
        shown_members.update(cards.evaluate_all('nodes => nodes.map(n=>n.dataset.nodeId)'))
        next_page = page.locator('[data-action="gm-next"]')
        if not next_page.count() or next_page.is_disabled():
            break
        next_page.click()
    assert shown_members == set(source_members)
    page.locator('[data-action="gm-scope"]').click()
    page.wait_for_selector('#graph-svg')
    page.wait_for_function('count => document.querySelectorAll("#graph-svg [data-node]").length===count', arg=len(source_members))
    assert set(page.evaluate('() => GS.scopeIds')) == set(source_members)
    assert set(page.locator('#graph-svg [data-node]').evaluate_all('nodes => nodes.map(n=>n.dataset.node)')) == set(source_members)
    expect(page.locator('#graph-visibility')).to_contain_text('of 384 nodes')
    open_map(page)
    page.locator('[data-action="gm-back"]').click()
    page.locator('[data-action="gm-open-source"][data-id="S2"]').first.click()
    expect(page.locator('#gm-source-detail .gm-source-description')).to_contain_text('Source 2 examines')
    expect(page.locator('#gm-source-detail')).to_contain_text('Source excerpt')
    check('Every article-linked idea is reachable in pages of at most twelve; its focused connections contain only its linked ideas and missing abstracts use labelled source excerpts')

    page.locator('#gm-search').fill(NEEDLE)
    result = page.locator('.gm-search-result [data-action="gm-open-node"][data-id="unlinked-11"]')
    expect(result).to_be_visible()
    result.click()
    expect(page.locator('#gm-node-detail')).to_contain_text('Unresolved question 12')
    expect(page.locator('#gm-node-detail')).to_contain_text(NEEDLE)
    check('Search reaches descriptions and isolated ideas outside the current branch without expanding the whole graph')

    page.locator('#gm-search').fill('Reports of experience and observable behaviour: research question 1')
    target = page.locator('.gm-search-result [data-action="gm-open-node"][data-id="a0-idea-0"]')
    expect(target).to_be_visible()
    target.click()
    expect(page.locator('#gm-node-detail')).to_contain_text('Study 1 asks whether explanation 1 follows')
    expect(page.locator('#gs-label')).to_be_visible()
    capture(page, out / 'map-idea-detail.png')
    assert page.evaluate('() => JSON.stringify(state.p.graph)') == saved['graph']
    assert page.evaluate('() => JSON.stringify(state.p.sources)') == saved['sources']
    assert page.evaluate('() => state.p.draft') == saved['draft']
    assert page.evaluate('() => state.p.usage.calls') == saved['calls']
    check('Reading groups, articles, source text and idea descriptions leaves the saved graph, sources, draft and model-call count unchanged')

    page.locator('#gs-description').fill('An explicit author edit made from the layered map.')
    page.locator('[data-action="gm-home"]').click()
    expect(page.get_by_role('heading', name='Keep your graph edit?', exact=True)).to_be_visible()
    page.get_by_role('button', name='Stay here', exact=True).click()
    expect(page.locator('#gs-description')).to_have_value('An explicit author edit made from the layered map.')
    page.get_by_role('button', name='Save node', exact=True).click()
    page.wait_for_function('() => state.p.graph.nodes.find(n=>n.id==="a0-idea-0").description==="An explicit author edit made from the layered map." && !GS.dirty')
    persisted = page.evaluate('async () => await api("/projects/"+state.p.id)')
    assert next(n for n in persisted['graph']['nodes'] if n['id'] == 'a0-idea-0')['description'] == 'An explicit author edit made from the layered map.'
    relation = page.locator('.gm-relation-row [data-action="gm-open-edge"]').first
    expect(relation).to_be_visible()
    relation.click()
    expect(page.locator('#gs-edge-relation')).to_be_visible()
    edge_id = page.evaluate('() => state.edge')
    page.locator('#gs-edge-relation').fill('questions')
    page.get_by_role('button', name='Save connection', exact=True).click()
    page.wait_for_function('id => state.p.graph.edges.find(e=>e.id===id)?.relation==="questions" && !GS.dirty', arg=edge_id)
    assert page.evaluate('() => JSON.stringify(state.p.sources)') == saved['sources']
    assert page.evaluate('() => state.p.draft') == saved['draft']
    assert page.evaluate('() => state.p.usage.calls') == saved['calls']
    check('The layered map uses the real guarded node and relationship editors and persists explicit edits without rewriting the manuscript')

    open_connections(page)
    expect(page.locator('#graph-svg')).to_be_visible()
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-node]").length>0')
    assert page.evaluate('() => GS.scopeIds===null && GS.view.hops===0')
    expect(page.locator('#graph-visibility')).to_contain_text('of 384 nodes')
    page.locator('#graph-svg [data-node="article-0"]').focus()
    page.keyboard.press('Enter')
    page.wait_for_function('() => state.node==="article-0"')
    page.locator('#gs-description').fill('Temporary unsaved note while exploring a path.')
    page.locator('#gs-kind').select_option('style')
    page.locator('#gs-relation').select_option('causal')
    page.locator('#gs-focus').select_option('1')
    page.locator('#graph-search').fill('No fixture title can match this phrase')
    page.wait_for_function('() => document.querySelectorAll("#graph-svg [data-node]").length===0')
    page.get_by_role('button', name='Find a path', exact=True).click()
    expect(page.get_by_role('heading', name='Keep your graph edit?', exact=True)).to_be_visible()
    page.get_by_role('button', name='Stay here', exact=True).click()
    expect(page.locator('#gs-description')).to_have_value('Temporary unsaved note while exploring a path.')
    page.get_by_role('button', name='Find a path', exact=True).click()
    page.get_by_role('button', name='Discard edit', exact=True).click()
    page.locator('#path-a').select_option('article-0')
    page.locator('#path-b').select_option('a0-idea-0')
    page.get_by_role('button', name='Find path', exact=True).click()
    page.wait_for_function('() => state.path.length===2 && document.querySelectorAll("#graph-svg [data-node]").length===2')
    assert set(page.evaluate('() => GS.scopeIds')) == {'article-0', 'a0-idea-0'}
    assert page.evaluate('() => !GS.view.kind && !GS.view.relation && !GS.view.hops && !state.search && !state.node && !state.edge && !GS.dirty')
    expect(page.locator('#graph-svg .gs-link')).to_have_count(1)
    assert page.evaluate('() => state.p.graph.nodes.find(n=>n.id==="article-0").description') == fixture['graph']['nodes'][0]['description']
    assert page.evaluate('() => state.p.usage.calls') == saved['calls']
    check('Find a path protects unsaved notes and, after an explicit discard, clears restrictive filters so both connected endpoints and their real relationship are visible')
    open_map(page)
    expect(page.locator('#graph-svg')).to_have_count(0)
    page.locator('[data-action="gm-home"]').click()
    check('The optional spatial Connections view remains available, and Map returns to the organised layers')

    page.evaluate('async id => {await setProject(await api("/projects/"+id),"graph");}', original_id)
    page.wait_for_function('id => state.p.id===id && GM.pid===id', arg=original_id)
    assert page.evaluate('() => JSON.stringify(state.p.graph)') == original_graph
    assert page.evaluate('() => state.p.draft') == original_draft
    return {'layered_navigation': True, 'nodes': len(fixture['graph']['nodes']),
            'sources': len(fixture['sources']), 'model_calls': 0, 'synthetic_data': True}
