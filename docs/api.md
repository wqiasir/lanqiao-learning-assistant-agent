# 接口文档

本文档描述「学习助手 Agent 系统」对外提供的 REST 接口（对应设计文档 `design.md` 2.2 节）。

- **统一响应信封**：`{ "code": <int|str>, "message": <str>, "data": <object|null> }`
  - 成功：`code = 0`，`message = "ok"`，业务数据在 `data` 中；
  - 失败：`code` 为错误码字符串，`message` 为可读提示，`data = null`。
- **问答过程**支持 SSE 流式推送，事件类型：`thinking` / `tool_call` / `answer` / `error` / `done`。
- 接口字段遵循「只增不删、只加不改语义」以保持向后兼容。

## 接口清单

| 接口 | 方法 | 路径 | 用途 | 稳定性 |
|------|------|------|------|--------|
| 问答 | POST | `/api/chat` | 提交问题，返回回答（支持 SSE 流式） | 稳定 |
| 文件上传 | POST | `/api/files/pdf` | 上传 PDF 并提取正文，供本轮问答使用 | 实验 |
| 新建会话 | POST | `/api/sessions` | 创建空上下文会话，返回会话标识 | 稳定 |
| 会话列表 | GET | `/api/sessions` | 列出历史会话 | 稳定 |
| 会话详情 | GET | `/api/sessions/{session_id}` | 获取会话消息列表 | 稳定 |
| 重命名会话 | PATCH | `/api/sessions/{session_id}/title` | 修改会话名称 | 稳定 |
| 置顶会话 | PATCH | `/api/sessions/{session_id}/pin` | 置顶 / 取消置顶会话 | 稳定 |
| 删除会话 | DELETE | `/api/sessions/{session_id}` | 删除会话及其消息 | 稳定 |
| 清空历史 | DELETE | `/api/sessions/{session_id}/messages` | 清空当前会话上下文 | 稳定 |
| 会话导出 | POST | `/api/sessions/{session_id}/export` | 导出会话文件（md/txt/json） | 实验 |
| 模板列表 | GET | `/api/templates` | 查看可用提示词模板 | 稳定 |
| 新增模板 | POST | `/api/templates` | 新增提示词模板 | 实验 |
| 修改模板 | PUT | `/api/templates/{template_id}` | 修改提示词模板 | 实验 |
| 删除模板 | DELETE | `/api/templates/{template_id}` | 删除提示词模板（默认模板不可删） | 实验 |
| 切换模板 | PUT | `/api/sessions/{session_id}/template` | 为会话切换提示词模板 | 实验 |
| 服务端配置 | GET | `/api/config` | 查看服务端当前生效的模型配置（Key 掩码） | 稳定 |
| 健康检查 | GET | `/api/health` | 探活与依赖状态 | 稳定 |

## 详细说明

### 1. 问答 `POST /api/chat`

请求体：

```json
{ "session_id": "s-20261219-001", "message": "123×456 等于多少？", "template_id": null, "stream": false }
```

> 可选字段：`document_context`（本轮临时 PDF 正文，`{filename, content}`）、`api_config`（浏览器端临时覆盖 `{api_key, base_url, model}`）。

响应（非流式）：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "session_id": "s-20261219-001",
    "answer": "123×456 = 56088。",
    "thinking": ["第 1 轮：模型决定调用 calculator", "第 2 轮：无需继续调用工具，整理并输出回答"],
    "tool_calls": [
      { "tool_name": "calculator", "arguments": { "expression": "123*456" },
        "result": "{\"expression\": \"123*456\", \"result\": 56088}", "status": "success", "duration_ms": 3 }
    ]
  }
}
```

> 已接入真实 Agent；`thinking` 为可审计的决策摘要，`tool_calls` 包含参数、结果、状态和耗时。

### 2. 文件上传 `POST /api/files/pdf`

`multipart/form-data`，字段名 `file`，仅接受 `.pdf`，最大 10 MB。返回：

```json
{ "code": 0, "message": "ok",
  "data": { "filename": "讲义.pdf", "pages": 12, "characters": 8421, "text": "...", "truncated": false } }
