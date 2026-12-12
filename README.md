# GFC Agent 001

基于 LangGraph 的电商客服 Agent：工具调用、权限边界、人工接管、可评测。
用 LangGraph 把「分类 → 回复 → 工具 → 回复」编成可持久化、可评测的对话状态机。

## 架构

```mermaid
graph TD
    __start__ --> classify
    classify --> reply
    reply -.-> __end__
    reply -.-> tools
    reply -.-> handoff
    tools --> reply
    handoff --> __end__
```

| 节点 | 职责 |
|---|---|
| `classify` | 分诊：输出五类意图之一 |
| `reply` | 按意图拼提示词，带工具调用 |
| `route` | 先判转人工；有 `tool_calls` 去 `tools`，否则结束 |
| `tools` | 执行工具、回填 `ToolMessage`，环回 `reply` |
| `handoff` | `interrupt` 挂起，等待人工回填后继续 |

## 能力与边界

| 工具 | 作用 |
|---|---|
| `get_order` | 订单状态、金额、下单时间 |
| `track_logistics` | 承运商、运单号、最新节点、预计到达 |
| `check_after_sales` | 售后窗口判定（7 天无理由 / 30 天质量问题） |

写进提示词并且用评测验证过的边界：

- 查不到的数据一律说"查不到"，不编造单号、金额、时效。
- 工具参数里的订单号必须出现在用户消息中，否则不调工具、先反问。
- 退款到账、赔偿、改地址、补发：转人工。
- 明确要求转人工、涉及投诉/赔偿、售后超期且用户坚持：挂起转人工，不自行承诺。
- 与购物无关的请求：一句话拒答，拉回业务。
- 模糊问法先澄清，不猜订单号。

## 快速开始

```bash
uv sync
# 新建 .env，填两个变量（兼容 OpenAI 协议即可）
# OPENAI_API_KEY=...
# OPENAI_BASE_URL=https://api.deepseek.com
uv run python eval/run_eval.py
uv run python -m pytest -q
```

## 评测

| 类别 | 位置 | 是否联网 |
|---|---|---|
| 行为用例 | `eval/golden.jsonl` + `run_eval.py` | 是，每次真实调用模型 |
| 单元测试 | `tests/` | 否，毫秒级 |

当前结果：`eval` 7/7，`pytest` 23 passed。

## 目录

```
src/app/
  graph/   state / prompts / nodes / build
  tools/   order / after_sales / registry
  data/    订单与物流 mock、售后政策、转人工判定
eval/      行为评测
tests/     单元测试
scripts/   各迭代验收脚本
docs/      计划与基线
```

## 路线

| 迭代 | 内容 | 状态 |
|---|---|---|
| I1 | 单节点图 + 会话持久化 | 完成 |
| I2 | 工具调用 + 溯源校验 + 最小评测 | 完成 |
| I3 | 意图路由与分意图提示 | 完成 |
| I4 | RAG 知识库 | 待做 |
| I5 | 售后与政策判定 | 完成 |
| I6 | 人工接管（interrupt） | 完成 |

## License

MIT
