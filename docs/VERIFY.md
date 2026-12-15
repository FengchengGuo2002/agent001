# 服务启动与验证

本文档统一记录本地启动、Docker 启动与关闭命令，以及启动后的功能验证流程。

## 1. 环境前提

- 项目根目录：`D:\code\GFC_Agent_001`
- 本地运行：Python 3.12、uv
- 根目录 `.env` 已填写 `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`MODEL_NAME`（不要提交到 Git）
- Docker 运行：Docker Desktop 已启动，且 `docker version` 能同时看到 Client 和 Server 两段
- 容器持久化需要 `src/app/data/tickets.py` 支持 `GFC_TICKETS_DB`，`build.py` 已支持 `GFC_CHECKPOINT_DB`

## 2. 方式一：本地启动

在项目根目录新开终端：

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run uvicorn app.api:app --reload --port 8000
```

说明：

- `GFC_CHECKPOINT_DB` 把会话 checkpoint 指向 dev 库，避免污染主库。
- `tickets.db` 默认仍使用根目录的 `tickets.db`；如需隔离工单库，可额外设置 `$env:GFC_TICKETS_DB = "tickets-dev.db"`。
- 启动成功后终端会显示 `Uvicorn running on http://127.0.0.1:8000`。
- 停止服务：终端按 `Ctrl+C`。

## 3. 方式二：Docker 启动与关闭

### 3.1 首次准备

确认根目录存在 `Dockerfile`、`.dockerignore`、`docker-compose.yml`，并且 `.env` 已填写（只通过 `env_file` 注入容器，不进镜像）。

确认 Docker Desktop 已启动，然后检查：

```powershell
docker version
docker run --rm hello-world
```

`docker version` 必须包含 Server 段；如果报 `npipe:////./pipe/dockerDesktopLinuxEngine` 找不到，说明 Docker Desktop 还没启动，先打开它并等待引擎进入 Running 状态。

### 3.2 构建与启动

```powershell
docker compose build
docker compose up -d
```

查看状态和日志：

```powershell
docker compose ps
docker compose logs -f web
```

看到 `Uvicorn running on http://0.0.0.0:8000` 后即可访问页面。

### 3.3 常用操作

```powershell
# 重启容器
docker compose restart

# 停止并删除容器（数据卷保留）
docker compose down

# 改代码后重新构建并启动
docker compose up -d --build

# 停止并删除数据卷（会清空 checkpoints.db 和 tickets.db，慎用）
docker compose down -v
```

说明：

- 数据卷 `agent_data` 挂载到容器的 `/app/data`，保存 `checkpoints.db` 和 `tickets.db`；
- `docker compose down` 不会删除数据，只有 `down -v` 才会删除数据卷；
- 容器内不开启 `--reload`，使用单 worker 运行。

### 3.4 Docker 网络排查

如果构建时出现网络超时：

1. 在 Docker Desktop 中配置代理：Settings → Resources → Proxies → Manual proxy configuration，填写本机代理地址，Apply & Restart；
2. 或者配置镜像加速器：Settings → Docker Engine 的 `registry-mirrors`；
3. 检查 WSL 状态：

```powershell
wsl --status
wsl --shutdown
docker context ls
docker context use desktop-linux
```

4. 用 `docker run --rm hello-world` 验证容器网络正常后再重新构建。

## 4. 访问地址

- 用户聊天页：<http://127.0.0.1:8000/>
- 人工工作台：<http://127.0.0.1:8000/human-agent>
- Swagger：<http://127.0.0.1:8000/docs>

## 5. 功能验证

### A. 普通对话与工具

在用户页依次发送：

- [ ] `你好`：正常回复，不转人工
- [ ] `查一下 A1001 的订单状态`：返回发货/物流信息
- [ ] `A1003 能退货吗`：返回订单及签收信息，并提示可申请人工，不自动转人工
- [ ] 点页面右上角“新对话”：消息区清空，重新出现欢迎语；再发消息是新会话，原会话仍保留在数据库
- [ ] 刷新页面：当前会话的历史消息应恢复；手机浏览器可通过局域网地址访问（`crypto.randomUUID` 不可用时会走兜底）

### B. 转人工与工单流转

1. [ ] 用户页发送 `我要转人工客服`：回复“已为您转接人工客服，请稍候……”，页面进入等待人工状态
2. [ ] 打开或刷新人工工作台：列表里出现该会话，显示等待接入
3. [ ] 查看工单接口：

```powershell
(Invoke-RestMethod http://127.0.0.1:8000/tickets) | ConvertTo-Json -Depth 5
```

确认：

- [ ] 新工单状态是 `open`
- [ ] 返回结果里没有 `idempotency_key` 字段

4. [ ] 人工工作台选中该会话：应能看到转人工前用户与智能客服的完整对话（消息带 `[用户]` / `[智能客服]` / `[人工客服]` 标签）
5. [ ] 人工工作台发一条回复：用户页约 2 秒内显示人工消息；再次查 `/tickets`，状态变成 `processing`
6. [ ] 人工接管期间，用户再发一条消息：人工工作台约 2 秒内显示消息；用户页不会出现新的 Agent 回复
7. [ ] 人工工作台点“结束人工”：查 `/tickets`，状态变成 `closed`；工单仍在列表里，但人工工作台的待办过滤里不再出现该会话
8. [ ] 在同一个用户页再次发送 `我要转人工客服`：再次进入等待人工；查 `/tickets`，是同一个 `ticket_id`，状态变回 `open`，工单没有新增一行

### C. 自动化验证

另开一个终端：

```powershell
uv run pytest -q
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run python eval/run_eval.py
```

预期：

- [ ] pytest 全部通过
- [ ] 评测输出 `10/10 通过`

验证完成后按 `Ctrl+C` 停止本地服务；Docker 服务用 `docker compose down` 停止。
