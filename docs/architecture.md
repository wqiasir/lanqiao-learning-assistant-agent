# 架构说明

## 1. 总体架构

```text
浏览器（HTML/CSS/JS）──HTTP/JSON──> FastAPI ──LangChain / OpenAI 兼容协议──> LLM API
                                      ├── 本地知识库（Markdown/TXT，BM25 检索）
                                      └── 会话文件（data/sessions/*.json）
```

## 2. 组件职责

| 组件 | 当前实现 |
|---|---|
| Web 页面 | 问答、历史会话恢复、新建/清空/重命名/置顶/删除/导出、模板切换、PDF 上传、决策摘要与工具记录展示、深色模式 |
| Chat API | 统一响应信封；问答已接入 Agent，支持 `stream=true` 的 SSE 流式推送 |
| AgentOrchestrator | 组装历史与系统提示词，执行最多 5 轮 Function-Calling 循环，将工具结果回喂模型 |
| LLMClient | LangChain ChatOpenAI、工具 Schema 转换、超时/重试、厂商异常归一化 |
| PromptBuilder | 角色与约束装配；检索无结果时要求明确拒答，禁止虚构来源 |
| ToolRegistry | 注册、查找、Pydantic 参数校验、统一异常转换 |
| CalculatorTool | AST 白名单求值，无 eval/exec，限制大整数与幂运算 |
| DocRetrieverTool | Markdown/TXT 读取、段落分块、中文单字/二元词与英文词元、BM25 Top-K |
| CodeExplainerTool | Python AST 静态结构解释；不执行代码；其他语言提供文本统计 |
| SessionManager | 内存索引、变更后自动落盘、清空/继续提问、模板绑定 |
| SessionStorage | 首问摘要 + session_id 文件命名、原子替换、启动恢复、损坏文件隔离 |
| Files API | 校验并解析上传的 PDF（≤10 MB、≤5 万字），提取正文供本轮问答，不在服务端留存文件 |
| Template API | 模板列表、新增、修改、删除和会话切换；默认模板不可删除 |
| Export API | 导出会话，支持 Markdown / TXT / JSON，含消息、工具参数、结果、状态与耗时 |

## 3. 问答主流程

1. 校验 session_id 和非空问题，加载会话绑定的提示词模板；
2. 将系统提示词、历史用户/助手消息和本次问题发送给 LLM；
3. 模型返回工具调用时，由注册表校验参数并执行，记录结果或失败原因；
4. 工具结果作为 tool 消息回喂模型，直到生成最终回答；最多执行 5 轮，避免死循环；
5. 保存用户、工具和助手消息，返回 `answer + thinking + tool_calls`。

`thinking` 是可审计的决策摘要，不展示模型的隐藏思维链。工具失败不会直接中断问答，模型会收到失败原因并如实说明。

## 4. 会话文件

```json
{
  "session": {"session_id": "s-...", "first_user_summary": "...", "bound_template_id": "default"},
  "messages": [{"message_id": "m-...", "role": "user", "content": "..."}]
}
```

写入采用临时文件 + 原子替换；重启后自动加载。单个损坏文件不会阻止其他会话恢复。

## 5. 扩展点

新增工具只需继承 `BaseTool` 并注册到 `ToolRegistry`；新增模型供应商只需调整 `.env` 的 OpenAI 兼容配置。后续可增加向量检索和数据库会话存储。
