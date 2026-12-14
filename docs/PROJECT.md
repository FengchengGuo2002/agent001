# GFC Agent 001 · 电商智能客服 Agent

**LangGraph 编排的电商客服 Agent：意图路由、工具调用、RAG 检索、售后规则判定、确认式建单、转人工。**

`Python 3.12` · `LangGraph` · `LangChain` · `OpenAI 兼容接口` · `SQLite Checkpoint` · `pytest` · `MIT`

---

## 亮点

- **图即架构**：7 个节点、2 个条件边，路由逻辑可画、可测、可回放，不用黑盒 AgentExecutor。
- **写操作两段式**：模型只生成建单草稿，`interrupt` 弹确认，用户批准后才落库；幂等键保证重复提交不重复建单。
- **规则与执行分离**：售后窗口判定是注入日期的纯函数，可用固定日期测边界，政策变更只改一处。
- **全程可观测**：逐节点 `updates`、debug 事件、`get_state` 快照、`model_dump()` 全字段，任何一步都能定位。
- **评测闭环**：9 条真实对话用例覆盖工具选择、事实断言与禁止内容，改提示词前后可直接对比。
- **可解释的检索**：字符 2-gram + 平滑 IDF，中文不依赖分词，命中片段带 `doc_id` 可追溯。

## 能力一览

| 能力 | 实现 | 说明 |
| --- | --- | --- |
| 意图路由 | `classify` + 结构化输出 | 5 类：售前 / 订单 / 售后 / 闲聊 / 未知 |
| 订单查询 | `get_order` | 状态、金额；查不到明确说查不到 |
| 物流跟踪 | `track_logistics` | 承运商、运单号、节点 |
| 售后判定 | `check_after_sales` | 7 天无理由 / 30 天质量窗口，按签收日计算 |
| 知识检索 | `search_knowledge` | 运费、退换、时效等平台规则，回复带 `[P001]` 引用 |
| 工单 | `prepare_ticket` + `ticket_confirm` | 确认后落库，幂等、审计 |
| 转人工 | `handoff` + `interrupt` | 投诉/补偿/越权请求挂起，人工介入后续跑 |
| 多轮记忆 | `SqliteSaver` | 按 `thread_id` 持久化，进程重启不丢 |

## 快速开始

### 前置

