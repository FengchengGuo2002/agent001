# 问题记录

所有问题按来源分类，每条统一给出：**位置 / 问题 / 后果 / 修法**。
“已修”表示改动已落地；“待确认”表示需要先核实意图再决定是否改。

> **2026-12-15 更新**：人工客服已改为工具触发，并进一步简化为只保留 `request_human`：由它在转人工时幂等创建工单，`prepare_ticket` 工具已删除；建单不走 `ticket_confirm` 与 `interrupt`，转人工由 `handoff` 节点写状态并进入人工队列。第一～五节保留当时的排查记录，其中涉及 `prepare_ticket`、`ticket_confirm`、`interrupt`、`/resume`、`detect_handoff` 关键词兜底的描述属于历史版本；本次改动的来龙去脉见第六节。

## 一、模型行为（7 条）

| 位置 | 问题 | 后果 | 修法 |
| --- | --- | --- | --- |
| `src/app/graph/prompts.py:28-31` | 模型把“建单前征得同意”做成文字提问“可以吗？” | `tool_calls` 为空，`route` 走 END，`ticket_confirm` 不执行，确认场景不挂起 | 已修：提示词写明“确认由系统完成，调用 `prepare_ticket` 后系统会自动弹确认，不要先在文字里问” |
| `src/app/tools/tickets.py:10-11` | 工具描述留了“且信息足够时调用”的口子 | 模型选择用文字答应“我帮您提交”，不调工具 | 已修：改为“只要用户表达退款/退货/换货/投诉/开票/要人工处理，就必须调用” |
| `src/app/graph/prompts.py:18`、`:47` | 只说“先检索”，没说“检索不到怎么办” | 模型编造“有自行车在售”这类不存在的商品 | 已修：加“检索不到就说没有查到相关商品，不要编造有货/在售” |
| `src/app/graph/prompts.py:56` | 模型会为“确认”把同一工具调两次 | 重复查询、浪费一轮工具调用 | 已修：“同一个问题只查一次，工具返回结果后直接基于结果回答” |
| `src/app/graph/nodes.py:98-112` | 参数溯源校验曾写在 `tools` 节点，重构后丢失 | 模型对必填参数自行补值（如凭空填 `A1001`）时不再被拦截 | 待确认：恢复“参数值必须出现在用户消息里”的校验，或下沉到工具层 |
| `eval/golden.jsonl`（`after_sales_overdue`） | 断言绑定单个词“超出” | 模型说“超过 7 天”时假失败 | 已修：断言改绑关键事实“7 天”，`must_not` 写完整短语 |
| `eval/golden.jsonl`（`ambiguous_id`） | 契约停留在“不调工具”的旧行为 | 模型合理调用一次 `get_order` 时假失败 | 已修：改 `expect_tools: ["get_order"]`、`max_tools: 1` |

## 二、测试脚本（3 条）

| 位置 | 问题 | 后果 | 修法 |
| --- | --- | --- | --- |
| `scripts/step3_intent_reply_check.py` | `thread_id = f"intent-{i}"` 固定不变 | 两次运行共用线程，历史污染导致假通过（输出“刚才已查过”） | 已修：`f"intent-{i}-{run_id}"`，`run_id = uuid4().hex[:8]` |
| `scripts/step6_ticket_check.py`（S4） | 取消场景依赖模型主动调工具 | 模型不调就没有挂起，验证的不是取消逻辑 | 已修：`graph.update_state(..., as_node="reply")` 构造带 `prepare_ticket` 调用的 AI 消息，确定性进入确认节点 |
| `scripts/step*_check.py`（通用） | 用例之间共用线程或共用数据库 | 一条用例的行为影响下一条，失败原因难定位 | 每条用例独立 `thread_id`；需要落盘时用 `tmp_path` 指向临时库 |

## 三、会出错（6 条，当前代码里真实存在的缺陷）

