# 项目启动与验证流程

## 1. 启动

在项目根目录新开一个终端：

```powershell
$env:GFC_CHECKPOINT_DB = "checkpoints-dev.db"
uv run uvicorn app.api:app --reload --port 8000
```

说明：

- `GFC_CHECKPOINT_DB` 只把会话 checkpoint 指向 dev 库。
- `tickets.db` 仍使用默认文件，验证过程会往 `tickets.db` 写入真实工单记录。
- 启动成功后会显示 `Uvicorn running on http://127.0.0.1:8000`。

浏览器打开：

- 用户聊天页：<http://127.0.0.1:8000/>
- 人工工作台：<http://127.0.0.1:8000/human-agent>
- Swagger：<http://127.0.0.1:8000/docs>

## 2. 功能验证

### A. 普通对话与工具

在用户页依次发送：

- [ ] `你好`：正常回复，不转人工
- [ ] `查一下 A1001 的订单状态`：返回发货/物流信息
- [ ] `A1003 能退货吗`：返回订单及签收信息，并提示可申请人工，不自动转人工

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

4. [ ] 人工工作台选中该会话，发一条回复：用户页约 2 秒内显示人工消息；再次查 `/tickets`，状态变成 `processing`
5. [ ] 人工接管期间，用户再发一条消息：人工工作台约 2 秒内显示消息；用户页不会出现新的 Agent 回复
6. [ ] 人工工作台点“结束人工”：查 `/tickets`，状态变成 `closed`；工单仍在列表里，但人工工作台的待办过滤里不再出现该会话
7. [ ] 在同一个用户页再次发送 `我要转人工客服`：再次进入等待人工；查 `/tickets`，是同一个 `ticket_id`，状态变回 `open`，工单没有新增一行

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

验证完成后按 `Ctrl+C` 停止服务。
