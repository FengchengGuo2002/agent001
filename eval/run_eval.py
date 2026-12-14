import json
from uuid import uuid4
from pathlib import Path
from app.graph.build import build_graph
from langchain_core.messages import HumanMessage, AIMessage
from app.paths import PROJECT_ROOT

GOLDEN = PROJECT_ROOT / "eval" / "golden.jsonl"
graph = build_graph()


def load_cases(path: Path) -> list[dict]:
    case_lst = []
    for case in path.read_text(encoding="utf-8").splitlines():
        case = case.strip()
        if not case:
            continue
        # load() 接受文件流，loads() 接受字符串
        case_lst.append(json.loads(case))
    return case_lst


def collect_tool_names(msgs: list) -> list[str]:
    names = []
    for m in msgs:
        if not isinstance(m, AIMessage):
            continue
        for t in m.tool_calls:
            names.append(t["name"])
    return names

def run_case(case: dict) -> dict:
    config = {
        "configurable": {
            "thread_id": f"eval-{uuid4().hex[:8]}",
            "recursion_limit": 10,
        }
    }
    out = graph.invoke({"messages": [HumanMessage(case["q"])]}, config)
    msgs = out["messages"]

    #  收集本轮所有助手文本
    answers = []
    for message in reversed(msgs):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, AIMessage) and message.content:
            answers.append(message.content)
    answers.reverse()

    return {
        "answer": "\n".join(answers),
        "tools": collect_tool_names(msgs),
        "count": len(msgs),
    }


def judge(case: dict, result: dict) -> str:
    """通过返回空串，失败返回原因。"""
    expect = case.get("expect_tools", [])
    if sorted(result["tools"]) != sorted(expect):
        return f"tools={result['tools']} 期望={expect}"

    limit = case.get("max_tools")
    if limit is not None and len(result["tools"]) > limit:
        return f"调用 {len(result['tools'])} 次，超过上限 {limit}"

    for item in case.get("must", []):
        words = [item] if isinstance(item, str) else item
        if not any(word in result["answer"] for word in words):
            return f"缺少关键词 {words}"

    for word in case.get("must_not", []):
        if word in result["answer"]:
            return f"出现禁用内容 {word}"

    return ""

def main() -> None:
    case_lst = load_cases(GOLDEN)
    passed = 0
    for case in case_lst:
        result = run_case(case)
        reason = judge(case, result)
        if reason:
            print(f"FAIL  {case['id']:<14} {reason}")
        else:
            passed += 1
            print(f"PASS  {case['id']:<14}")

    print(f"\n{passed}/{len(case_lst)} 通过")


if __name__ == "__main__":
    main()