| 位置 | 问题 | 后果 | 修法 |
| --- | --- | --- | --- |
| `src/app/graph/nodes.py:44-48` | 一轮里同时调 `check_after_sales` 和 `prepare_ticket` 时，`route` 见到 `prepare_ticket` 直接进 `ticket_confirm`，另一个调用没有 ToolMessage 回执 | 同一 `thread_id` 里用户再说一句话，下一次请求 400 | `route` 先判断有没有非 `prepare_ticket` 的调用，有就先走 `tools`，回填完下一轮再进确认 |
| `src/app/data/tickets.py:92-108` | 幂等是“先查后插”，非原子 | 并发时第二个 INSERT 撞 `UNIQUE` 抛 `IntegrityError`，节点未捕获，直接 500 | `except sqlite3.IntegrityError:` 后重查一次，返回原单号 |
| `src/app/data/tickets.py:59` | `sqlite3.connect(DB_PATH)` 没设 WAL 和 `busy_timeout`，默认 5 秒超时 | 两个进程同时写就 `database is locked`（I7 已发生过一次） | `connect(DB_PATH, timeout=10)` + `PRAGMA journal_mode=WAL` + `PRAGMA busy_timeout=5000` |
| `src/app/graph/nodes.py:63-73` | `prepare_call` 可能是 `None`，`draft["category"]` 可能 KeyError | 手工构造状态或 `route` 改动后，节点抛 TypeError/KeyError 而不是给出提示 | 取值前判空，拿不到就返回“建单信息不全，请重新说明” |
| `src/app/graph/build.py:19` | 模块级 `sqlite3.connect`，import 就建 `checkpoints.db` | 跑测试只要 import 就产生副作用文件；多进程各自持连接 | 改成函数内惰性创建 `get_checkpointer()` 并缓存 |
| `src/app/graph/nodes.py:98-112` | 工具参数不做来源校验 | 模型可以给不存在的订单号、编造参数调用工具 | 恢复溯源校验：字符串参数长度 ≥3 且未出现在用户消息中则拒绝执行 |

## 四、会变脆（5 条，现在不炸但迟早出问题）

| 位置 | 问题 | 后果 | 修法 |
| --- | --- | --- | --- |
| `src/app/tools/tickets.py:13` | `prepare_ticket` 的函数体永远不会执行（`route` 提前分流），返回值 `"PREPARED\|..."` 是死代码 | 一旦 `route` 漏判，模型会看到机器串并可能转述给用户 | 返回值改成人话，注释说明“正常路径不执行到这里” |
| `src/app/config.py:16-18` | 三个字段任一缺失在 import 时抛 ValidationError，只显示 `Field required`，不指向 `.env`；`ENV_FILE = PROJECT_ROOT` 是死变量 | 新环境启动失败时，排查要从零猜路径 | 启动时显式检查 `.env` 是否存在并报完整路径；删除死变量 |
| `src/app/llm.py:6-11` | 没设 `timeout` 和 `max_retries` | 网络抖一下，整轮对话直接失败 | `timeout=60, max_retries=2` |
| `src/app/graph/context.py:34-39` | 按字符预算裁剪后，窗口里若没有 `HumanMessage`，只剥开头 `ToolMessage`，可能留下“带 `tool_calls` 却丢了回执”的 `AIMessage` | 下一次请求 400 | 裁剪时按“调用-回执”成对切，孤立的 `tool_calls` 一并丢弃 |
| `src/app/graph/nodes.py:86-88` | 幂等键包含 `thread_id`，幂等域是“会话”而不是“用户意图” | 同一用户换个会话提交同一件事，会建第二张单 | 注释写明幂等域；若要求跨会话幂等，键里去掉 `thread_id` |

## 五、agent 特有坑（10 条，2026-12-14 自检）

| 位置 | 问题 | 后果 | 自检与修法 |
| --- | --- | --- | --- |
| `src/app/graph/nodes.py:97-111` | 工具返回文本原样写回 state，没有长度上限 | 检索命中长文档或异常堆栈时，上下文和费用一起膨胀 | 存在：在 `tools()` 写入前按字符截断，并加“已截断”标记 |
| `src/app/graph/nodes.py:89`、`src/app/data/tickets.py:84` | `draft["category"]`、`draft["summary"]` 未校验就入库 | 模型给空串或超长摘要，脏数据进 tickets 表 | 存在：入库前校验 category 属于白名单、summary 非空且不超过 200 字 |
| `src/app/graph/nodes.py:24` | 分类只送最后一条消息 | “那 A1002 呢”这类指代句缺少上文，被归为 unknown | 存在：送最后一条 + 上一条 AI 回复，或最近 2 轮 |
| `src/app/graph/build.py:19` | 全局单连接，无并发保护 | 同一 `thread_id` 两个请求并发时，checkpoint 互相覆盖 | 存在：单用户场景可接受；上线需按 thread 加锁或由服务端串行 |
| `src/app/graph/nodes.py:105-108` | 工具异常转成字符串回给模型，与正常结果同形 | 模型把“工具调用失败”当业务结论继续回答 | 部分：已有“工具调用失败：”前缀，还应在提示词加“看到该前缀就说查不到并转人工” |
| `src/app/graph/build.py:45` | 未设置 `recursion_limit` | 模型反复调工具时抛 `GraphRecursionError`，未被捕获直接 500 | 存在：`invoke` 时传 `recursion_limit`，并在外层捕获该异常 |
| `checkpoints.db`（`scripts/clean_checkpoints.py`） | 检查点只增不删 | 库体积随会话数线性增长，观测和备份变慢 | 存在：目前手动清理；上线前加按时间或前缀的定期清理 |
| 多意图输入（如“我要退款，顺便查下物流”） | 模型通常只处理第一个意图 | 用户以为两件事都办了 | 存在：评测未覆盖；提示词要求逐项回应，或路由层拆意图 |
| `src/app/tools/tickets.py:13` | `prepare_ticket` 返回 `PREPARED\|...` 机器串 | 模型可能把这串复述给用户 | 存在但低风险：确认流程会覆盖；可改成人话返回值 |
| `src/app/tools/*.py`、`src/app/llm.py:6-11` | 工具与模型调用都没有超时 | 单次挂起拖住整个请求，没有重试机会 | 存在：模型加 `timeout=60, max_retries=2`；工具侧对网络类调用设超时 |

