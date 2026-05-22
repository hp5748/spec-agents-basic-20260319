# Super Agent to Skill

基于 Agent Loop 的智能体开发框架与 AI 助手平台。

## 项目定位

1. **开发框架**：提供 Agent Loop、Tool Provider、Memory 等标准化组件，用于构建智能体应用
2. **助手平台**：开箱即用的 Web 聊天助手，集成 Skill、MCP 等可扩展能力

### 核心特性

- **Agent Loop 架构**：BaseAgentLoop 模板方法模式，ReAct / Plan-Execute 可插拔
- **Progressive Disclosure**：Skill 三阶段渐进式加载（Discovery -> Activation -> Execution），对齐 agentskills.io
- **IToolProvider 统一接口**：SkillProvider / MCPProvider 实现 IToolProvider，注册到 ToolRegistry
- **Runtime 容器**：替代全局单例，统一生命周期管理
- **Spec 驱动开发**：Me2AI（用户意图）+ AI2AI（代码状态）分层管理

### 业界标准对齐

| 标准 | 对齐内容 |
|------|----------|
| **agentskills.io** | Skill Progressive Disclosure（Discovery -> Activation -> Execution） |
| **MCP 规范** | tools/list、tools/call，通过 MCPProvider 注册 |
| **OpenAI Tool Use** | Function Calling schema 格式、tool_calls 流式处理 |
| **ReAct 模式** | Reason-Act-Observe 循环 |

---

## 目录结构

```
├── spec/                            # 规范文档（Spec 驱动）
│   ├── Me2AI/                       # 用户维护：设计意图与技术约束
│   └── AI2AI/                       # AI 维护：代码状态结构化总结
│
├── src/                             # 源代码
│   ├── core/                        # 核心层
│   │   ├── interfaces.py            # IToolProvider / IAgentLoop / IMemory / IPlugin
│   │   ├── types.py                 # AgentContext 统一上下文
│   │   └── runtime.py               # Runtime 容器
│   │
│   ├── agent/                       # Agent 层
│   │   ├── loop.py                  # BaseAgentLoop 模板方法基类
│   │   ├── react.py                 # ReActLoop（Reason-Act-Observe）
│   │   ├── stream_agent.py          # 流式 Agent（Agentic Loop 核心）
│   │   ├── system_prompt.py         # 系统提示词构建
│   │   ├── hooks.py                 # Hook 管理
│   │   ├── tool_registry.py         # 统一工具注册表
│   │   ├── tool.py                  # Tool / ToolType / ToolResult
│   │   └── chain_tracker.py         # 调用链追踪
│   │
│   ├── skills/                      # Skills 渐进式加载（agentskills.io 标准）
│   │   ├── types.py                 # SkillManifest / SkillResources / SkillState
│   │   ├── discovery.py             # Phase 1：元数据扫描（yaml.safe_load）
│   │   ├── activation.py            # Phase 2：按需加载完整资源
│   │   └── execution.py             # Phase 3：输入校验 -> 执行 -> 输出校验
│   │
│   ├── tools/                       # Tool Provider 层
│   │   └── providers/
│   │       ├── skill_provider.py    # SkillProvider (IToolProvider)
│   │       └── mcp_provider.py      # MCPProvider (IToolProvider)
│   │
│   ├── mcp/                         # MCP 模块
│   │   ├── client.py                # MCP 客户端
│   │   ├── config.py                # 配置加载器
│   │   └── transport/               # 传输层（stdio / http）
│   │
│   ├── memory/                      # 记忆系统
│   │   ├── conversation.py          # 会话记忆
│   │   ├── summarizer.py            # 对话总结
│   │   ├── shared_state.py          # 上下文共享
│   │   ├── working.py               # 工作记忆（单次请求）
│   │   └── longterm.py              # 长期记忆（跨会话）
│   │
│   ├── plugins/                     # 插件系统
│   │   ├── hooks.py                 # HookManager + HookResult
│   │   ├── base.py                  # PluginBase
│   │   └── manager.py               # PluginManager
│   │
│   ├── config/                      # 配置模块
│   ├── llm_client.py                # LLM 客户端（OpenAI SDK）
│   │
│   └── web/                         # Web 服务
│       ├── main.py                  # FastAPI 入口 + lifespan（SkillProvider 注册）
│       ├── dependencies.py          # DI（Runtime 注入）
│       └── routes/
│           ├── chat.py              # 聊天接口（SSE + 非流式）
│           └── session.py           # 会话接口
│
├── skills/                          # Skill 仓库（自动发现）
│   ├── _skill-template/             # Skill 模板
│   ├── sqlite-query-skill/          # SQLite 查询技能
│   ├── big-data-study/              # 大数据学习助手
│   ├── skill-creator/               # Skill 创建工具（元技能）
│   └── frontend-design/             # 前端设计助手（纯提示词 Skill）
│
├── static/                          # 前端静态文件
│   ├── index.html                   # 聊天界面
│   ├── css/style.css                # 暗色主题
│   └── js/
│       ├── chat.js                  # 流式核心（rAF 批处理）
│       ├── app.js                   # UI 控制器
│       └── memory.js                # 会话管理
│
├── data/                            # 数据目录
├── config/                          # 配置文件
├── script/                          # 启动脚本
└── .claude/                         # Claude 配置
```

