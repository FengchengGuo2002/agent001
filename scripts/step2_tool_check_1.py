from app.graph.build import build_graph
from langchain_core.messages import HumanMessage
from rich import print as rprint

graph = build_graph()

config = {
    "configurable":{
        "thread_id":"step2_tool_check003"
    }
}

response = graph.invoke({
        """
        两个问法确定模型没有边调tool边回复
        结果1：
            type: AIMessage
            tool_calls: [{'name': 'get_order', 'args': {'order_id': 'A1001'}, 'id': 'call_00_yg1xIpa1b6InnFsAgS8k6183', 'type': 'tool_call'}]
            content: ''
        结果2：
            type: AIMessage
            tool_calls: []
            content: '请提供订单号，我帮您查一下物流。'        
        """
        # "messages":[HumanMessage("帮我查下 A1001 的订单状态")],
        "messages":[HumanMessage("我的快递到哪了")],

    },config=config
)
last_response = response["messages"][-1]
rprint(response)
print("type:", type(last_response).__name__)
print("tool_calls:", last_response.tool_calls)
print("content:", repr(last_response.content))

if not last_response.tool_calls:
    print("没走工具")