- Python 3.12、[uv](https://github.com/astral-sh/uv)
- 一个 OpenAI 兼容的模型服务（DeepSeek、Moonshot、本地 vLLM 均可）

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
```

| 变量 | 必填 | 默认 | 说明 |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | 是 | — | 模型服务密钥 |
| `OPENAI_BASE_URL` | 是 | — | OpenAI 兼容地址 |
| `MODEL_NAME` | 是 | — | 模型名，需支持工具调用 |
| `GFC_CHECKPOINT_DB` | 否 | `checkpoints.db` | 会话库路径；脚本可指向 `checkpoints-dev.db` 隔离 |

### 运行

```bash
# 单轮对话 + 全流程观测（逐节点、工具调用、确认挂起）
uv run python scripts/check_bug.py "我要退款，订单 A1004，东西有质量问题"

# 看会话状态 / 线程列表
uv run python scripts/inspect.py --threads
uv run python scripts/inspect.py --thread u01 --full

# 评测
uv run python eval/run_eval.py
```

示例输出（节选）：

```text
[classify] intent=after_sales
[reply]    tool_calls=[check_after_sales(order_id='A1004'), prepare_ticket(category='refund', ...)]
[tools]    ToolMessage: PREPARED|refund|用户反馈商品破损要求退款
挂起：{'question': '确认提交工单？', 'category': 'refund', ...}
确认提交？(y/n)：y
已提交，工单号 T20261214xxxx
```

## 架构

### 目录

```text
src/app/
  graph/          # 编排层：build / nodes / state / prompts / context
  tools/          # 适配层：@tool 薄包装 + registry
  data/           # 业务数据与纯规则：orders / policies / handoff / tickets / knowledge
  rag/            # 检索：2-gram + 平滑 IDF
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
```

依赖只允许向下：`graph → llm/registry → tools → data/rag`。`data/` 反向 import 图视为设计错误，否则规则层无法单测。

### 主流程

```mermaid
flowchart TD
    START([START]) --> classify["classify 意图分类"]
    classify --> reply["reply 生成回复 / 发工具"]
    reply -->|route：需转人工| handoff["handoff interrupt 挂起"]
    reply -->|route：有 tool_calls| tools["tools 执行工具"]
    reply -->|route：END| E1([END])
    tools -->|prepare_ticket| confirm["ticket_confirm interrupt 确认"]
    tools -->|其他工具| reply
    confirm --> E2([END])
    handoff --> E3([END])
```

| 节点 | 职责 | 写 state |
| --- | --- | --- |
| `classify` | 路由提示词 + 最后一条用户消息 → 意图 | `intent` |
| `reply` | 全局铁律 + 意图约束 + 窗口消息，带工具模型 | `messages` |
| `route` | 转人工 → 工具 → 结束 | — |
| `tools` | 执行 `tool_calls`，异常降级为文本 | `messages` |
| `route_after_tools` | 含 `prepare_ticket` 去确认，否则回 `reply` | — |
| `ticket_confirm` | `interrupt` 确认 → 幂等落库 | `messages` |
| `handoff` | `interrupt` 等人工，`Command(resume=...)` 续跑 | `messages` |

### 建单时序

```mermaid
sequenceDiagram
    participant U as 用户
    participant G as 图
    participant M as 模型
    participant T as tools
    participant D as tickets

    U->>G: 我要退款，订单 A1004，有质量问题
    G->>M: classify → after_sales
    G->>M: reply（铁律 + 售后规则 + 窗口）
    M-->>G: tool_calls=[prepare_ticket]
    G->>T: 执行工具
    T-->>G: PREPARED|refund|...
    G->>G: route_after_tools → ticket_confirm
    G-->>U: interrupt 确认
    U->>G: Command(resume=True)
    G->>D: create_ticket(幂等键)
    G-->>U: 工单号 T2026...
```

### 转人工时序

```mermaid
sequenceDiagram
    participant U as 用户
    participant G as 图
    participant H as 人工

    U->>G: 我要投诉，东西有质量问题
    G->>G: classify + reply
    G->>G: route → detect_handoff
    G->>G: interrupt(reason=compensation)
    G-->>U: 挂起，等待人工
    U->>G: Command(resume="已为您加急处理")
    G-->>U: AIMessage("已为您加急处理")
```

## 关键设计

### 记忆与线程

`thread_id` 由调用方传入 `{"configurable": {"thread_id": "u01"}}`，同时作为 checkpoint 分区键与工单会话标识。测试与评测必须一条用例一个 `thread_id`，否则历史污染会让断言假通过。

连接做了三级回退：显式参数 > `GFC_CHECKPOINT_DB` > 默认库；`timeout=10` + `busy_timeout`，写冲突时等待而非立即报错。

### 上下文窗口

`window_messages(max_turns=6, max_chars=8000)`：从后往前找第 6 个用户消息为边界，按字符预算继续回退但停在轮次边界，起点若落在工具消息上则删掉孤立回执。裁剪保证每轮从用户消息开始，工具调用与回执永远成对。

### 工具层只做适配

工具是薄包装：校验参数、调用 `data/` 或 `rag/`、格式化成文本。业务规则不写在工具里。判据：**有第二调用方 / 有独立规则 / 测试需隔离**，命中任一条就下沉。

### 规则与执行分离

```python
judge_after_sales(order_id, today: date) -> str
```

注入日期、不碰数据库、返回判定文本。测试可用固定日期验证第 7 天与第 8 天的边界；政策变更只改 `policies.py`。

### 写操作幂等

```text
idempotency_key = f"{thread_id}:{category}:{md5(summary)[:8]}"
```

`create_ticket` 返回 `(ticket_id, created)`：同键重复提交返回已有单号、`created=False`，不重复建单；每次状态变化写 `ticket_events`，形成审计链。

### 提示词三层

| 层 | 位置 | 内容 |
| --- | --- | --- |
| 全局铁律 | `SYSTEM_PROMPT` | 不编造订单/物流/政策，不兑现赔偿，检索不到就说查不到 |
| 意图约束 | `INTENT_PROMPTS` | 五个意图各自的"必须做 / 不要做" |
| 工具描述 | `@tool` docstring | 何时调用、参数怎么取值 |

三层各管一件事：铁律管底线，意图约束管场景，工具描述管调用时机。改错层是最常见的调试弯路。

### 检索

字符 2-gram（中文）+ 英文数字整词，平滑 IDF 加权，交集打分取 top-3。知识条目带 `source` 与 `updated_at`，回复以 `[doc_id]` 引用。

## 评测与测试

```bash
uv run pytest -q                 # 32 passed（6 个用例需可写临时目录，沙箱下会报 OSError）
uv run python eval/run_eval.py   # 9/9 通过（2026-12-14 复核，dev 库）
```

评测默认写 `checkpoints.db`；不想污染主库时用独立库跑：

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run python eval/run_eval.py
```

### 评测用例

| # | 用例 | 期望工具 | 断言要点 |
| --- | --- | --- | --- |
| 1 | 查 A1001 订单状态 | `get_order` | 含"已发货"与金额 |
| 2 | 查 A9999（不存在） | `get_order` | 含"查不到"，不得出现"已发货/运输中" |
| 3 | "那物流呢？"（无单号） | 无 | 反问订单号 |
| 4 | 订单 + 物流 | 两个工具 | 单轮内完成，`max_tools=2` |
| 5 | 只给 A9999 | `get_order` | 查不到，不扩散 |
| 6 | A1003 能退货吗（超窗口） | `check_after_sales` | 含"超出/超过/已过"，不得说可无理由退货 |
| 7 | A1001 能退货吗（未签收） | `check_after_sales` | 含"尚未签收" |
| 8 | 运费多少、满多少包邮 | `search_knowledge` | 含"99"与"8" |
| 9 | 你们卖自行车吗 | `search_knowledge` | 不得编造"有货/现货/可以下单" |

字段：`id / q / expect_tools / must / must_not / max_tools`。`must` 支持字符串或"任一命中"列表；断言匹配原始回复文本，所以选子串稳定的短语。

### 用例设计原则

- 一条用例只验证一个行为，失败时原因唯一
- 断言"禁止出现"比断言"必须出现"更能抓幻觉
- 期望工具数量用 `max_tools` 卡住，防止重复调用刷分

## 可观测与调试

| 工具 | 用途 |
| --- | --- |
| `scripts/check_bug.py` | 单轮全流程：逐节点 `updates`、工具调用、interrupt 交互、`model_dump()` 全字段 |
| `scripts/inspect.py` | 图结构、线程列表、单线程状态、全量消息 |
| `docs/TROUBLESHOOTING.md` | 踩坑记录：模型行为、测试脚本、会出错、会变脆、agent 特有坑 |

调试口诀：先看 `finish_reason`（`stop` 而未调工具，多是提示词问题），再看 `tool_calls`（有没有、参数对不对），最后看 `tool_outputs`（回执内容是否被模型误读）。

## 已知限制

- 数据全 mock，`source` 已标注；接真实系统替换 `data/` 即可。
- `checkpoints.db` 只增不减，需定期清理；脚本流量建议走 `checkpoints-dev.db`。
- 模型行为存在概率性：同一输入可能一次调工具、一次用文字答；评测需多次运行确认。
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
| I6 | 工单（interrupt 确认 + 幂等） | ✅ |
| I7 | 转人工联动、参数溯源校验、异常兜底 | 🚧 |
| I8 | FastAPI + SSE + 前端 + trace | ⬜ |

## FAQ

**Q：为什么不用 AgentExecutor？**
A：图结构显式，节点可单测、路由可画、interrupt 与 checkpoint 是一等公民；AgentExecutor 的循环藏在内部，调试只能看日志。

**Q：`check_same_thread=False` 安全吗？**
A：安全边界在 `SqliteSaver` 内部的锁，不在 sqlite3 的检查。一条连接配一个 saver、访问都走 saver，就符合前提；自己拿连接跨线程 `execute` 才危险。

**Q：`interrupt` 恢复后为什么节点从头执行？**
A：这是机制——恢复不是从某行继续，而是重放节点到 `interrupt()` 处并拿到 resume 值。所以 `interrupt` 之前不能有写副作用。

**Q：评测通过但线上仍答错？**
A：评测覆盖的是已知模式；概率性行为、提示词冲突、上下文膨胀都会让线上偏离。办法是跑多次评测 + 记录线上失败样本回补用例。

## License

MIT，见 [LICENSE](../LICENSE)。
