
from app.graph.build import build_graph

def test_graph_shape():
    graph = build_graph().get_graph()
    assert {"classify", "reply", "tools"} <= set(graph.nodes)
    edges = {(edge.source, edge.target) for edge in graph.edges}

    assert ("__start__", "classify") in edges
    assert ("classify", "reply") in edges
    assert ("tools", "reply") in edges