自检结论：10 条里 8 条在现有代码中真实存在，1 条部分存在，1 条低风险。按“会不会写错数据、会不会撑爆上下文”排序，优先修参数校验（第 2 条）和输出上限（第 1 条）。

## 六、踩坑经历：人工客服定位的摸索（2026-12-15）

这一段记录本文档里最大的一次返工。背景是**摸索期**：人工客服这一块一开始没有规划好具体定位——它到底是“模型答不了时的自动兜底”，还是“用户可主动请求的服务”？工单归谁建？建单要不要用户确认？确认由谁发起？等待人工和人工接管期间谁来回答？这些问题没先想清楚就写代码，结果触发方式、状态字段、提示词、前端、测试反复改。

**走过的弯路**

1. **最早：关键词规则 + `interrupt` 挂起**。`route` 在 `reply` 之后用 `detect_handoff` 按关键词/补偿/超期判断是否转人工，命中则进入 `handoff` 节点 `interrupt` 挂起，人工回复用 `Command(resume=...)` 恢复。问题：转人工被写死在路由层，模型想调工具也拦不住路由先判。
2. **加建单：`prepare_ticket` + `ticket_confirm` 二次确认**。又做了一套 `prepare_ticket` 工具 → `ticket_confirm` 节点 → `interrupt` 等用户确认的流程。问题：两种触发方式（路由规则、模型工具）互相打架。典型故障：投诉消息里模型发出 `check_after_sales`、`prepare_ticket` 调用后，路由直接进 `handoff` 中断，工具没有执行、历史里留下没有回执的 `tool_calls`，下一轮请求直接 400（`An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'`）。
3. **加到 Web：人工接管后消息谁回、上下文谁管**。一开始人工回复仍走 `interrupt` 恢复，等待期间用户再提问、人工回复之后继续聊、结束人工后回到 Agent 都没有明确的状态流转设计。出现了人工接管后 Agent 还在回、用户消息不断堆上下文、`/resume` 只能恢复一次、`index.html` 删函数漏了 `};` 导致整段脚本不执行等问题。

**改口径的过程（反复了好几次）**

1. 起初把“用户明确要求转人工”和“投诉/补偿/超期”都当作自动转人工条件；
2. 后来改成只响应明确要求，新增 `request_human` 工具；
3. 期间还讨论过 `prepare_ticket → ticket_confirm` 与 `request_human → handoff` 的先后优先级，用户提出人工客服应放最后；
4. 最终定稿：建单不需要二次确认，转人工统一由 `request_human` 工具触发并由该工具幂等创建 other 工单，`handoff` 节点只负责写人工状态并回复；`prepare_ticket` 建单工具已删除。等待期间 Agent 仍可回答；人工回复（`/reply`）后 `human_active=True` 接管，`/chat` 只把用户消息写入 checkpoint、不调模型；`/handoff/end` 结束人工服务回到 Agent。`ticket_confirm`、`/resume`、`detect_handoff` 关键词兜底也随之删除。

**根因与教训**

