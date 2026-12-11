"""Layered research-map acceptance in Chromium and the compiled Windows app.

Only synthetic material is imported. Navigation uses the actual controls and
never substitutes fixture DOM or a simplified renderer for the application.
"""
from __future__ import annotations

import re
import zipfile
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
            const heading=card.querySelector('h2,h3,h4'),button=heading?.querySelector('button'),title=button?.querySelector('.gm-branch-name')||button||heading,style=title&&getComputedStyle(title);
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
    expect(page.locator('#gl-board')).to_be_visible()
    assert page.locator('#gl-lines path.gl-membership').count() >= 2
    assert page.locator('.gl-tile').count() <= 4
    capture(page, out / 'layered-research-graph.png')
    first = page.locator('.gl-tile').first
    first.focus()
    page.keyboard.press('Enter')
    expect(page.locator('.gl-breadcrumb')).to_be_visible()
    check('The initial graph shows a bounded hierarchy and keyboard expansion opens its next layer.')
    page.locator('[data-action="gm-topics"]').click()
    expect(page.locator('#graph-map')).to_contain_text(fixture['brief']['thesis'])
    roots = page.locator('.gm-topics-tree > .gm-branches > .gm-group-card')
    expect(page.get_by_role('button', name='Find article angles', exact=True)).to_be_visible()
    expect(page.get_by_role('button', name='Trace existing links', exact=True)).not_to_be_visible()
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
    first_button = roots.first.locator('[data-action="gm-open-group"]').first
    first_button.focus()
    page.keyboard.press('Enter')
    page.wait_for_function('id => GM.groupId===id', arg=first_group)
    expect(first_button).to_have_attribute('aria-expanded', 'true')
    assert roots.count() >= 2, 'The rest of the tree should stay visible'
    expect(page.locator('.gm-breadcrumb')).to_be_visible()
    renamed = 'Author-chosen topic label'
    page.locator(f'[id="gm-branch-{first_group}"] > .gm-branch-actions [data-action="gm-rename"]').click()
    page.locator("#gm-topic-name").fill(renamed)
    page.get_by_role('button', name='Save topic name', exact=True).click()
    expect(first_button).to_contain_text(renamed)
    assert page.evaluate('async id => (await api("/projects/"+state.p.id)).graph_topic_titles[id]', first_group) == renamed
    current_id = first_group
    for _ in range(8):
        children = page.locator(f'[id="gm-branch-{current_id}"] > .gm-branches > li > h3 button')
        if not children.count():
            break
        assert children.count() <= 8
        current_id = children.first.get_attribute('data-id')
        children.first.click()
    branch = page.locator(f'[id="gm-branch-{current_id}"]')
    leaves = branch.locator('.gm-node-card')
    assert 1 <= leaves.count() <= 12
    assert_readable_cards(page, f'[id="gm-branch-{current_id}"] .gm-node-card')
    capture(page, out / 'map-expanded-group.png')
    check('Keyboard expansion keeps parent and sibling topics in place, and topic renaming is saved separately from the graph')
    group_members = page.evaluate('() => GM.model.groups[GM.groupId].nodeIds')
    branch.locator(':scope > .gm-branch-actions [data-action="gm-scope"]').click()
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
    expect(page.locator('#gs-label')).not_to_be_visible()
    expect(page.get_by_role('button', name='Add note to article', exact=True).last).to_be_visible()
    capture(page, out / 'map-idea-detail.png')
    assert page.evaluate('() => JSON.stringify(state.p.graph)') == saved['graph']
    assert page.evaluate('() => JSON.stringify(state.p.sources)') == saved['sources']
    assert page.evaluate('() => state.p.draft') == saved['draft']
    assert page.evaluate('() => state.p.usage.calls') == saved['calls']
    check('Reading groups, articles, source text and idea descriptions leaves the saved graph, sources, draft and model-call count unchanged')

    page.get_by_role('button', name='Edit saved note', exact=True).click()
    expect(page.locator('#gs-label')).to_be_visible()
    page.locator('#gs-description').fill('An explicit author edit made from the layered map.')
    page.locator('[data-action="gm-home"]').click()
    expect(page.get_by_role('heading', name='Keep your graph edit?', exact=True)).to_be_visible()
    page.get_by_role('button', name='Stay here', exact=True).click()
    expect(page.locator('#gs-description')).to_have_value('An explicit author edit made from the layered map.')
    page.get_by_role('button', name='Save node', exact=True).click()
    page.wait_for_function('() => state.p.graph.nodes.find(n=>n.id==="a0-idea-0").description==="An explicit author edit made from the layered map." && !GS.dirty')
    persisted = page.evaluate('async () => await api("/projects/"+state.p.id)')
    assert next(n for n in persisted['graph']['nodes'] if n['id'] == 'a0-idea-0')['description'] == 'An explicit author edit made from the layered map.'
    page.locator('#gm-node-relations > summary').click()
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
    page.get_by_role('button', name='Trace existing links', exact=True).click()
    expect(page.get_by_role('heading', name='Keep your graph edit?', exact=True)).to_be_visible()
    page.get_by_role('button', name='Stay here', exact=True).click()
    expect(page.locator('#gs-description')).to_have_value('Temporary unsaved note while exploring a path.')
    page.get_by_role('button', name='Trace existing links', exact=True).click()
    page.get_by_role('button', name='Discard edit', exact=True).click()
    page.locator('#path-a').select_option('article-0')
    page.locator('#path-b').select_option('a0-idea-0')
    page.get_by_role('button', name='Check for a path', exact=True).click()
    expect(page.get_by_role('heading', name='Saved links between the ideas', exact=True)).to_be_visible()
    expect(page.locator('.gm-path-chain')).to_contain_text('cites')
    page.get_by_role('button', name='See this path in the diagram', exact=True).click()
    page.wait_for_function('() => state.path.length===2 && document.querySelectorAll("#graph-svg [data-node]").length===2')
    assert set(page.evaluate('() => GS.scopeIds')) == {'article-0', 'a0-idea-0'}
    assert page.evaluate('() => !GS.view.kind && !GS.view.relation && !GS.view.hops && !state.search && !state.node && !state.edge && !GS.dirty')
    expect(page.locator('#graph-svg .gs-link')).to_have_count(1)
    assert page.evaluate('() => state.p.graph.nodes.find(n=>n.id==="article-0").description') == fixture['graph']['nodes'][0]['description']
    assert page.evaluate('() => state.p.usage.calls') == saved['calls']
    check('Link tracing protects unsaved notes and explains the actual relationship before offering the optional diagram')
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