```

> 服务端不落盘文件；提取到的正文需在下一轮 `/api/chat` 的 `document_context` 中回传。加密或扫描版 PDF 会返回 400。

### 3. 新建会话 `POST /api/sessions`

```json
{ "code": 0, "message": "ok",
  "data": { "session_id": "s-20261219-001", "created_at": "2026-12-19T21:40:00+00:00", "status": "active" } }
```

### 4. 会话列表 `GET /api/sessions`

```json
{ "code": 0, "message": "ok",
  "data": { "items": [ { "session_id": "s-001", "title": "关于函数概念的追问", "pinned": false, "created_at": "...", "status": "active" } ] } }
```

### 5. 会话详情 `GET /api/sessions/{session_id}`

```json
{ "code": 0, "message": "ok",
  "data": { "session_id": "s-001", "title": "关于函数概念的追问", "pinned": false, "status": "active",
            "bound_template_id": "default",
            "messages": [ { "role": "user", "content": "什么是函数", "timestamp": "..." } ] } }
```

### 6. 重命名 / 置顶会话

- `PATCH /api/sessions/{session_id}/title`，请求体 `{ "title": "新名称" }`；
- `PATCH /api/sessions/{session_id}/pin`，请求体 `{ "pinned": true }`。

### 7. 删除 / 清空会话

- `DELETE /api/sessions/{session_id}` 删除整个会话；
- `DELETE /api/sessions/{session_id}/messages` 清空历史，返回 `{ "status": "cleared" }`。

### 8. 会话导出 `POST /api/sessions/{session_id}/export`

查询参数 `format`：`markdown`（默认）/ `txt` / `json`。返回对应 `Content-Type` 的文件下载，
`Content-Disposition` 携带按首问总结命名的文件名。会话为空时返回 `EXPORT_EMPTY`。

### 9. 模板管理

- 列表：`GET /api/templates` → `{ "items": [ { "template_id": "default", "name": "默认学习助手", "role_summary": "...", "is_default": true } ] }`
- 新增：`POST /api/templates`，请求体为完整模板（`template_id/name/role_setting/constraints/is_default`）；
- 修改：`PUT /api/templates/{template_id}`；
- 删除：`DELETE /api/templates/{template_id}`，默认模板不可删除，绑定被删模板的会话会自动回退默认模板；
- 切换：`PUT /api/sessions/{session_id}/template`，请求体 `{ "template_id": "exam_coach" }`。

### 10. 健康检查 `GET /api/health`

```json
{ "code": 0, "message": "ok", "data": { "status": "ok", "llm_available": false } }
```

### 11. 服务端配置 `GET /api/config`

返回服务端 `.env` 当前生效的模型配置，密钥仅以掩码返回、不泄露明文：

```json
{ "code": 0, "message": "ok",
  "data": { "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat", "api_key_set": true, "api_key_masked": "********" } }
```

## 错误码表

| 错误码 | 含义 |
|--------|------|
| `INVALID_INPUT` | 输入非法（如空问题） |
| `SESSION_NOT_FOUND` | 会话不存在或已失效 |
| `SESSION_CREATE_FAILED` | 会话创建失败 |
| `LLM_UNAVAILABLE` | 模型服务不可用 |
| `LLM_TIMEOUT` | 模型响应超时 |
| `TOOL_INVALID_ARGS` | 工具参数错误 |
| `TOOL_TIMEOUT` | 工具执行超时 |
| `TOOL_NOT_FOUND` | 调用了未注册工具 |
| `TEMPLATE_NOT_FOUND` | 模板不存在 |
| `EXPORT_EMPTY` | 会话为空，无法导出 |
| `EXPORT_FAILED` | 导出失败 |
| `INTERNAL_ERROR` | 系统内部未预期异常 |

## SSE 事件说明

`stream=true` 时返回 `text/event-stream`，事件类型：

- `thinking`：思考过程增量；
- `tool_call`：工具调用记录（工具名、入参、结果、状态）；
- `answer`：回答文本增量；
- `error`：错误信息；
- `done`：本次问答结束。

> `stream=true` 时按上述事件实时推送；前端默认启用流式，并逐块渲染回答。
