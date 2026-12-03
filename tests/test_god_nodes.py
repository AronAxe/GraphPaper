"""Writing hubs are derived from the complete saved graph without model calls."""
import copy

import pytest

from graphpaper.graph import god_nodes
from graphpaper.models import Edge, Evidence, Graph, Node, Project


def star(size=7):
    return Graph(
        nodes=[Node(id="hub", label="Consciousness", kind="concept")]
        + [Node(id=f"n{i}", label=f"Idea {i}") for i in range(size)],
        edges=[Edge(source="hub", target=f"n{i}") for i in range(size)],
    )


def test_writing_concepts_are_retained_without_code_file_metadata():
    graph = star()
    before = graph.model_dump()
    result = god_nodes(graph, 3)
    assert result["nodes"][0]["id"] == "hub"
    assert result["nodes"][0]["degree"] == 7
    assert result["nodes"][0]["degree_centrality"] == 1
    assert len(result["nodes"]) == 3
    assert result["method"] == "degree" and result["adaptation"] == "writing-concepts"
    assert result["connected_nodes"] == 8 and result["graph_edges"] == result["unique_connections"] == 7
    assert graph.model_dump() == before


def test_parallel_reciprocal_self_and_dangling_links_do_not_inflate_hubs():
    graph = star(2)
    graph.edges += [
        Edge(source="hub", target="n0", relation="supports"),
        Edge(source="n0", target="hub", relation="questions"),
        Edge(source="hub", target="hub"), Edge(source="hub", target="missing"),
    ]
    graph.nodes.append(Node(id="alone", label="An unconnected idea"))
    result = god_nodes(graph)
    assert result["nodes"][0]["degree"] == 2
    assert result["nodes"][0]["degree_centrality"] == pytest.approx(2 / 3, abs=1e-6)
    assert result["graph_edges"] == 6 and result["unique_connections"] == 2 and result["graph_nodes"] == 4
    assert result["connected_nodes"] == 3
    assert "alone" not in [node["id"] for node in result["nodes"]]
    assert len(graph.edges) == 6


@pytest.mark.parametrize("graph", [Graph(), Graph(nodes=[Node(id="a", label="Only idea")]),
                                  Graph(nodes=[Node(id="a", label="Only idea")], edges=[Edge(source="a", target="a")])])
def test_empty_or_unconnected_graph_has_no_hubs(graph):
    result = god_nodes(graph)
    assert result["nodes"] == [] and result["connected_nodes"] == 0


def test_ties_are_stable_across_serialization_order():
    graph = Graph(nodes=[Node(id="b", label="Same"), Node(id="a", label="Same"), Node(id="z", label="Alpha")],
                  edges=[Edge(source="a", target="b"), Edge(source="b", target="z"), Edge(source="z", target="a")])
    reverse = Graph(nodes=list(reversed(graph.nodes)), edges=list(reversed(graph.edges)))
    assert god_nodes(graph) == god_nodes(reverse)
    assert [n["id"] for n in god_nodes(graph)["nodes"]] == ["z", "a", "b"]


def test_full_graph_and_source_provenance_are_available():
    graph = star(599)
    graph.nodes = graph.nodes[1:] + graph.nodes[:1]  # Hub is outside a 60-node display budget.
    graph.nodes[-1].source_ids = ["S2"]
    graph.nodes[-1].evidence = [Evidence(source_id="S1", quote="An exact source passage.", verified=True)]
    result = god_nodes(graph, 1)
    assert result["graph_nodes"] == 600
    assert result["nodes"][0]["id"] == "hub" and result["nodes"][0]["degree"] == 599
    assert result["nodes"][0]["source_ids"] == ["S1", "S2"]


@pytest.mark.parametrize("limit", [0, -1, 51, True, 2.5, "10"])
def test_invalid_limits_are_rejected(limit):
    with pytest.raises(ValueError):
        god_nodes(star(), limit)


def test_api_is_read_only_and_reflects_edit_and_undo(client, app):
    project = Project(title="Existing writing graph", draft="Keep this draft.", graph=star(2))
    app.state.store.create(project)
    before = copy.deepcopy(app.state.store.get(project.id).model_dump())
    path = f"/api/projects/{project.id}/graph/god-nodes"
    result = client.get(path).json()
    assert result["project_version"] == before["version"]
    assert result["nodes"][0]["degree"] == 2
    assert app.state.store.get(project.id).model_dump() == before
    edge = project.graph.edges[0]
    changed = client.post(f"/api/projects/{project.id}/graph/edit", json={
        "version": before["version"], "operation": "delete-edge", "id": edge.id, "values": {},
    })
    assert changed.status_code == 200, changed.text
    current = changed.json()["project"]
    result = client.get(path).json()
    assert result["project_version"] == current["version"]
    assert result["nodes"][0]["degree"] == 1
    undo = client.post(f"/api/projects/{project.id}/graph/undo", json={"version": current["version"]})
    assert undo.status_code == 200
    assert client.get(path).json()["nodes"][0]["degree"] == 2
    saved = app.state.store.get(project.id)
    assert saved.draft == before["draft"] and saved.usage["calls"] == 0


def test_api_limits_and_missing_project(client, app):
    project = Project(title="Empty graph")
    app.state.store.create(project)
    assert client.get(f"/api/projects/{project.id}/graph/god-nodes?limit=1").json()["nodes"] == []
    for limit in ["0", "51", "-1", "many"]:
        assert client.get(f"/api/projects/{project.id}/graph/god-nodes?limit={limit}").status_code == 422
    assert client.get("/api/projects/missing/graph/god-nodes").status_code == 404