class GraphWritingFixtureClient:
    """Test the real action flow and handoff, never the quality of a live model."""

    requests = []

    def __init__(self, settings, vault, job):
        self.settings = settings
        self.job = job

    def jev_route(self):
        return "off"

    def decide(self, state, questions):
        return None

    def complete(self, system, prompt, *, role="writer", json_mode=False, max_tokens=None):
        import json
        data = json.loads(prompt.split("\nSOURCE PASSAGE\n",1)[0])
        task = data["task"]
        self.requests.append(data)
        if task.startswith("Improve these saved notes"):
            return {"suggestions":[{"id":"awareness","title":"How training shapes reports of awareness",
                     "description":"The author asks whether a trained answer can distinguish awareness from compliance. An independent observation could separate the explanations.",
                     "reading_role":"Author’s argument","quote":"Training can shape what a system reports about itself."}]}
        if task.startswith("Propose up to six"):
            motifs = data["motifs"]
            grounded = next(m for m in motifs if {"S1","S2"} <= set(m["source_ids"]))
            return {"angles":[{"title":"When training shapes AI self-reports",
                     "thesis":"How could an independent observation distinguish awareness from a trained report?",
                     "why":"The observation tests the interpretation offered for the self-report.", "motif_ids":[grounded["id"]]}]}
        if task.startswith("Build an editable outline"):
            notes = data["graph_starting_points"]["notes"]
            assert len(notes) > 12 and {"S1","S2"} <= set(data["graph_starting_points"]["prioritized_source_ids"])
            return {"sections": [
                {"title": name, "purpose": "Advance a distinct part of the argument.",
                 "beats": ["Check the observations against the source."], "source_ids": ["S1","S2"],
                 "node_ids":[n["id"] for n in notes[i::3]], "target_words": 250}
                for i,name in enumerate(("The reporting problem", "What the experiment can show", "What would count as evidence"))
            ]}
        if task.startswith("Write only this section"):
            assert data["graph_starting_points"]["notes"]
            return "This synthetic section distinguishes a model's report from independent measurement. [S1] [S2]"
        if task.startswith("Act as a rigorous"):
            return {"summary": "Controlled fixture review", "issues": [], "claims": []}
        raise AssertionError(f"Unexpected writing request: {task[:80]}")


