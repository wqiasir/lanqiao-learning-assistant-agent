# 学习助手 Agent 系统

> 蓝桥 IT 人才培养 · 大模型应用开发工程师 —— 项目 A（任务 1）
> 具备工具调用的学习助手智能体：聊天答疑、自主工具调用、多轮会话记忆、Web 交互、幻觉抑制。

## 项目简介

本项目是一个「学习助手 Agent」系统：学习者在 Web 页面提出学习问题，Agent 不仅能聊天答疑，
还能自主判断是否需要调用工具（计算器、本地文档检索、代码解释），并实时展示思考过程与
工具调用记录、以 Markdown 渲染回答；支持多轮会话记忆、会话新建/清空/重命名/置顶/导出，
可上传 PDF 结合资料答疑，并通过知识库无信息时拒答来抑制幻觉。

## 核心功能

| 能力 | 说明 |
|------|------|
| 角色化对话与幻觉抑制 | 以学习助手身份回答，知识库无依据时明确拒答，不编造 |
| 工具调用（Function-Calling） | 自主决策调用计算器、本地文档检索工具（代码解释为拓展） |
| 会话记忆 | 多轮上下文、新建会话、清空历史、按首问总结命名会话文件 |
| 会话管理增强 | 重命名、置顶、删除会话，多格式导出（Markdown / TXT / JSON） |
| PDF 资料阅读 | 上传 PDF 自动提取正文，结合资料总结与答疑（仅用于本轮问答，不落盘） |
| Web 交互页面 | 输入问题、展示对话与思考过程/工具调用记录、会话操作入口 |
| AI 回答渲染 | 回答以 Markdown 渲染（标题/列表/代码块/表格等，离线安全、防 XSS） |
| 实时流式输出 | 思考过程、工具调用与回答分块经 SSE 实时推送 |
| 配置管理 | 默认展示服务端 `.env` 当前配置（Key 掩码）；前端修改仅临时生效并弹框提示 |
| 异常处理 | 模型调用失败、工具参数错误等给出可读提示 |
| 拓展能力 | 代码解释工具、会话导出、提示词模板管理（含前端增删改查弹窗） |
| 界面体验 | 深色模式、响应式侧栏、可拖拽侧栏宽度 |

## 技术栈

- Python 3.10+
- FastAPI + Uvicorn（Web 服务）
- LangChain（ChatOpenAI 编排，已接入大模型与 Function-Calling）
- 外部大模型 API（通过环境变量配置）
- Pydantic / pydantic-settings（数据模型与配置）

## 目录结构

```text
project/
├── app/
│   ├── main.py                 # FastAPI 应用入口
│   ├── config.py               # 环境变量配置加载
│   ├── api/                    # 接口层：chat/files/session/template/export/config/deps
│   ├── core/                   # Agent 核心：agent/llm_client/prompt/exceptions
│   ├── tools/                  # 工具层：base/registry/calculator/doc_retriever/code_explainer
│   ├── memory/                 # 会话记忆层：session_manager/storage
│   ├── models/                 # 领域数据模型与接口出入参
│   ├── prompts/templates.json  # 提示词模板配置
│   └── utils/                  # logger / sanitizer
├── static/                     # 前端静态资源（index.html / css / js）
├── data/                       # knowledge_base（知识库）与 sessions（会话存储）
├── tests/                      # 测试
├── docs/                       # 架构与接口文档
├── requirements.txt
├── .env.example
└── README.md
```

## 环境变量

参见 `.env.example`，关键配置：

| 变量 | 说明 | 默认 |
|------|------|------|
| `LLM_API_KEY` | 大模型服务密钥（必填，勿入库） | 无 |
| `LLM_BASE_URL` | 大模型服务地址 | `https://api.example.com/v1` |
| `LLM_MODEL` | 模型名称 | `gpt-3.5-turbo` |
| `LLM_TIMEOUT_SECONDS` | 单次问答端到端超时（秒） | `30` |
| `LLM_MAX_RETRY` | 模型调用失败重试次数 | `1` |
| `KNOWLEDGE_BASE_DIR` | 本地知识库目录 | `data/knowledge_base` |
| `SESSION_STORAGE_DIR` | 会话存储目录 | `data/sessions` |
| `DOC_RETRIEVE_TOP_K` | 文档检索返回片段数 | `5` |

## 安装与运行

```bash
pip install -r requirements.txt
cp .env.example .env        # 填入真实的 LLM_API_KEY 等配置
uvicorn app.main:app --reload
```

启动后访问 `http://localhost:8000/` 打开 Web 交互页面；接口文档（自动生成）见 `http://localhost:8000/docs`。

## 当前阶段说明

当前已完成 **可联调的核心 MVP**，覆盖项目 A 的全部基础功能与三项拓展加分：

- `LLMClient` 通过 LangChain `ChatOpenAI` 接入任意 OpenAI 兼容模型，支持 Function Calling、超时与重试；
- 计算器使用 AST 白名单求值，禁止 `eval/exec`；文档检索支持本地 Markdown/TXT 分块和 BM25 排序；
- `AgentOrchestrator` 已实现多轮工具调用循环、错误结果回喂、最多 5 轮限制、决策摘要和工具耗时记录；
- `/api/chat` 已接入真实 Agent，前端可展示回答、决策摘要和工具调用记录，并以 Markdown 渲染回答；问答支持 SSE 流式输出（thinking/tool_call/answer/done 实时推送）；
- 支持 PDF 上传阅读、会话重命名/置顶/删除、多格式导出（Markdown/TXT/JSON）、提示词模板管理（前端可增删改查）与 Python 代码静态解释；
- 新增 `GET /api/config` 展示服务端 `.env` 当前配置（Key 掩码）；前端默认显示该配置，手动修改会提示“仅临时生效，永久生效请配置 `.env`”；
- 内置 7 份演示知识库文档（Python、FastAPI、大模型基础、数据结构、HTTP、SQL、学习方法），可直接演示文档检索与依据资料作答；测试通过 Fake LLM 覆盖完整工具调用链路，无需 API Key。

会话已自动保存到 `data/sessions/*.json`，重启后可在页面恢复。

### 运行测试

```bash
python -m pytest -q          # 单元 + 接口测试（无需 API Key）
python -m unittest discover -s tests -v
python -m unittest tests.smoke_check -v
```
## 相关文档

- 架构说明：[`docs/architecture.md`](docs/architecture.md)
- 接口文档：[`docs/api.md`](docs/api.md)