- 根因不是某一处代码写错，而是一开始没有先定义清楚人工客服的角色与边界：触发条件（谁发起）、状态机（等待/接管/结束）、数据归属（工单归属、幂等键）、确认机制（系统还是模型、要不要 `interrupt`）。没写下来就直接写代码，导致一个功能在路由规则和工具两种入口之间来回摇摆。
- 教训：新增领域能力前先在文档里写清“触发条件 / 状态机 / 数据归属 / 边界”，再动代码；一次只引入一种机制，不要在路由规则和工具之间做双入口。
- 现在 `README.md`、`docs/PROJECT.md` 已按工具触发 + `waiting_human` / `human_active` 状态机的实现同步（转人工只保留 `request_human`，工单在该工具内创建）。第一～五节里的 `prepare_ticket`、`ticket_confirm`、`interrupt`、`/resume`、`detect_handoff` 描述仅作当时排查记录保留，不代表当前实现。
- 已清理的口径冲突：`src/app/graph/prompts.py` 第 54 行原为“情绪激烈……直接告知可以转人工”，已改为“情绪激烈时先安抚并给出查询结果，不要因为情绪激动就主动转人工或建单；用户明确要求时才调用 `request_human`”，与第 53 行“只有明确要求才调用工具”一致。
- 仍待清理的尾巴：历史验收脚本 `scripts/step5_handoff_check.py`、`scripts/step6_ticket_check.py` 仍停留在 `interrupt` / `Command(resume)` 旧流程，待更新。

## 七、当前状态补充（API 拆分与前端收口）

### API 分层

已把原来的单文件 `src/app/api.py` 拆成：

- `src/app/api.py`：只创建 `FastAPI` app 并 `include_router`；
- `src/app/deps.py`：共享 `graph = build_graph()` 与 `config_for(thread_id)`；
- `src/app/schemas.py`：四个请求模型；
- `src/app/routers/agent.py`：`/greet`、`/chat`、`/`、`/threads/{id}/last`、`/threads/{id}/history`；
- `src/app/routers/human.py`：`/human-agent`、`/tickets`、`/threads/{id}/messages`、`/reply`、`/handoff/end`。

路由 URL 全部保持不变，启动入口仍是 `app.api:app`；两侧路由共用 `deps.graph`，`/handoff/pending` 已不再存在，人工工作台改为调用 `/tickets` 后在前端过滤 `waiting_human || human_active`。

### 人工工作台消息显示

`human.py` 的 `_visible_messages` 现在返回三类消息：用户（`role="user"`）、智能客服（`role="bot"`）、人工客服（`role="human"`），只过滤 `ToolMessage` 和空内容消息；`human_agent.html` 用不同样式和 `[用户] / [智能客服] / [人工客服]` 标签展示，人工可看到转接前用户与智能客服的完整对话。

### 工单状态与幂等

- `request_human` 使用幂等键 `f"{thread_id}:handoff"`，重复申请复用原工单；原工单为 `closed` 时重新打开为 `open`；
- `/reply` 将工单从 `open` 推进到 `processing`；
- `/handoff/end` 将工单推进到 `closed`；
- `ticket_events` 会记录 `created`、`duplicate_ignored`、`status_changed`；
- `get_ticket` / `list_tickets` / `get_ticket_by_thread` 返回字段不再包含 `idempotency_key`（数据库列保留）；
- 仍有限制：`category` 固定 `other`，`summary` 固定“用户要求转人工客服”；`create_ticket` 先查后插非原子，SQLite 并发写入尚未加 WAL / `busy_timeout`。

### 前端问题与修复

- 手机通过 HTTP 局域网 IP 访问时没有 `crypto.randomUUID`：`index.html` 增加 `Math.random` 兜底，`localStorage` 读写加 try/catch；
- 请求失败/发送中/刷新失败增加页面提示，发送按钮防重复点击；
- 两个 HTML 页面返回 `Cache-Control: no-store`，改版后不再长期命中旧缓存；但 Docker 静态文件仍在镜像中，改完必须 `docker compose up -d --build`；
- 用户页新增“新对话”按钮：生成新 `thread_id` 写回 `localStorage`，清空消息区并重新 `/greet` + `/history`；
- 人工工作台增加移动端布局、错误提示、消息角色标签与失败重试保护。

### Docker

根目录新增 `Dockerfile`、`docker-compose.yml`、`.dockerignore`：

- `.env` 只通过 `env_file` 注入，不打进镜像；
- 数据卷 `agent_data` 挂载到 `/app/data`，通过 `GFC_CHECKPOINT_DB=/app/data/checkpoints.db`、`GFC_TICKETS_DB=/app/data/tickets.db` 持久化；
- `docker compose down` 保留数据，`docker compose down -v` 才清空数据卷；
- 改代码后必须重建镜像，`restart` 不会更新 COPY 进镜像的静态文件和代码。

### 仍遗留

- SSE 流式 `/chat/stream` 尚未实现；
- 历史脚本 `scripts/step5_handoff_check.py`、`scripts/step6_ticket_check.py` 仍引用旧的 `interrupt` / `prepare_ticket` 流程；
- 详见 `docs/PROJECT.md`“已知限制”。
