# 问题记录

记录 I4–I7 期间实际踩过的坑。每条包含：现象、根因、修法、教训。
按“谁的错”分类：模型行为、数据与契约、测试脚本、Git 与流程、环境、我的失误。

## 一、模型行为

| 现象 | 根因 | 修法 |
| --- | --- | --- |
| S1 确认场景不挂起，模型回“我帮您建一张工单，可以吗？” | 模型把“建单前征得同意”做成文字回复，`tool_calls` 为空，`route` 直接走 END | 提示词写明“确认由系统完成，调用 `prepare_ticket` 后系统会自动弹确认，不要先在文字里问” |
| 模型不调 `prepare_ticket`，只在文字里答应“我帮您提交” | 工具描述里留了“且信息足够时调用”的口子 | 去掉模糊限定，改为“只要用户表达退款/退货/换货/投诉/开票/要人工处理，就必须调用” |
| 检索不到商品时编造“有自行车在售” | 提示词只说了“先检索”，没说“查不到怎么办” | pre_sales 加“检索不到就说没有查到相关商品，不要编造有货/在售”；铁律 1 补“库存与在售信息” |
| 同一轮内把同一个工具调两次 | 模型“先查一次确认” | 提示词加“同一个问题只查一次，查到就据此回答” |
| 追问订单号时模型凭空填 `A1001` | 模型对必填参数自行补值 | 保留执行层溯源校验：参数值不在用户消息里出现则拦截（I5 已入库做法） |
| “超出/超过 7 天”措辞不稳导致断言失败 | 断言绑定单个词 | 断言改绑关键事实“7 天”，`must_not` 写完整短语 |
| A9999 追问时模型先查了一次 | 契约与行为都合理，断言旧了 | 契约改 `expect_tools: ["get_order"]`、`max_tools: 1` |

教训：**提示词的问题用提示词修；只有提示词修不动才进代码。** 每次“模型不听话”先问：它是不知道规则，还是知道了但算错？

## 二、数据与契约

| 现象 | 根因 | 修法 |
| --- | --- | --- |
| `sqlite3.OperationalError: database is locked`（`tickets.py` 的 `commit()`） | 写锁竞争：残留进程或编辑器数据库预览占着写锁 | `connect(timeout=10)` + `PRAGMA journal_mode=WAL` + `PRAGMA busy_timeout=5000` |
| eval 突然 `order_missing` FAIL | `golden.jsonl` 的断言是旧行为（期望 `unknown`），新提示词更合理 | 改契约而不是改回模型：`order_missing` 明确单号语义，新增 `ambiguous_id` |
| `test_k_limits_results` 预期 `["K002"]` 实际 `['K002','P004']` | 凭猜写预期；根因是 `tokens()` 用了 `text` 而非 `rest`，单位数被重复切碎 | 逐行读源码 + 实跑输出；断言值必须来自实际输出 |
| 幂等重复提交在同一线程测不出来 | 模型看到历史“已提交”就不再调工具 | 幂等压测放到数据层：同键再 `create_ticket`，断言返回原单号、`created=False`、审计 2 条 |

教训：**契约（golden）演化时要审一遍是不是“旧行为写死了”。** 断言值永远是实测的，不是想象的。

## 三、测试脚本

| 现象 | 根因 | 修法 |
| --- | --- | --- |
| 九条意图用例中出现“刚才已查过” | `thread_id = f"intent-{i}"` 固定，两次运行共用线程，历史污染 | `f"intent-{i}-{run_id}"`，`run_id = uuid4().hex[:8]` |
| S4 取消场景不挂起 | 依赖模型是否调工具，不可控 | `graph.update_state(..., as_node="reply")` 构造带 `prepare_ticket` 调用的 AI 消息，确定性地进入确认节点 |
| 用例之间互相影响 | 共用线程/共用数据库 | 每条用例独立 `thread_id`；测试文件用 `tmp_path` 指向临时库 |

教训：**脚本里凡是“预期由模型做的事”，都要问一句“它不做会怎样”。** 能构造状态的就构造，不要赌。

## 四、Git 与流程

| 现象 | 根因 | 修法 |
| --- | --- | --- |
| `checkpoints.db-wal`、`-shm` 被提交 | `.gitignore` 的 `checkpoints.db` 是精确匹配，`*.db-journal` 是旧模式，WAL 产物不匹配 | `.gitignore` 用 `checkpoints.db*`、`*.db-wal`、`*.db-shm`；已跟踪的用 `git rm --cached` |
| 文件加进 `.gitignore` 后仍在跟踪 | `.gitignore` 只影响未跟踪文件 | `git rm --cached <file>` 再提交 |
| `git pull --rebase` 报 “no tracking information” | 当前分支 `refactor/split-modules` 没有 upstream | 切回 `main` 拉取，再 `merge --no-ff` 后推送 |
| 分支名拼错 `refactor/split-moudules` | 手误 | `git branch -m 旧名 新名` |
| 推送被拒 `fetch first` | 远端有网页端改 README 的新提交 | `fetch` → `pull --rebase` → `push`；核对 `git diff --stat 分支 main` 只差预期文件后再删分支 |

教训：**`.gitignore` 只防“以后”，不治“已经”。** 提交前跑 `git ls-files | Select-String "\.env|\.db|__pycache__"`。

## 五、环境

| 现象 | 根因 | 修法 |
| --- | --- | --- |
| `python eval\run_eval.py` 报 `ModuleNotFoundError: No module named 'app'` | 项目是 src layout，`app` 不在 sys.path | `python -m eval.run_eval`；或装成包 `uv sync --reinstall-package gfc-agent-001` |
| `PROJECT_ROOT` 指错，读不到 `.env` / `golden.jsonl` | 两次都用了相对路径，且依赖启动 CWD | 统一 `PROJECT_ROOT = Path(__file__).resolve().parents[2]` |
| `draw_ascii` 报 `ImportError` | 缺 `grandalf` | `uv add --dev grandalf` |

教训：**凡是“文件在哪”，永远从 `__file__` 推，不信任 CWD。**

## 六、我的失误（不改写，留着提醒）

| 事故 | 性质 | 已改的做法 |
| --- | --- | --- |
| 未经同意直接改文件（`tickets.py`、`step6_ticket_check.py`、`README.md`） | 越界写操作 | 只读；改动以贴代码/命令形式交付，等“执行” |
| 卡片里编造工具返回样例（“已超出 7 天”） | 凭印象写证据 | 样例一律从源码或实测输出里取 |
| 回复里先写 S3 再自我纠正“S3 写错了” | 半成品交付 | 先推演跑一遍再发 |
| 断言预期值凭猜测（`["K002"]`） | 用猜测替代事实 | 写在预期前先跑一次看真实输出 |
| `.gitignore` 漏 `-wal/-shm` | 凭旧经验给规则 | 给规则前先确认文件的真实产物形态 |

底线：**没有验证的事写“未验证”，没有依据的数字不写。**
