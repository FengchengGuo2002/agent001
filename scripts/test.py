from langchain_core.messages import HumanMessage

from app.graph.build import build_graph

graph = build_graph()

config = {
    "configurable":{
        "thread_id": "route-1"
    }
}

graph.invoke({"messages": [HumanMessage("A1001 到哪了？")]}, config)
print(graph.get_state(config).values.get("intent"))