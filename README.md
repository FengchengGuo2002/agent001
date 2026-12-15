# GFC Agent 001

基于 LangGraph 的电商售后客服 Agent：意图路由、工具调用、规则判定、幂等工单、人工接管、Web 工作台与评测。数据全部 mock，重点是展示一个可控、可评测、可观测的客服 Agent 工程结构。

## 能力

| 能力 | 实现 |
|---|---|
| 意图路由 | `classify` 五类意图：售前 / 订单 / 售后 / 闲聊 / 未知 |
| 订单与物流 | `get_order`、`track_logistics` |
| 售后窗口判定 | `check_after_sales`（7 天无理由 / 30 天质量问题，按签收日计算） |
| 知识检索 | `search_knowledge`，字符 2-gram + 平滑 IDF，回复带 `[编号]` 引用 |
| 工单与转人工 | 用户明确要求转人工时调用 `request_human`，工具幂等创建工单并进入 `handoff` 节点的人工队列 |
| 人工接管 | `waiting_human` / `human_active` 状态；人工回复后消息只入库不调模型，`/handoff/end` 结束并转回 Agent |
| 会话记忆 | `SqliteSaver` 持久化，`GFC_CHECKPOINT_DB` 可切 dev 库 |
| Web 界面 | 用户聊天页 `/`，人工客服工作台 `/human-agent` |
| 评测 | `eval/golden.jsonl` 10 条行为用例 + pytest 单元测试 |
| 可观测 | 逐节点 `updates` / `debug` 观测，可选 LangSmith 追踪 |

## 架构

```mermaid
graph TD
    __start__ --> classify
    classify --> reply
    reply -.-> __end__
    reply -.-> tools
    tools -.-> reply
    tools -.-> handoff
    handoff --> __end__
```

| 节点 / 函数 | 职责 |
|---|---|
| `classify` | 意图识别 |
| `reply` | 按意图拼提示词，带工具模型调用 |
| `route` | 有 `tool_calls` 去 `tools`，否则结束 |
| `tools` | 执行工具、回填 `ToolMessage`，带参数溯源校验 |
| `route_after_tools` | 出现 `request_human` 去 `handoff`，否则回 `reply` |
| `handoff` | 写转人工状态并回复提示（工单在 `request_human` 工具中创建） |

**转人工由工具触发**：只有用户明确要求时才调用 `request_human`；工具负责幂等创建工单并转人工，不再有单独的建单工具、二次确认和 `interrupt` 流程。

## 快速开始

```bash
uv sync
# 新建 .env：
# OPENAI_API_KEY=...
# OPENAI_BASE_URL=https://api.deepseek.com
# MODEL_NAME=deepseek-chat
# 可选：LangSmith 追踪（由 config.py 的 load_dotenv 加载）
# LANGSMITH_TRACING=true
# LANGSMITH_API_KEY=...
# LANGSMITH_PROJECT=gfc-agent-001
```

启动 Web 服务（建议用独立 dev 库）：

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run uvicorn app.api:app --reload --port 8000
```

- 用户聊天页：http://127.0.0.1:8000/
- 人工客服工作台：http://127.0.0.1:8000/human-agent

主要接口：

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/chat` | 用户发言；人工接管中只入库不调模型 |
| GET | `/tickets` | 工单列表（含 session 等待/服务状态） |
| GET | `/handoff/pending` | 等待/进行中的人工会话列表 |
| POST | `/reply` | 人工客服回复 |
| GET | `/threads/{thread_id}/messages` | 人工工作台看会话消息 |
| GET | `/threads/{thread_id}/last` | 用户页轮询人工最新回复 |
| POST | `/handoff/end` | 结束人工服务，回到 Agent |

评测与测试：

```bash
uv run python eval/run_eval.py
uv run pytest -q
```

## 目录

```text
src/app/
  api.py           FastAPI 接口
  static/          用户聊天页与人工工作台
  graph/           state / prompts / nodes / build / context
  tools/           order / after_sales / knowledge / tickets / human / registry
  data/            mock 订单物流、售后政策、工单、知识库
  rag/             检索
eval/              行为评测
tests/             单元测试
scripts/           各迭代验收脚本与观测脚本
docs/              PROJECT / TROUBLESHOOTING / PLAN
```

## 路线

| 迭代 | 内容 | 状态 |
|---|---|---|
| I1 | 单节点图 + 会话持久化 | 完成 |
| I2 | 工具调用 + 溯源校验 + 最小评测 | 完成 |
| I3 | 意图路由与分意图提示 | 完成 |
| I4 | RAG 知识库 | 完成 |
| I5 | 售后与政策判定 | 完成 |
| I6 | 工单与人工接管（工具触发） | 完成 |
| I7 | 转人工联动、异常兜底、dev 库隔离 | 完成 |
| I8 | FastAPI + 前端 + 人工工作台 | 进行中（SSE 流式待做） |

## 文档

- [docs/PROJECT.md](docs/PROJECT.md)：架构、设计、评测、FAQ
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)：问题记录与踩坑经历

## License

MIT
