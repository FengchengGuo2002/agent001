# 电商智能客服 Agent · 项目计划 v1

> 状态：v1（2026-12-10）。v0 的"先写 30 条评测集再动代码"改为**骨架先行、评测随功能生长**。
> 定位：**作品集 / 面试项目**。数据全 mock，模型走 OpenAI 兼容 API，20h+/周，目标 3 周出可演示版本。
> **注：这是历史计划文档，当前实现与状态以 `README.md` 和 `docs/PROJECT.md` 为准。**部分 v1 设想（如 `interrupt` 确认、`prepare_ticket` 工具）已调整为工具触发转人工 + 转人工时幂等建单。

## 0. 这个项目要靠什么"赢"

面官看过太多"我用 LangGraph 搭了个客服"的 demo。能区分的三件事：

1. **评测体系**：golden set 可复现，指标能对比改前改后。
2. **权限边界**：读/写分层的工具契约，写操作二次确认 + 幂等 + 审计。
3. **人机协同**：`interrupt` 真挂起、人工接管后能续跑。

不追求：炫前端、多模态、接真实电商平台。

## 1. 四个前置判断（架构的地基）

1. 电商客服 70% 是**状态查询**，答案在数据库里，不在向量库里 → 主干是工具调用，RAG 只管政策条款与商品参数。
2. 难点是**边界**，不是"会聊天" → 意图路由 + 风险分级 + 兜底转人工必须在图里。
3. 写操作必须**二次确认 + 幂等键 + 审计日志**；agent 不能直接调"退款"。
4. 评测集不是最后补的，但也不必前置写死：**每加一个能力，先加 2~3 条用例（红→绿）**，7 个迭代后自然 25~30 条。

## 2. 目标架构（终态，不要第一天就搭全）

```
Web/API → FastAPI → LangGraph StateGraph
state: messages | intent | order_id | tool_calls_log | need_human

intake → router(意图 + 风险分级)
       ├─ pre_sales      search_products + 商品参数 RAG
       ├─ order_status   get_order / track_logistics（只读）
       ├─ after_sales    search_policy + check_return_eligibility → create_ticket（写，需确认）
       ├─ chitchat       直接答 / 澄清反问
       └─ handoff        interrupt 挂起，人工接管后续跑
  → guard(引用校验、越权拦截、敏感词) → respond
checkpointer: SqliteSaver（第一天就上）
```

三个必须有回路：**澄清回 router、确认回 after_sales、人审回 handoff**。

## 3. 迭代阶梯（每个迭代 = 一个可演示的增量）

每个迭代四件事：**加 2~3 条 golden case → 让它变绿 → CLI 演示 → 我 review**。
不允许"先搭 5 个空分支再填肉"——那是返工的主要来源。

| # | 加什么 | 引入的新东西 | 验收（可演示） |
|---|---|---|---|
| **I1** | order_status 单链路 + `track_logistics` | StateGraph 手写 loop、ToolNode、SqliteSaver、mock 数据 | 5 条命令全过（见下） |
| **I2** | `get_order` + 缺参澄清 | 条件边回 router、state 修订 | 不给订单号会反问；给了后能接上 |
| **I3** | pre_sales + `search_products` + 商品参数 RAG | 检索、引用来源 | 询价/参数答对且带来源 |
| **I4** | router 全意图 + chitchat + unknown | 结构化输出、兜底分支 | 意图分类在现有用例 ≥85% |
| **I5** | after_sales：`search_policy` + `check_return_eligibility` | **判定与执行分离** | 政策回答 100% 带 doc_id；判定不执行动作 |
| **I6** | `create_ticket` + 确认节点 | 写操作、幂等键、审计、二次确认 | 未确认绝不落库；重复提交不重复建单 |
| **I7** | guard + 越权拦截 + handoff(interrupt) | 风险分级、人机协同 | 越权用例 100% 拦截；人工接管可续跑 |
| **I8** | FastAPI + SSE + 简单前端 + trace | 服务化 | 10 并发不乱；刷新不丢状态 |

M0（需求文档）压缩成 I1 的附属产物：`docs/REQUIREMENTS.md` 只写"能做/不能做各 5 条 + 不做清单"，1 小时内完成。

## 4. I1 的 5 条验收命令（这就是最初的 golden set）

| # | 输入 | 期望 |
|---|---|---|
| 1 | 查订单 A1001 | 返回真实状态与商品摘要，调用了 `track_logistics` |
| 2 | 查订单 A9999（不存在） | 明确说查不到，**不编造**状态 |
| 3 | 你好 | 不调用任何工具，简短回应 |
| 4 | 「那物流呢」 | 复用上一轮 order_id（证明 checkpointer + state 生效） |
| 5 | 帮我退款 | 明确说明不能直接执行，引导转人工 |

第 4 条是重点：它是"多轮状态"的最小证明，也是 90% 的 demo 会漏的一条。

## 5. 工具契约（先定接口再写实现）

| 工具 | 类型 | 需确认 | 说明 |
|---|---|---|---|
| `get_order(order_id)` | 只读 | 否 | 状态、金额、商品摘要 |
| `track_logistics(order_id)` | 只读 | 否 | 最新节点 + 预计到达 |
| `search_products(query, filters)` | 只读 | 否 | top-k + 库存/价格 |
| `search_policy(query)` | 只读 | 否 | 必须返回 `doc_id` 供 guard 校验 |
| `check_return_eligibility(order_id, reason)` | 只读 | 否 | 只判定，不执行退款 |
| `create_ticket(order_id, type, detail, idempotency_key)` | **写** | **是** | 幂等；失败可重试 |

## 6. mock 数据 schema（I1 只需前两张表）

- `orders`: id, user_id, status, items[], amount, created_at, address, logistics_no
- `logistics`: order_id, carrier, status, nodes[{time, desc}]
- `products`: id, title, price, stock, attrs{}, warranty
- `policies`: doc_id, title, content, effective_date, version
- `tickets`: id, order_id, type, status, idempotency_key
- `customers`: id, name, phone_masked, level, history[]

## 7. 目录结构（按需创建，不预留空目录）

```
GFC_Agent_001/
├─ docs/            PLAN.md REQUIREMENTS.md
├─ app/
│  ├─ graph/        state.py build.py nodes/
│  ├─ tools/        contracts.py readonly.py
│  ├─ data/         mock/*.json store.py
│  ├─ config.py
│  └─ main.py       （I8）
├─ eval/            golden.jsonl run_eval.py
├─ scripts/         cli.py
└─ pyproject.toml
```

## 8. 环境

- Python **3.12**（`uv python install 3.12`），独立 venv，不用 base conda
- I1 只装：langgraph、langchain-core、langchain-openai、langgraph-checkpoint-sqlite、pydantic、pydantic-settings、python-dotenv、rich
- **不要 `uv add langchain` 全家桶**
- 政策 RAG 到 I3/I5 再引入（chromadb 或 numpy 手写），I1/I2 不碰向量库

## 9. 协作方式

- **我**：每个迭代开工前给接口契约 + 验收 checklist；review 代码/日志/评测结果；定位报错根因。
- **你**：唯一写代码的人。每个迭代结束回报「改了什么 + 5 条命令的实测输出」。

## 10. 明确不做

语音渠道、多模态商品图理解、真实支付/退款链路、多租户与权限系统。
