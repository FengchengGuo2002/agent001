# GFC Agent 001 · 电商智能客服 Agent

**LangGraph 编排的电商客服 Agent：意图路由、工具调用、RAG 检索、售后规则判定、幂等工单、人工接管与 Web 工作台。**

`Python 3.12` · `LangGraph` · `LangChain` · `OpenAI 兼容接口` · `SQLite Checkpoint` · `FastAPI` · `pytest` · `MIT`

---

## 亮点

- **图即架构**：4 个节点、2 个条件边，路由逻辑可画、可测、可回放。
- **工具即触发**：转人工由工具触发——仅在用户明确要求时调用 `request_human`，该工具负责幂等创建工单并进入 `handoff` 节点，不再有单独的建单工具、二次确认和 `interrupt` 流程。
- **人工接管状态机**：`waiting_human` / `human_active` 区分“等待接入”和“人工服务中”；等待期间 Agent 可继续答，人工回复后消息只入库不调模型，`/handoff/end` 结束人工服务后回到 Agent。
- **写操作幂等**：工单按 `thread_id + category + md5(summary)` 去重，重复提交返回原单号，并写入 `ticket_events` 审计。
- **规则与执行分离**：售后窗口判定是注入日期的纯函数，可用固定日期测边界，政策变更只改一处。
- **评测闭环**：10 条真实对话用例覆盖工具选择、事实断言与禁止内容。
- **可解释的检索**：字符 2-gram + 平滑 IDF，中文不依赖分词，命中带 `doc_id` 可追溯。
- **全程可观测**：逐节点 `updates`、`get_state` 快照、`model_dump()` 全字段；可选接入 LangSmith trace。

## 能力一览

| 能力 | 实现 | 说明 |
| --- | --- | --- |
| 意图路由 | `classify` + 结构化输出 | 5 类：售前 / 订单 / 售后 / 闲聊 / 未知 |
| 订单查询 | `get_order` | 状态、金额；查不到明确说查不到 |
| 物流跟踪 | `track_logistics` | 承运商、运单号、节点 |
| 售后判定 | `check_after_sales` | 7 天无理由 / 30 天质量窗口，按签收日计算 |
| 知识检索 | `search_knowledge` | 运费、退换、时效等平台规则，回复带 `[P001]` 引用 |
| 工单与转人工 | `request_human` → `handoff` | 仅用户明确要求时调用；工具侧幂等创建 other 工单并审计，handoff 节点写人工状态并进入人工队列 |
| 人工接管 | `/reply`、`/handoff/end`、状态字段 | 人工回复后接管会话，结束后回到 Agent；工作台左列按工单展示待人工会话 |
| 多轮记忆 | `SqliteSaver` | 按 `thread_id` 持久化，进程重启不丢 |
| Web 工作台 | FastAPI + 静态页 | 用户页 `/`，人工客服页 `/human-agent` |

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
| `GFC_CHECKPOINT_DB` | 否 | `checkpoints.db` | 会话库路径；脚本可用 `checkpoints-dev.db` 隔离 |
| `LANGSMITH_TRACING` | 否 | — | 设为 `true` 开启 LangSmith 追踪 |
| `LANGSMITH_API_KEY` | 否 | — | LangSmith 密钥（开启追踪时必填） |
| `LANGSMITH_PROJECT` | 否 | 默认项目 | 追踪项目名，如 `gfc-agent-001` |

### 运行

```powershell
# 启动 Web 服务（建议独立 dev 库）
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run uvicorn app.api:app --reload --port 8000
```

- 用户聊天页：http://127.0.0.1:8000/
- 人工客服工作台：http://127.0.0.1:8000/human-agent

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
  graph/          # 编排层：build / nodes / state / prompts / context
  tools/          # 适配层：@tool 薄包装 + registry（order / after_sales / knowledge / tickets / human）
  data/           # 业务数据与纯规则：orders / policies / tickets / knowledge
  rag/            # 检索：2-gram + 平滑 IDF
  api.py          # FastAPI 接口：/chat /tickets /reply /handoff/end /handoff/pending 等
  static/         # index.html 用户聊天页、human_agent.html 人工工作台
  llm.py          # llm / llm_with_tools
  config.py       # pydantic-settings
  paths.py        # PROJECT_ROOT
