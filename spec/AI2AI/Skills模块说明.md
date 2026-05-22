# Skills 模块说明

## 概述

Skills 模块采用 agentskills.io 标准，支持渐进式加载（Progressive Disclosure）。

### 当前状态

| 功能 | 状态 | 说明 |
|------|------|------|
| Skill 发现（Discovery） | ✅ | `src/skills/discovery.py` — yaml.safe_load() 解析 SKILL.md 元数据 |
| Skill 激活（Activation） | ✅ | `src/skills/activation.py` — 按需加载 prose/executor/templates/references |
| Skill 执行（Execution） | ✅ | `src/skills/execution.py` — 输入校验 → 执行 → 输出校验 |
| SkillProvider 注册 | ✅ | `src/tools/providers/skill_provider.py` — 实现 IToolProvider，注册到 ToolRegistry |
| 纯提示词 Skill | ✅ | 无 executor.py 的 Skill 通过 prose 注入系统提示词工作 |
| StreamAgent 集成 | ✅ | Agent Loop 通过 ToolRegistry 直接执行 |
| Web API 集成 | ✅ | `/api/chat/stream` 和 `/api/chat/message` |

---

## 目录结构

```
skills/                           # 技能根目录
├── _skill-template/              # Skill 模板（复制创建新 Skill）
│   ├── SKILL.md                  # 核心指令 + 元数据（必需）
│   ├── templates/                # 常用模板
│   ├── examples/                 # 优秀/反例
│   ├── references/               # 规范、规则
│   └── scripts/
│       └── executor.py           # 执行脚本
│
├── sqlite-query-skill/           # SQLite 查询技能
│   ├── SKILL.md
│   └── scripts/
│       └── executor.py
│
├── skill-creator/                # Skill 创建工具（元技能）
│   ├── SKILL.md
│   └── scripts/
│       └── executor.py
│
├── big-data-study/               # 大数据学习助手
│   ├── SKILL.md
│   └── scripts/
│       └── executor.py
│
└── frontend-design/              # 前端设计助手（纯提示词 Skill）
    ├── SKILL.md
    └── LICENSE.txt
```

---

## SKILL.md 配置规范

### 简洁格式（纯提示词 Skill）

```yaml
---
name: frontend-design
description: 前端界面设计专家
---

（SKILL.md 正文：指导 LLM 如何进行前端设计的 prose）
```

### 完整格式（带 executor 的 Skill）

```yaml
---
name: skill-name
description: 技能描述
version: 1.0.0
author: your-name
tags: [tag1, tag2]
tier: optional                    # built-in / optional / community
category: coding                  # coding / creative / productivity / research
intents:
  - intent_code1
keywords:
  - 关键词1
examples:
  - "示例输入1"
adapter:
  type: python
  entry: scripts/executor.py
input_schema:
  type: object
  properties:
    query:
      type: string
      description: 用户查询
  required: [query]
output_schema:
  type: object
  properties:
    response:
      type: string
execution:
  timeout: 30
  stream_enabled: true
---

（SKILL.md 正文：prose 指导 LLM 何时用、怎么用）
```

---

## 核心数据类

### SkillManifest（Discovery 阶段产物）

```python
@dataclass
class SkillManifest:
    name: str                      # 必需
    description: str               # 必需
    version: str = "1.0.0"
    keywords: List[str] = []
    tier: str = "optional"
    category: str = ""
    skill_path: str = ""
    skill_md_path: str = ""
    has_executor: bool = False
    input_schema: Optional[Dict] = None
    output_schema: Optional[Dict] = None
```

### SkillResources（Activation 阶段产物）

```python
@dataclass
class SkillResources:
    prose: str = ""                # SKILL.md 正文
    references: Dict[str, str] = {}
    templates: Dict[str, str] = {}
    executor: Optional[Callable] = None
    raw_content: str = ""
```

---

## 渐进式加载流程

```
Phase 1 - Discovery（启动时）
  SkillDiscovery.discover_all()
  → 扫描 skills/ 目录
  → yaml.safe_load() 解析 YAML frontmatter
  → SkillManifest（仅元数据，不加载重资源）
  → SkillProvider._manifest_to_tool()
  → 注册到 ToolRegistry

Phase 2 - Activation（被 LLM 选中时，按需加载）
  SkillActivation.activate(manifest)
  → 加载 SKILL.md 正文（prose）
  → 加载 executor.py（如果存在）
  → 加载 references/、templates/
  → SkillResources

Phase 3 - Execution（执行时）
  SkillExecution.execute(manifest, resources, context, input_data)
  → 输入校验（如果定义了 input_schema）
  → 执行 executor(context, input_data)
  → 统一返回 ToolResult
```

---

## SkillProvider 注册

```python
from src.tools.providers.skill_provider import SkillProvider

# 在 FastAPI lifespan 中
skill_provider = SkillProvider("skills")
registered = skill_provider.register_to_registry(runtime.tool_registry)
# 返回: ['big-data-study', 'frontend-design', 'skill-creator', 'sqlite-query-skill']
```

---

## 工具执行路径

```
LLM Function Calling → tool_calls
    ↓
StreamAgent._execute_tool(tool_name, parameters)
    ↓
tool_registry.get(tool_name)  →  Tool 对象
    ↓
tool.execute(**parameters)
    ↓
handler 内部：
  - 有 executor → SkillActivation + SkillExecution
  - 无 executor → 返回 prose guidance（纯提示词 Skill）
    ↓
ToolResult
```

---

## 已注册的 Skills

| Skill | 类型 | 有 executor | 说明 |
|-------|------|------------|------|
| `skill.sqlite-query-skill` | 执行型 | ✅ | SQLite 数据库查询 |
| `skill.skill-creator` | 执行型 | ✅ | 创建/列出/验证 Skill |
| `skill.big-data-study` | 执行型 | ✅ | 大数据学习助手 |
| `skill.frontend-design` | 提示词型 | ❌ | 前端界面设计指导 |

---

## 如何创建新 Skill

### 执行型 Skill（有 executor.py）

```bash
# 1. 复制模板
cp -r skills/_skill-template skills/my-skill

# 2. 编辑 skills/my-skill/SKILL.md

# 3. 实现 skills/my-skill/scripts/executor.py
```

executor.py 规范：

```python
async def execute(context: dict, input_data: dict) -> dict:
    """context: {skill_path, session_id}
       input_data: 用户输入参数
       返回: {"success": bool, "data": ..., "response": ...}"""
    return {"success": True, "response": "处理完成"}
```

### 纯提示词 Skill（无 executor.py）

只需创建 `skills/my-skill/SKILL.md`：

```markdown
---
name: my-skill
description: 技能描述
---

（详细的 prose 指导内容，注入到系统提示词）
```

重启服务后自动发现和注册。

---

*文档更新时间: 2026-05-21*
