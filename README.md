# 电商智能客服 Agent

基于 LangGraph 的电商客服 agent，目标是**可评测、有权限边界、支持人工接管**。

> 状态：进行中 · 当前进度 I1（最小图 + 会话记忆已验证 + 工具调用 + 最小测评）

## 设计要点

- 状态查询走工具调用，政策条款走 RAG（答案在库里，不在向量库里）
- 读写分层的工具契约，写操作需二次确认 + 幂等键
- 越权请求拦截 + 转人工（interrupt 挂起）
- golden set 驱动的回归评测，每条迭代红→绿

## 快速开始

```bash
cp .env.example .env   # 填入 OPENAI_API_KEY 等
uv sync
uv run python -m app.demos
