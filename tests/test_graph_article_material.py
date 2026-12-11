import json
from types import SimpleNamespace

from graphpaper.graph import mine_motifs
from graphpaper.models import Angle, Edge, Graph, Node, Project, Source
from graphpaper.note_wording import propose_wording
from graphpaper.pipeline import Job, graph_starting_points


def test_material_keeps_every_eligible_note_and_provenance_under_a_text_budget():
    notes = [Node(id=str(i), label=f"Observation {i}", description="long explanation " * 200)
             for i in range(35)]
    p = Project(graph=Graph(nodes=notes, edges=[Edge(source="1", target="2", source_ids=["S1"])]),
                sources=[Source(id="S1", title="A measurement", text="The observed result.")])
    p.article_material.node_ids = [str(i) for i in range(35)]
    p.brief.excluded_nodes = ["34"]
    a = Angle(title="Interpret the observations", thesis="Compare measurements", node_ids=["4"])
    data = graph_starting_points(p, a, budget=12000)["graph_starting_points"]
    assert [r["id"] for r in data["notes"]] == [str(i) for i in range(34)]
    assert data["shortened_descriptions"] > 0
    assert data["notes"][1]["linked_source_ids"] == ["S1"]
    assert data["prioritized_source_ids"] == ["S1"]


def test_late_selected_branch_can_be_found_after_thousands_of_relationships():
    count = 1602
    nodes = [Node(id=str(i), label=f"Observation {i}") for i in range(count)]
    edges = [Edge(id=f"e{i}", source=str(i-1), target=str(i)) for i in range(1, count)]
    p = Project(graph=Graph(nodes=nodes, edges=edges))
    p.article_material.node_ids = [str(count-1)]
    assert any(str(count-1) in row["node_ids"] for row in mine_motifs(p, 8))


def test_preview_reads_later_passages_checks_quotes_and_refuses_a_stale_edit(app, client):
    statement = "The later experiment used an independent observation."
    source = Source(id="S1", title="Two experiments", text=("The first experiment used another method. " * 150) + statement)
    p = Project(sources=[source], graph=Graph(nodes=[Node(id="n",label="Observation bit",description="Old note.",source_ids=["S1"])]))
    app.state.store.create(p)
    seen = []

    class Reader:
        settings = SimpleNamespace(context_chars=6000)
        def complete(self, system, prompt, **kwargs):
            passage = prompt.split("SOURCE PASSAGE\n", 1)[1]
            seen.append(passage)
            quote = statement if statement in passage else "An invented observation."
            return {"suggestions":[{"id":"n","title":"The second experiment used an independent measure",
                    "description":"The paper describes its second experiment. It checks the report against a separate observation.",
                    "quote":quote, "reading_role":"Reported finding"}]}

    propose_wording(p, Reader(), Job(p.id, "note-wording"), json.dumps({"node_ids":["n"]}))
    assert len(seen) > 1 and statement in seen[-1]
    proposal, = p.note_suggestions
    assert proposal.passage.quote == statement and p.graph.nodes[0].label == "Observation bit"
    app.state.store.save(p,p.version)
    api = f"/api/projects/{p.id}"
    p = client.get(api).json()
    edit = client.post(api+"/graph/edit",json={"operation":"node","version":p["version"],"id":"n","values":{"label":"My edited title"}})
    assert edit.status_code == 200
    version = edit.json()["project"]["version"]
    stale = client.post(api+"/graph/edit",json={"operation":"apply-wording","version":version,"values":{"node_ids":["n"]}})
    assert stale.status_code == 409
    assert client.get(api).json()["graph"]["nodes"][0]["label"] == "My edited title"