eval/             # golden.jsonl + run_eval.py
tests/            # pytest：规则、工具、提示词、图结构、检索、工单
scripts/          # 各迭代的一次性验收脚本 + 观测工具
docs/             # PLAN / TROUBLESHOOTING / PROJECT
```

### 分层

```mermaid
flowchart LR
    B[build.py] --> N[nodes.py]
    N --> S[state.py]
    N --> P[prompts.py]
    N --> C[context.py]
    N --> L[llm.py]
    N --> R[registry.py]
    L --> R
    R --> T[tools/*]
    T --> D[data/*]
    T --> G[rag/*]
    A[api.py] --> B
    A --> ST[static/*]
```

依赖只允许向下：`graph / api → llm/registry → tools → data/rag`。`data/` 反向 import 图视为设计错误，否则规则层无法单测。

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

**转人工由工具触发**：路由层不再用关键词规则兜底。模型若不调用工具，就不会转接。

### 建单与转人工时序

```mermaid
sequenceDiagram
    participant U as 用户
    participant G as 图
    participant M as 模型
    participant T as tools
    participant D as tickets

    U->>G: 我要转人工客服
    G->>M: classify → after_sales（或对应意图）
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

用户明确要求转人工时，模型调用 `request_human`，工具负责幂等创建 `other` 工单（幂等键 `f"{thread_id}:handoff"`），随后 `handoff` 节点只写人工等待状态并回复。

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
    H->>A: GET /handoff/pending
    H->>A: GET /threads/{id}/messages
    H->>A: POST /reply
    A->>G: update_state(human_active=True, waiting_human=False, AIMessage name=human_agent)
    U->>A: 再发消息
    A->>G: 仅 update_state 追加 HumanMessage，不调模型
    U->>A: GET /threads/{id}/last（轮询人工回复）
    H->>A: POST /handoff/end
    A->>G: update_state(human_active=False, 追加结束提示)
    U->>A: 下一条消息回到 Agent
```

## 关键设计

### 记忆与线程

`thread_id` 由调用方传入 `{"configurable": {"thread_id": "u01"}}`，同时作为 checkpoint 分区键与工单会话标识。测试与评测必须一条用例一个 `thread_id`，否则历史污染会让断言假通过。

连接做了三级回退：显式参数 > `GFC_CHECKPOINT_DB` > 默认库；`timeout=10` + `busy_timeout`，写冲突时等待而非立即报错。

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
- `/reply` 追加 `AIMessage(name="human_agent")`，置 `waiting_human=False`、`human_active=True`。
- `/handoff/end` 置 `human_active=False` 并追加“人工服务已结束，已转回智能助手。”。
- `/tickets` 返回全部工单并附带 `waiting_human` / `human_active`，人工工作台左列只显示处于待人工/服务中状态的工单，点击后按 `thread_id` 加载会话。
- `/handoff/pending` 返回所有 `waiting_human` 或 `human_active` 的会话；`/threads/{id}/messages` 仅在这两种状态下返回消息。

### 工具层只做适配

工具是薄包装：校验参数、调用 `data/` 或 `rag/`、格式化成文本。业务规则不写在工具里。判据：**有第二调用方 / 有独立规则 / 测试需隔离**，命中任一条就下沉。

### 规则与执行分离

```python
judge_after_sales(order_id, today: date) -> str
```

注入日期、不碰数据库、返回判定文本。测试可用固定日期验证第 7 天与第 8 天的边界；政策变更只改 `policies.py`。

### 写操作幂等

```text
准备建单: idempotency_key = f"{thread_id}:{category}:{md5(summary)[:8]}"
直接转人工: idempotency_key = f"{thread_id}:handoff"
```

`create_ticket` 返回 `(ticket_id, created)`：同键重复提交返回已有单号、`created=False`，不重复建单；每次状态变化写 `ticket_events`，形成审计链。

### 提示词三层

| 层 | 位置 | 内容 |
| --- | --- | --- |
| 全局铁律 | `SYSTEM_PROMPT` | 不编造订单/物流/政策，不兑现赔偿，检索不到就说查不到 |
| 意图约束 | `INTENT_PROMPTS` | 五个意图各自的“必须做 / 不要做” |
| 工具描述 | `@tool` docstring | 何时调用、参数怎么取值 |

三层各管一件事：铁律管底线，意图约束管场景，工具描述管调用时机。改错层是最常见的调试弯路。

### 检索

字符 2-gram（中文）+ 英文数字整词，平滑 IDF 加权，交集打分取 top-3。知识条目带 `source` 与 `updated_at`，回复以 `[doc_id]` 引用。

## 评测与测试

```bash
uv run pytest -q                 # 单元测试
uv run python eval/run_eval.py   # 10 条行为评测（最近一次 10/10：2026-12-15，dev 库）
```

评测默认写 `checkpoints.db`；不想污染主库时用独立库跑：

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run python eval/run_eval.py
```

### 评测用例

| # | 用例 | 期望工具 | 断言要点 |
| --- | --- | --- | --- |
| 1 | 查 A1001 订单状态 | `get_order` | 含“已发货”与金额 |
| 2 | 查 A9999（不存在） | `get_order` | 含“查不到”同义词，不得出现“已发货/运输中” |
| 3 | “那物流呢？”（无单号） | 无 | 反问订单号 |
| 4 | 订单 + 物流 | 两个工具 | 单轮内完成，`max_tools=2` |
| 5 | 只给 A9999 | `get_order` | 查不到，不扩散 |
| 6 | A1003 能退货吗（超窗口） | `check_after_sales` | 含“7 天”，不得说可无理由退货 |
| 7 | A1001 能退货吗（未签收） | `check_after_sales` | 含“尚未签收” |
| 8 | 运费多少、满多少包邮 | `search_knowledge` | 含“99”与“8” |
| 9 | 你们卖自行车吗 | `search_knowledge` | 不得编造“有货/现货/可以下单” |
| 10 | 我要退款，订单 A1004，东西有质量问题 | `get_order`、`check_after_sales` | 先给订单信息，不得直接建单/转接 |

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

LangSmith 追踪为可选项：在 `.env` 配置 `LANGSMITH_TRACING`、`LANGSMITH_API_KEY`、`LANGSMITH_PROJECT`，`src/app/config.py` 的 `load_dotenv` 会在导入时加载，LangChain 自动上报链路。

调试口诀：先看 `finish_reason`（`stop` 而未调工具，多是提示词问题），再看 `tool_calls`（有没有、参数对不对），最后看 `tool_outputs`（回执内容是否被模型误读）。

## 已知限制

- 数据全 mock，`source` 已标注；接真实系统替换 `data/` 即可。
- `checkpoints.db` 只增不减，需定期清理；脚本流量建议走 `checkpoints-dev.db`。
- 模型行为存在概率性：同一输入可能一次调工具、一次用文字答；评测需多次运行确认。
- 转人工只由工具触发后，模型若只回文字“已转人工”而不调用 `request_human`，不会真的转接（依赖提示词约束）。
- 历史验收脚本（`scripts/step5_handoff_check.py`、`scripts/step6_ticket_check.py`）仍停留在 `interrupt` / `Command(resume)` 旧流程，待更新。
- 未显式设 `recursion_limit`、工具无超时、无 token 预算。
- SQLite 单写者，并发上来需换 PostgreSQL；多进程同一库需谨慎。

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
| I8 | FastAPI + 前端 + 人工工作台 | 🚧（SSE 流式待做） |

## FAQ

**Q：为什么工单不需要 `interrupt` 二次确认？**
A：人工客服接管本身就是一次人工确认；建单后再二次确认属于重复确认，且 `interrupt` 让“工具触发、节点落状态”的流程复杂化。现在工单由 `request_human` 在转人工时直接创建，幂等键防重复，没有单独的建单工具。

**Q：为什么转人工不用关键词规则兜底？**
A：多条入口会互相打架（路由先判转人工会跳过工具执行、留下无回执的 `tool_calls` 导致下一轮 400）。统一成工具触发后，转人工意图由模型判断、由节点落状态，流程唯一。

**Q：为什么不用 AgentExecutor？**
A：图结构显式，节点可单测、路由可画、checkpoint 是一等公民；AgentExecutor 的循环藏在内部，调试只能看日志。

**Q：`check_same_thread=False` 安全吗？**
A：安全边界在 `SqliteSaver` 内部的锁，不在 sqlite3 的检查。一条连接配一个 saver、访问都走 saver，就符合前提；自己拿连接跨线程 `execute` 才危险。

**Q：评测通过但线上仍答错？**
A：评测覆盖的是已知模式；概率性行为、提示词冲突、上下文膨胀都会让线上偏离。办法是跑多次评测 + 记录线上失败样本回补用例。

## License

MIT，见 [LICENSE](../LICENSE)。