def exercise_writing_from_graph(page, check, out):
    GraphWritingFixtureClient.requests.clear()
    initial = page.evaluate("() => ({id:state.p.id, settings:state.settings})")
    fixture = {
        "title": "Synthetic graph-to-article trial", "mode": "nonfiction",
        "brief": {"target_words": 750},
        "draft": "Existing text that should only change after explicit confirmation.",
        "sources": [{"id":"S1","title":"Synthetic paper on AI self-reports",
                     "text":"Training can shape what a system reports about itself."},
                    {"id":"S2","title":"Synthetic study of independent observations",
                     "text":"A separate measurement tests the reporting explanation."}],
        "graph":{"nodes":[],"edges":[]},
    }
    for i in range(16):
        nid = "awareness" if i == 0 else f"test-note-{i}"
        fixture["graph"]["nodes"].append({"id":nid,"label":"Caption negations" if not i else f"Observation {i}",
            "description":"An existing note to clarify." if not i else f"The experiment records observable outcome {i}.",
            "source_ids":["S1" if i<8 else "S2"],"community":int(i>=8)})
        if i:
            fixture["graph"]["edges"].append({"id":f"edge-{i}","source":"awareness" if i==1 else f"test-note-{i-1}",
                "target":nid,"relation":"questions" if i==8 else "supports","description":"The next observation tests this prediction."})
    page.evaluate("""async fixture => {
        state.settings=await api('/settings',{model:'test/graph-workflow',allow_cloud:true,
          jev_provider:'off',refine:false,system_one_enabled:false,system_one_fidelity:false,
          system_one_learning:false,system_one_retrieval:false},'PUT');
        await setProject(await api('/import',fixture),'graph');
    }""", fixture)
    expect(page.locator("#gl-board")).to_be_visible()
    group_ids=page.locator('.gl-tile[data-action="gl-group"]').evaluate_all("els=>els.map(e=>e.dataset.id)")
    assert len(group_ids)==2
    for gid in group_ids:
        page.locator(f'.gl-tile[data-id="{gid}"]').click()
        page.locator('#gl-center [data-action="gw-use"]').click()
        expect(page.locator('#gl-center [data-action="gw-use"]')).to_have_attribute("aria-pressed","true")
        page.get_by_role("button", name="Up one layer",exact=True).click()
    assert len(page.evaluate("() => state.p.article_material.node_ids"))==16
    page.locator('[data-action="gm-sources"]').click()
    page.locator('[data-action="gm-open-source"][data-id="S2"]').first.click()
    page.locator('#gm-source-detail [data-action="gw-use"]').click()
    expect(page.locator('#gm-source-detail [data-action="gw-use"]')).to_have_attribute("aria-pressed","true")
    page.locator('.gm-view-switch [data-action="gl-group"]').click()
    page.locator('#gm-search').fill('Caption negations')
    page.locator('.gm-search-result [data-action="gm-open-node"][data-id="awareness"]').click()
    expect(page.locator('#gl-lines path.gl-real').first).to_be_visible()
    page.get_by_role("button", name="Improve this note", exact=True).click()
    page.get_by_role("button", name="Preview checked notes", exact=True).click()
    expect(page.locator('.gw-comparison')).to_be_visible(timeout=15000)
    assert page.evaluate("()=>state.p.graph.nodes.find(n=>n.id==='awareness').label")=="Caption negations"
    page.locator('.gw-apply-note').check()
    page.get_by_role("button",name="Apply checked changes",exact=True).click()
    expect(page.locator('#gm-node-detail h2')).to_have_text("How training shapes reports of awareness")
    expect(page.locator('#gm-node-detail blockquote')).to_contain_text("Training can shape")
    page.get_by_role("button",name="Find article angles",exact=True).click()
    page.wait_for_function("() => state.tab==='angles' && state.job?.state==='completed'")
    page.locator('.angle-card .gw-evidence > summary').click()
    expect(page.locator('.angle-card .gw-evidence')).to_contain_text("Synthetic study of independent observations")
    capture(page, out / "graph-article-direction.png")
    page.locator('.angle-card [data-action="select-angle"]').click()
    expect(page.locator('.angle-card.selected')).to_have_count(1)
    title="When training shapes AI self-reports"
    page.locator('.gw-stage [data-action="gw-generate"]').click()
    page.wait_for_function("() => state.tab==='outline' && state.job?.state==='completed' && state.p.outline.length===3")
    expect(page.locator(".gw-stage")).to_contain_text("Review the outline")
    expect(page.locator('.step[data-tab="outline"]')).not_to_be_visible()
    expect(page.get_by_role("button", name="Write draft", exact=True)).not_to_be_visible()
    persisted = page.evaluate("async () => await api('/projects/'+state.p.id)")
    assert persisted["draft"] == fixture["draft"]
    assert len(persisted["article_material"]["node_ids"]) == 16
    assert {nid for section in persisted["outline"] for nid in section["node_ids"]} == set(persisted["article_material"]["node_ids"])
    expect(page.locator('.gw-coverage')).to_contain_text("16 of 16 notes assigned")
    capture(page, out / "graph-article-outline.png")
    page.get_by_role("button", name="Write draft from this outline", exact=True).click()
    page.get_by_role("button", name="Keep current draft", exact=True).click()
    assert page.evaluate("() => state.p.draft") == fixture["draft"]
    page.get_by_role("button", name="Write draft from this outline", exact=True).click()
    page.get_by_role("button", name="Write new draft", exact=True).click()
    page.wait_for_function("() => state.tab==='write' && state.job?.state==='completed' && state.job?.action==='draft'")
    expect(page.locator("#manuscript")).to_have_value(re.compile(title))
    expect(page.locator(".gw-stage")).to_contain_text("Edit and export the draft")
    page.locator(".gw-stage").get_by_role("button", name="Export draft", exact=True).click()
    expect(page.locator(".export-options")).to_contain_text("Word document")
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Word document", exact=False).click()
    with zipfile.ZipFile(downloaded.value.path()) as document:
        assert title.encode() in document.read("word/document.xml")
    page.get_by_role("button", name="Close dialog", exact=True).click()
    capture(page, out / "graph-article-draft.png")
    page.evaluate("""async initial => {
        const {has_keys, ...settings}=initial.settings;
        state.settings=await api('/settings',settings,'PUT');
        await setProject(await api('/projects/'+initial.id),'graph');
    }""", initial)
    check("Select 16 notes across two branches and an entire source, review note wording against its passage, mine an angle, inspect section coverage, write and export Word")
