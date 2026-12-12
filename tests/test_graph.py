
from app.graph.build import build_graph

def test_graph_shape():
    graph = build_graph().get_graph()
    edges = {(edge.source, edge.target) for edge in graph.edges}

    assert ("__start__", "classify") in edges
    assert ("classify", "reply") in edges
    assert ("tools", "reply") in edges
    assert ("handoff", "__end__") in edges

    assert "handoff" in graph.nodes
    assert "reply" in graph.nodes
    assert "classify" in graph.nodes
    assert "tools" in graph.nodes
