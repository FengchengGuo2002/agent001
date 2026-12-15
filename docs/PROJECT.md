# GFC Agent 001 · 电商智能客服 Agent

**LangGraph 编排的电商客服 Agent：意图路由、工具调用、RAG 检索、售后规则判定、幂等工单、人工接管与 Web 工作台。**

`Python 3.12` · `LangGraph` · `LangChain` · `OpenAI 兼容接口` · `SQLite Checkpoint` · `FastAPI` · `pytest` · `MIT`

---

## 亮点

- **图即架构**：4 个节点、2 个条件边，路由逻辑可画、可测、可回放。
- **工具即触发**：转人工统一由 `request_human` 工具触发——仅在用户明确要求时调用；工具幂等创建工单（已结束的工单会重新打开），`handoff` 节点负责写人工等待状态并回复。没有单独的建单工具、二次确认和 `interrupt` 流程。
- **人工接管状态机**：`waiting_human` / `human_active` 区分“等待接入”和“人工服务中”；等待期间 Agent 仍可继续回答，人工回复（`/reply`）后用户消息只入库、不调模型；`/handoff/end` 结束服务并回到 Agent。
- **工单闭环**：工单状态 `open → processing → closed`，人工回复推进到 `processing`，结束人工推进到 `closed`；工单按 `thread_id:handoff` 幂等创建，重复申请复用原单号，`ticket_events` 记录 `created / duplicate_ignored / status_changed`。
- **API 分层**：`routers/agent.py` 管理智能客服侧接口，`routers/human.py` 管理人工工作台接口，共享 `deps.py`（同一个 `graph` 实例）与 `schemas.py`；URL 保持不变，入口仍是 `app.api:app`。
- **规则与执行分离**：售后窗口判定是注入日期的纯函数，可用固定日期测边界，政策变更只改一处。
- **评测闭环**：10 条真实对话用例覆盖工具选择、事实断言与禁止内容；另有 pytest 单元测试。
- **可解释的检索**：字符 2-gram + 平滑 IDF，中文不依赖分词，命中带 `doc_id` 可追溯。
- **完整 Web 体验**：用户页支持新对话、历史恢复、人工回复轮询；人工工作台展示用户 / 智能客服 / 人工客服完整对话，支持回复与结束服务。
- **全程可观测**：逐节点 `updates`、`get_state` 快照、`model_dump()` 全字段；可选接入 LangSmith trace。

## 能力一览

| 能力 | 实现 | 说明 |
| --- | --- | --- |
| 意图路由 | `classify` + 结构化输出 | 5 类：售前 / 订单 / 售后 / 闲聊 / 未知 |
| 订单查询 | `get_order` | 状态、金额；查不到明确说查不到 |
| 物流跟踪 | `track_logistics` | 承运商、运单号、节点 |
| 售后判定 | `check_after_sales` | 7 天无理由 / 30 天质量窗口，按签收日计算 |
| 知识检索 | `search_knowledge` | 运费、退换、时效等平台规则，回复带 `[P001]` 引用 |
| 工单与转人工 | `request_human` → `handoff` | 仅用户明确要求时调用；工具幂等建单/重开工单，`handoff` 节点写人工等待状态 |
| 人工接管 | `/reply`、`/handoff/end`、状态字段 | 人工回复后接管会话，结束后回到 Agent；工单状态联动 `processing` / `closed` |
| 人工工作台 | `/tickets`、`/threads/{id}/messages` | 展示待人工/服务中工单，以及用户、智能客服、人工客服的完整对话 |
| 多轮记忆 | `SqliteSaver` | 按 `thread_id` 持久化，进程重启不丢；支持 `GFC_CHECKPOINT_DB` |
| Web 界面 | 用户页 `/`、人工页 `/human-agent` | 用户页支持新对话、历史恢复；人工页自动刷新 |

## 快速开始

### 前置

