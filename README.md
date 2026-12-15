# GFC Agent 001

基于 LangGraph 的电商售后客服 Agent：意图路由、工具调用、规则判定、幂等工单、人工接管、Web 工作台与评测。数据全部 mock，重点是展示一个可控、可评测、可观测的客服 Agent 工程结构。

## 能力

| 能力 | 实现 |
|---|---|
| 意图路由 | `classify` 五类意图：售前 / 订单 / 售后 / 闲聊 / 未知 |
| 订单与物流 | `get_order`、`track_logistics` |
| 售后窗口判定 | `check_after_sales`（7 天无理由 / 30 天质量问题，按签收日计算） |
| 知识检索 | `search_knowledge`，字符 2-gram + 平滑 IDF，回复带 `[编号]` 引用 |
| 工具与转人工 | 5 个工具：`get_order`、`track_logistics`、`check_after_sales`、`search_knowledge`、`request_human`；仅用户明确要求时调用 `request_human`，工具幂等创建/重新打开工单并进入 `handoff` 节点 |
| 人工接管 | `waiting_human` / `human_active` 状态；`/reply` 后人工接管，`/chat` 只存用户消息不调模型；`/handoff/end` 结束并转回 Agent；工单状态 `open → processing → closed` |
| 人工工作台 | 展示待人工/服务中会话、完整对话（用户 / 智能客服 / 人工客服）、回复与结束服务 |
| 会话记忆 | `SqliteSaver` 持久化；`GFC_CHECKPOINT_DB` 可切 dev 库；用户页支持“新对话” |
| API 分层 | `routers/agent.py` 智能客服侧，`routers/human.py` 人工客服侧，共享 `deps.py` / `schemas.py` |
| 评测 | `eval/golden.jsonl` 10 条行为用例 + pytest 单元测试 |
| 可观测 | 逐节点 `updates` / `debug` 观测，可选 LangSmith 追踪 |
| 部署 | 本地 `uvicorn` 或 Docker Compose（`.env` 注入、`agent_data` 数据卷持久化） |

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

**转人工由工具触发**：只有用户明确要求时才调用 `request_human`；该工具幂等创建 `other` 工单（已结束的工单再次申请时重新打开），`handoff` 节点写 `waiting_human` 状态。没有单独的建单工具、二次确认和 `interrupt` 流程。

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

本地启动（建议使用独立 dev 库）：

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
$env:GFC_TICKETS_DB = "tickets-dev.db"
uv run uvicorn app.api:app --reload --port 8000
```

Docker 启动：

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f web
```

- 用户聊天页：http://127.0.0.1:8000/
- 人工客服工作台：http://127.0.0.1:8000/human-agent
- Swagger：http://127.0.0.1:8000/docs

API 路由：

| 方法 | 路径 | 归属 | 说明 |
|---|---|---|---|
| POST | `/greet` | agent | 首次进入会话时写入欢迎语 |
| POST | `/chat` | agent | 用户发言；人工接管中只入库不调模型 |
| GET | `/` | agent | 用户聊天页面 |
| GET | `/threads/{thread_id}/last` | agent | 用户页轮询最新人工客服回复 |
| GET | `/threads/{thread_id}/history` | agent | 用户页恢复完整对话记录 |
| GET | `/human-agent` | human | 人工客服工作台页面 |
| GET | `/tickets` | human | 工单列表（附带 `waiting_human` / `human_active`） |
| GET | `/threads/{thread_id}/messages` | human | 人工工作台会话详情与消息 |
| POST | `/reply` | human | 人工客服回复，接管会话，工单 `open → processing` |
| POST | `/handoff/end` | human | 结束人工服务，回到 Agent，工单 `→ closed` |

评测与测试：

```bash
uv run python eval/run_eval.py
uv run pytest -q
```

## 目录

```text
src/app/
  api.py           FastAPI app 组装：只 include_router
  deps.py          共享 graph 与 config_for()
  schemas.py       请求模型
  routers/
    agent.py       智能客服（用户侧）路由
    human.py       人工客服（工作台侧）路由
  static/          用户聊天页 index.html、人工工作台 human_agent.html
  graph/           state / prompts / nodes / build / context
  tools/           order / after_sales / knowledge / human / registry
  data/            订单物流、售后政策、工单存储、知识库
  rag/             检索
  config.py / paths.py / llm.py
eval/              行为评测
tests/             单元测试
scripts/           各迭代验收脚本与观测脚本
docs/              PROJECT / TROUBLESHOOTING / VERIFY / PLAN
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
| I8 | FastAPI + 前端 + 人工工作台 | 进行中（API/前端/工作台已完成，SSE 流式待做） |

## 文档

- [docs/PROJECT.md](docs/PROJECT.md)：架构、设计、评测、FAQ
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)：问题记录与踩坑经历
- [docs/VERIFY.md](docs/VERIFY.md)：本地与 Docker 启动、功能验证清单

## License

MIT
