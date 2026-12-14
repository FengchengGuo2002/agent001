from app.graph.build import build_graph

from langchain_core.messages import HumanMessage


def main() -> None:
    graph = build_graph()
    # checkpoint_config = {"configurable": {"thread_id": "uid_01"}}
    print("===v1结构图===")

    print(graph.get_graph().draw_ascii())
    print(graph.get_graph().draw_mermaid())

    # print ("===v2 第一次调用===")
    # out1 = graph.invoke({"messages": [HumanMessage("你好，你是谁")]}, config=checkpoint_config)
    # print("messages 长度：", len(out1["messages"]))
    # print("回答；", out1["messages"][-1].content)
    #
    # print("===v3 第一次调用(同graph对象)===")
    # out2 = graph.invoke({"messages": [HumanMessage("我刚刚问了什么")]}, config=checkpoint_config)
    # print("messages 长度：", len(out2["messages"]))
    # print("回答；", out2["messages"][-1].content)
    #
    # print("===v4 第一次调用(同graph对象)===")
    # out3 = graph.invoke({"messages": [HumanMessage("我刚刚问了什么")]}, config={"configurable": {"thread_id": "uid_02"}})
    # print("messages 长度：", len(out3["messages"]))
    # print("回答；", out3["messages"][-1].content)


if __name__ == "__main__":
    main()