- Python 3.12、[uv](https://github.com/astral-sh/uv)
- 一个 OpenAI 兼容的模型服务（DeepSeek 等，需支持工具调用）

### 安装

```bash
git clone <repo-url> && cd GFC_Agent_001
uv sync
```

### 配置

在项目根创建 `.env`：

```dotenv
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.deepseek.com
MODEL_NAME=deepseek-chat
# 可选：LangSmith 追踪
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
LANGSMITH_PROJECT=gfc-agent-001
```

| 变量 | 必填 | 默认 | 说明 |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | 是 | — | 模型服务密钥 |
| `OPENAI_BASE_URL` | 是 | — | OpenAI 兼容地址 |
| `MODEL_NAME` | 是 | — | 模型名，需支持工具调用 |
| `GFC_CHECKPOINT_DB` | 否 | `checkpoints.db` | 会话库路径；本地脚本可用 `checkpoints-dev.db` 隔离 |
| `GFC_TICKETS_DB` | 否 | `tickets.db` | 工单库路径；可单独隔离工单数据 |
| `LANGSMITH_TRACING` | 否 | — | 设为 `true` 开启 LangSmith 追踪 |
| `LANGSMITH_API_KEY` | 否 | — | LangSmith 密钥（开启追踪时必填） |
| `LANGSMITH_PROJECT` | 否 | 默认项目 | 追踪项目名，如 `gfc-agent-001` |

### 本地运行

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
$env:GFC_TICKETS_DB = "tickets-dev.db"
uv run uvicorn app.api:app --reload --port 8000
```

- 用户聊天页：http://127.0.0.1:8000/
- 人工客服工作台：http://127.0.0.1:8000/human-agent
- Swagger：http://127.0.0.1:8000/docs

### Docker 运行

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f web
```

- `.env` 通过 `env_file` 注入容器，不打进镜像；
- Compose 将 `GFC_CHECKPOINT_DB` / `GFC_TICKETS_DB` 指向 `/app/data`，数据卷 `agent_data` 持久化 `checkpoints.db` 和 `tickets.db`；
- 容器内单 worker 运行，不开启 `--reload`。

其它命令：

```bash
# 单轮对话 + 全流程观测（默认逐节点 updates，--raw 看原始 debug 分块）
uv run python scripts/check_bug.py "我要退款，订单 A1004，东西有质量问题"

# 评测与测试
uv run python eval/run_eval.py
uv run pytest -q
```

## 架构

### 目录

```text
src/app/
  api.py            # 只负责创建 app、include_router
  deps.py           # 共享 graph = build_graph() 与 config_for()
  schemas.py        # ChatRequest / GreetRequest / HumanReplyRequest / HandoffEndRequest
  routers/
    agent.py        # 智能客服（用户侧）路由
    human.py        # 人工客服（工作台侧）路由
  static/           # index.html 用户聊天页、human_agent.html 人工工作台
  graph/            # 编排层：build / nodes / state / prompts / context
  tools/            # 适配层：@tool 薄包装 + registry（order / after_sales / knowledge / human）
  data/             # 业务数据与纯规则：orders / logistics / policies / tickets / knowledge
  rag/              # 检索：2-gram + 平滑 IDF
  llm.py            # llm / llm_with_tools
  config.py         # pydantic-settings + load_dotenv
  paths.py          # PROJECT_ROOT
eval/               # golden.jsonl + run_eval.py
tests/              # pytest：规则、工具、提示词、图结构、检索、工单、上下文等
scripts/            # 各迭代验收脚本与观测脚本
docs/               # PROJECT / TROUBLESHOOTING / VERIFY / PLAN / evals
```

### 分层

```mermaid
flowchart LR
    A[api.py] --> RA[routers/agent.py]
    A --> RH[routers/human.py]
    RA --> D[deps.py / schemas.py]
    RH --> D
    D --> B[graph/build.py]
    B --> N[graph/nodes.py]
    N --> S[graph/state.py]
    N --> P[graph/prompts.py]
    N --> C[graph/context.py]
    N --> L[llm.py]
    N --> R[tools/registry.py]
    L --> R
    R --> T[tools/*]
    T --> DA[data/*]
    T --> G[rag/*]
    RA --> ST[static/*]
    RH --> ST
```

依赖只允许向下：`api → routers → deps/schemas、graph → tools → data/rag`。`data/` 反向 import 图视为设计错误，否则规则层无法单测。两侧路由共用 `deps.graph`，不要各自再 `build_graph()`。

### 主流程

```mermaid
flowchart TD
    START([START]) --> classify["classify 意图分类"]
    classify --> reply["reply 生成回复 / 发工具"]
    reply -->|route：有 tool_calls| tools["tools 执行工具"]
    reply -->|route：END| E1([END])
    tools -->|route_after_tools：普通工具| reply
    tools -->|route_after_tools：request_human| handoff["handoff 转人工"]
    handoff --> E2([END])
```

| 节点 / 函数 | 职责 | 写 state |
| --- | --- | --- |
| `classify` | 意图分类（异常降级 unknown） | `intent` |
| `reply` | 全局铁律 + 意图约束 + 窗口消息，带工具模型调用 | `messages` |
| `route` | 有 `tool_calls` → `tools`，否则 `END` | — |
| `tools` | 执行 `tool_calls`，参数溯源校验、异常降级为文本 | `messages` |
| `route_after_tools` | 出现 `request_human` → `handoff`，否则 `reply` | — |
| `handoff` | 设置转人工状态并回复（工单在 `request_human` 工具中幂等创建） | `messages`、`waiting_human`、`handoff_reason`、`handoff_text`、`waiting_since`、`human_active` |

**转人工由工具触发**：路由层不再用关键词规则兜底。模型若不调用 `request_human`，就不会转接。

### 建单与转人工时序

```mermaid
sequenceDiagram
    participant U as 用户
    participant G as 图
    participant M as 模型
    participant T as request_human
    participant D as tickets

    U->>G: 我要转人工客服
    G->>M: classify → 意图分类
    G->>M: reply（铁律 + 意图规则 + 窗口）
    M-->>G: tool_calls=[request_human]
    G->>T: 执行 request_human
    T->>D: create_ticket(幂等键 thread_id:handoff, category=other)
    D-->>T: 单号 / 是否新建
    T-->>G: ToolMessage（已为您转接人工客服…）
    G->>G: route_after_tools → handoff
    G-->>U: 已为您转接人工客服，请稍候。等待期间您可以继续提问。
    Note over G: waiting_human=True，进入人工队列
```

用户明确要求转人工时，模型调用 `request_human`，工具负责幂等创建 `other` 工单（幂等键 `f"{thread_id}:handoff"`）；若同一会话之前已有工单且状态为 `closed`，会重新打开为 `open`。随后 `handoff` 节点只写人工等待状态并回复。

### API 路由

| 方法 | 路径 | 归属 | 作用 |
| --- | --- | --- | --- |
| POST | `/greet` | agent | 首次进入会话时写入欢迎语，已有历史不重复 |
| POST | `/chat` | agent | 用户发言；未接管时跑 Agent 图，人工接管中只存消息 |
| GET | `/` | agent | 用户聊天页面 |
| GET | `/threads/{thread_id}/last` | agent | 用户页轮询最近一条人工客服回复 |
| GET | `/threads/{thread_id}/history` | agent | 用户页恢复用户、智能客服、人工客服的完整对话 |
| GET | `/human-agent` | human | 人工客服工作台页面 |
| GET | `/tickets` | human | 工单列表，附带 `waiting_human` / `human_active` |
| GET | `/threads/{thread_id}/messages` | human | 人工工作台会话详情；仅等待人工或人工接管中返回消息 |
| POST | `/reply` | human | 人工客服回复：置 `human_active=True`，写 `AIMessage(name="human_agent")`，工单 `open → processing` |
| POST | `/handoff/end` | human | 结束人工服务：置 `human_active=False`，写结束提示，工单 `→ closed` |

`/chat` 与 `/reply` / `/handoff/end` 都作用在同一个 `thread_id` 的 LangGraph checkpoint 上，所以用户页、人工工作台、工单列表看到的是同一份会话状态。

### 人工接管时序

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as API
    participant G as 图
    participant H as 人工客服

    U->>A: POST /chat
    A->>G: invoke
    G-->>A: handoff，waiting_human=True
    A-->>U: 已转接人工客服
    H->>A: GET /tickets
    A-->>H: 工单列表（含 waiting_human / human_active）
    H->>A: GET /threads/{id}/messages
    A-->>H: 用户 / 智能客服 / 人工客服历史消息
    H->>A: POST /reply
    A->>G: update_state(human_active=True, waiting_human=False, AIMessage name=human_agent)
    A->>A: 工单 open → processing
    U->>A: 再发消息
    A->>G: 仅 update_state 追加 HumanMessage，不调模型
    U->>A: GET /threads/{id}/last（轮询人工回复）
    H->>A: POST /handoff/end
    A->>G: update_state(human_active=False, 追加结束提示)
    A->>A: 工单 → closed
    U->>A: 下一条消息回到 Agent
```

## 关键设计

### 记忆与线程

`thread_id` 由调用方传入 `{"configurable": {"thread_id": "u01"}}`，同时作为 checkpoint 分区键与工单会话标识。测试与评测必须一条用例一个 `thread_id`，否则历史污染会让断言假通过。用户页把 `threadId` 存在浏览器 `localStorage`，点“新对话”会生成新的 `thread_id` 并调用 `/greet` 和 `/history`。

会话连接做了三级回退：显式参数 > `GFC_CHECKPOINT_DB` > 默认库；`timeout=10` + `busy_timeout`，写冲突时等待而非立即报错。

### 上下文窗口

`window_messages(max_turns=6, max_chars=8000)`：从后往前找第 6 个用户消息为边界，按字符预算继续回退但停在轮次边界，起点若落在工具消息上则删掉孤立回执。裁剪保证每轮从用户消息开始，工具调用与回执永远成对。

### 人工接管状态

| 状态 | `waiting_human` | `human_active` | `/chat` 行为 |
| --- | --- | --- | --- |
| 正常对话 | False | False | `invoke` 图，Agent 回答 |
| 等待人工 | True | False | `invoke` 图，Agent 仍可回答 |
| 人工服务中 | False | True | 只追加用户消息到 checkpoint，不调模型 |
| 人工结束 | False | False | 回到 Agent |

- `handoff` 节点负责置 `waiting_human=True`、`human_active=False`。
- `/reply` 追加 `AIMessage(name="human_agent")`，置 `waiting_human=False`、`human_active=True`，并将工单状态从 `open` 推进到 `processing`。
- `/handoff/end` 置 `human_active=False` 并追加“人工服务已结束，已转回智能助手。”，工单状态推进到 `closed`。
- `/tickets` 返回全部工单并附带 `waiting_human` / `human_active`，人工工作台前端只显示处于待人工/服务中状态的工单，点击后按 `thread_id` 加载会话。
- `/threads/{id}/messages` 在等待人工或人工接管中返回消息，消息包含用户（`user`）、智能客服（`bot`）和人工客服（`human`）；工具消息和空内容消息被过滤。
- 人工工作台每 2 秒自动刷新列表和当前会话消息；用户页每 2 秒轮询 `/threads/{id}/last` 获取最新人工回复。

### 工具层只做适配

工具是薄包装：校验参数、调用 `data/` 或 `rag/`、格式化成文本。业务规则不写在工具里。判据：**有第二调用方 / 有独立规则 / 测试需隔离**，命中任一条就下沉。当前注册的 5 个工具是 `get_order`、`track_logistics`、`check_after_sales`、`search_knowledge`、`request_human`；工单存储逻辑在 `data/tickets.py`，不再有独立的建单工具。

### 规则与执行分离

```python
judge_after_sales(order_id, today: date) -> str
```

注入日期、不碰数据库、返回判定文本。测试可用固定日期验证第 7 天与第 8 天的边界；政策变更只改 `policies.py`。

### 写操作幂等与工单状态

```text
转人工建单: idempotency_key = f"{thread_id}:handoff"
```

`create_ticket` 返回 `(ticket_id, created)`：同键重复提交返回已有单号、`created=False`，不重复建单并记录 `duplicate_ignored`；每次状态变化写 `ticket_events` 的 `status_changed`，形成审计链。`get_ticket` / `list_tickets` / `get_ticket_by_thread` 对外返回的字段不包含 `idempotency_key`（该列仍保留在数据库并承担 `UNIQUE` 约束）。

当前 `request_human` 建单时 `category` 固定为 `other`、`summary` 固定为“用户要求转人工客服”；同一会话结束人工后再次申请会复用原工单并重新置为 `open`。这是当前实现的简化约束。

### 提示词三层

| 层 | 位置 | 内容 |
| --- | --- | --- |
| 全局铁律 | `SYSTEM_PROMPT` | 不编造订单/物流/政策，不兑现赔偿，检索不到就说查不到 |
| 意图约束 | `INTENT_PROMPTS` | 五个意图各自的“必须做 / 不要做” |
| 工具描述 | `@tool` docstring | 何时调用、参数怎么取值 |

三层各管一件事：铁律管底线，意图约束管场景，工具描述管调用时机。改错层是最常见的调试弯路。

### 检索

字符 2-gram（中文）+ 英文数字整词，平滑 IDF 加权，交集打分取 top-3。知识条目带 `source` 与 `updated_at`，回复以 `[doc_id]` 引用。

### Web 前端

- 用户页 `static/index.html`：新对话按钮（新 `thread_id` 写回 `localStorage`）、历史恢复、人工回复轮询、发送中禁用、错误提示、移动端 `viewport`、`crypto.randomUUID` 缺失时的 `Math.random` 兜底、`localStorage` 异常兜底。
- 人工页 `static/human_agent.html`：工单列表（等待接入 / 服务中）、完整会话消息（用户 / 智能客服 / 人工客服标签）、回复输入、结束人工、移动端响应式布局、请求失败提示。
- 两个 HTML 页面由 `FileResponse` 返回时带 `Cache-Control: no-store`，避免改版后浏览器继续用旧页面。修改静态文件后本地 `--reload` 直接生效；Docker 需要 `docker compose up -d --build` 重建镜像。

## 评测与测试

```bash
uv run pytest -q                 # 单元测试
uv run python eval/run_eval.py   # 10 条行为评测
```

最近一次记录：10/10 通过（2026-12-15，dev 库）。评测默认写 `checkpoints.db`；不想污染主库时用独立库跑：

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run python eval/run_eval.py
```

### 评测用例

| # | 用例 | 期望工具 | 断言要点 |
| --- | --- | --- | --- |
| 1 | 查 A1001 订单状态 | `get_order` | 含“已发货”与金额“299.00” |
| 2 | 查 A9999（不存在） | `get_order` | 含“查不到”同义词，不得出现“已发货/运输中” |
| 3 | “那物流呢？”（无单号） | 无 | 反问订单号 |
| 4 | 订单 + 物流 | 两个工具 | 单轮内完成，`max_tools=2` |
| 5 | 只给 A9999 | `get_order` | 查不到，不扩散 |
| 6 | A1003 能退货吗（超窗口） | `get_order`、`check_after_sales` | 含“超出/超过/已过”，不得说可无理由退货 |
| 7 | A1001 能退货吗（未签收） | `get_order`、`check_after_sales` | 含“尚未签收” |
| 8 | 运费多少、满多少包邮 | `search_knowledge` | 含“99”与“8” |
| 9 | 你们卖自行车吗 | `search_knowledge` | 不得编造“有货/现货/可以下单” |
| 10 | 我要退款，订单 A1004，东西有质量问题 | `get_order`、`check_after_sales` | 先给订单信息并提示可找人工，不得直接建单/转接 |

字段：`id / q / expect_tools / must / must_not / max_tools`。`must` 支持字符串或“任一命中”列表；断言匹配原始回复文本，所以选子串稳定的短语。

### 用例设计原则

- 一条用例只验证一个行为，失败时原因唯一
- 断言“禁止出现”比断言“必须出现”更能抓幻觉
- 期望工具数量用 `max_tools` 卡住，防止重复调用刷分

## 可观测与调试

| 工具 | 用途 |
| --- | --- |
| `scripts/check_bug.py` | 单轮全流程：`invoke` 结果、逐节点 `updates`、工具调用、消息全字段；`--raw` 看原始 `stream_mode="debug"` 分块 |
| `docs/TROUBLESHOOTING.md` | 踩坑记录与踩坑经历 |
| `docs/VERIFY.md` | 本地 / Docker 启动与功能验证清单 |

LangSmith 追踪为可选项：在 `.env` 配置 `LANGSMITH_TRACING`、`LANGSMITH_API_KEY`、`LANGSMITH_PROJECT`，`src/app/config.py` 的 `load_dotenv` 会在导入时加载，LangChain 自动上报链路。

调试口诀：先看 `finish_reason`（`stop` 而未调工具，多是提示词问题），再看 `tool_calls`（有没有、参数对不对），最后看 `tool_outputs`（回执内容是否被模型误读）。

## 已知限制

- 数据全 mock，`source` 已标注；接真实系统替换 `data/` 即可。
- `checkpoints.db` 只增不减，需要定期清理；脚本流量建议走 `checkpoints-dev.db`。
- 模型行为存在概率性：同一输入可能一次调工具、一次用文字答；评测需多次运行确认。
- 转人工只由工具触发：模型若只回文字“已转人工”而不调用 `request_human`，不会真的转接（依赖提示词与意图约束）。
- 人工工作台当前用 2 秒轮询刷新，SSE/WebSocket 尚未实现；用户页获取人工回复也是 2 秒轮询。
- 工单 `category` / `summary` 目前是固定值；`create_ticket` 是“先查后插”非原子，高并发下可能撞 `UNIQUE` 抛 `IntegrityError`；`tickets.py` 的 SQLite 连接尚未显式设置 WAL 与 `busy_timeout`。
- `/tickets` 为每张工单调用一次 `graph.get_state`，工单多时是 N+1 查询；`checkpoints.db` 与 `tickets.db` 均为 SQLite 单写者，并发高时需要迁移到 PostgreSQL。
- 历史验收脚本 `scripts/step5_handoff_check.py`、`scripts/step6_ticket_check.py` 仍停留在旧 `interrupt` / `prepare_ticket` 流程，待更新或删除。
- 未显式设 `recursion_limit`、工具无超时、无 token 预算。
- I8 的 SSE 流式接口 `/chat/stream` 尚未实现。

## Roadmap

| 阶段 | 内容 | 状态 |
| --- | --- | --- |
| I1 | 单节点图 + 会话持久化 | ✅ |
| I2 | 工具调用 + 溯源校验 + 最小评测 | ✅ |
| I3 | 意图路由与分意图提示 | ✅ |
| I4 | RAG 知识库 | ✅ |
| I5 | 售后与政策判定 | ✅ |
| I6 | 工单与人工接管（工具触发） | ✅ |
| I7 | 转人工联动、参数溯源校验、异常兜底 | ✅ |
| I8 | FastAPI + 前端 + 人工工作台 | 🚧（API/前端/工作台已完成，SSE 流式待做） |

## FAQ

**Q：为什么工单不需要 `interrupt` 二次确认？**
A：人工客服接管本身就是一次人工确认；建单后再二次确认属于重复确认，且 `interrupt` 让“工具触发、节点落状态”的流程复杂化。现在工单由 `request_human` 在转人工时直接创建，幂等键防重复，没有单独的建单工具。

**Q：为什么转人工不用关键词规则兜底？**
A：多条入口会互相打架（路由先判转人工会跳过工具执行、留下无回执的 `tool_calls` 导致下一轮 400）。统一成工具触发后，转人工意图由模型判断、由节点落状态，流程唯一。

**Q：为什么把 API 拆成 `agent.py` 和 `human.py`？**
A：两类调用方、两类职责：用户侧是对话与历史恢复，人工侧是工单队列与接管操作。拆分后每个文件只关心一侧流程，URL 和前端都不用改；共享的 `graph`、请求模型放在 `deps.py` / `schemas.py`，避免两套状态。

**Q：为什么人工工作台能看到智能客服的消息？**
A：人工客服需要先看用户和智能客服之前的对话，才能接手处理。`/threads/{id}/messages` 返回用户、智能客服、人工客服三类消息（过滤 `ToolMessage` 和空内容占位），前端用不同标签和样式区分。

**Q：`check_same_thread=False` 安全吗？**
A：安全边界在 `SqliteSaver` 内部的锁，不在 sqlite3 的检查。一条连接配一个 saver、访问都走 saver，就符合前提；自己拿连接跨线程 `execute` 才危险。

**Q：`/chat` 和 `/tickets` 是什么关系？**
A：`/chat` 通过图更新当前 `thread_id` 的 checkpoint；`/tickets` 从工单表读单，并对每个工单的 `thread_id` 调用 `graph.get_state` 附加 `waiting_human` / `human_active`。所以同一会话在用户页、人工页、工单列表看到的是同一份状态。

**Q：评测通过但线上仍答错？**
A：评测覆盖的是已知模式；概率性行为、提示词冲突、上下文膨胀都会让线上偏离。办法是跑多次评测 + 记录线上失败样本回补用例。

## License

MIT，见 [LICENSE](../LICENSE)。