---

## 快速开始

### 环境要求

```
Python 3.10+
```

### 安装与启动

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动 Web 服务
script/start-web.bat

# 或直接运行
python -m uvicorn src.web.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后访问：
- **Web 界面**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs

### CLI 交互模式

```bash
python main.py
```

CLI 内置命令：

| 命令 | 说明 |
|------|------|
| `skills` | 查看所有已注册的工具 |
| `/refresh` | 热刷新 Skills（新增/删除 skill 后无需重启） |
| `exit` / `quit` | 退出 |

### API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/chat/stream` | POST | 流式聊天（SSE） |
| `/api/chat/message` | POST | 非流式聊天 |
| `/api/chat/tools` | GET | 列出所有可用工具 |
| `/api/chat/refresh-skills` | POST | 热刷新 Skills |
| `/api/session/{id}` | GET | 获取会话历史 |
| `/api/session/{id}` | DELETE | 清除会话 |
| `/health` | GET | 健康检查 |

---

## 工具执行路径

```
LLM Function Calling → tool_calls
    ↓
Agent Loop → tool_registry.get(name) → tool.execute(params)
    ↑ 注册来源：
    ├── SkillProvider.register_to_registry()   # Skill 工具
    └── MCPProvider.register_to_registry()     # MCP 工具
```

---

## 如何扩展

### 创建新 Skill

```bash
# 1. 复制模板
cp -r skills/_skill-template skills/my-skill

# 2. 编辑 skills/my-skill/SKILL.md（YAML frontmatter + 正文）

# 3. 实现 skills/my-skill/scripts/executor.py（可选）
```

executor.py 规范：

```python
async def execute(context: dict, input_data: dict) -> dict:
    return {"success": True, "response": "处理完成"}
```

纯提示词 Skill 无需 executor.py，只需 SKILL.md。新增 Skill 后在 CLI 中输入 `/refresh` 即可热加载，无需重启服务。Web 模式需重启服务。

#### 热刷新接口

除了 CLI 的 `/refresh` 命令，也可以在代码中直接调用：

```python
# Runtime 暴露的刷新接口，可供 Web API 或其他场景调用
registered = runtime.refresh_skills()
# 返回当前所有注册的 Skill 名称列表
```

### 创建新 Agent Loop 模式

```python
from src.agent.loop import BaseAgentLoop
from src.core.types import AgentContext

class PlanExecuteLoop(BaseAgentLoop):
    async def _build_messages(self, context: AgentContext):
        ...

    def _should_continue(self, context, iteration):
        ...
```

---

## 技术栈

| 层级 | 技术 | 用途 |
|------|------|------|
| 前端 | HTML5 + CSS3 + JS + marked.js | Web 聊天界面（rAF 流式渲染） |
| 后端 | FastAPI | 高性能 API 服务 |
| LLM | OpenAI SDK + DeepSeek | 语言理解与生成 |
| 流式 | SSE | 实时响应 |
| 技能 | agentskills.io 标准 | 渐进式 Skill 加载 |

---

*文档更新时间: 2026-05-21*
