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
| 新建会话 | POST | `/api/sessions` | 创建空上下文会话，返回会话标识 | 稳定 |
| 会话列表 | GET | `/api/sessions` | 列出历史会话 | 稳定 |
| 会话详情 | GET | `/api/sessions/{session_id}` | 获取会话消息列表 | 稳定 |
| 清空历史 | DELETE | `/api/sessions/{session_id}/messages` | 清空当前会话上下文 | 稳定 |
| 会话导出 | POST | `/api/sessions/{session_id}/export` | 导出 Markdown 会话文件 | 实验 |
| 模板列表 | GET | `/api/templates` | 查看可用提示词模板 | 稳定 |
| 切换模板 | PUT | `/api/sessions/{session_id}/template` | 为会话切换提示词模板 | 实验 |
| 健康检查 | GET | `/api/health` | 探活与依赖状态 | 稳定 |

## 详细说明

### 1. 问答 `POST /api/chat`

请求体：

```json
{ "session_id": "s-20261219-001", "message": "123×456 等于多少？", "template_id": null, "stream": false }
```

响应（非流式）：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "session_id": "s-20261219-001",
    "answer": "123×456 = 56088。",
    "thinking": ["识别为数值计算问题，决定调用计算器工具"],
    "tool_calls": [
      { "tool_name": "calculator", "arguments": { "expression": "123*456" },
        "result": "56088", "status": "success", "duration_ms": 3 }
    ]
  }
}
```

> 已接入真实 Agent；`thinking` 为可审计的决策摘要，`tool_calls` 包含参数、结果、状态和耗时。

### 2. 新建会话 `POST /api/sessions`

```json
{ "code": 0, "message": "ok",
  "data": { "session_id": "s-20261219-001", "created_at": "2026-12-19T21:40:00+00:00", "status": "active" } }
```

### 3. 会话列表 `GET /api/sessions`

```json
{ "code": 0, "message": "ok",
  "data": { "items": [ { "session_id": "s-001", "title": "关于函数概念的追问", "created_at": "...", "status": "active" } ] } }
```

### 4. 会话详情 `GET /api/sessions/{session_id}`

```json
{ "code": 0, "message": "ok",
  "data": { "session_id": "s-001", "status": "active",
            "messages": [ { "role": "user", "content": "什么是函数", "timestamp": "..." } ] } }
```

### 5. 清空历史 `DELETE /api/sessions/{session_id}/messages`

```json
{ "code": 0, "message": "ok", "data": { "session_id": "s-001", "status": "cleared" } }
```

### 6. 会话导出 `POST /api/sessions/{session_id}/export`

返回 `Content-Type: text/markdown` 文件，`Content-Disposition: attachment; filename=<首问总结>.md`。
会话为空时返回 `EXPORT_EMPTY`。

### 7. 模板列表 `GET /api/templates`

```json
{ "code": 0, "message": "ok",
  "data": { "items": [ { "template_id": "default", "name": "默认学习助手", "role_summary": "...", "is_default": true } ] } }
```

### 8. 切换模板 `PUT /api/sessions/{session_id}/template`

请求体：`{ "template_id": "exam_coach" }`。模板不存在返回 `TEMPLATE_NOT_FOUND`。

### 9. 健康检查 `GET /api/health`

```json
{ "code": 0, "message": "ok", "data": { "status": "ok", "llm_available": false } }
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

> 当前版本请使用 `stream=false`；SSE 完整流式事件将在后续阶段实现。
