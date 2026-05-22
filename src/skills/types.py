"""
Skill 类型定义

对齐 agentskills.io 标准。
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class SkillState(Enum):
    """Skill 生命周期状态"""
    DISCOVERED = "discovered"      # 仅加载元数据
    ACTIVATED = "activated"        # 完整资源已加载
    EXECUTING = "executing"        # 正在执行
    ERROR = "error"                # 错误状态


@dataclass
class SkillManifest:
    """
    Skill 元数据（Discovery 阶段产物）

    仅包含 SKILL.md 的 YAML frontmatter 信息，
    足够用于工具注册和路由决策，不需要加载完整资源。

    对齐 agentskills.io 标准：
    - name: 必需
    - description: 必需
    - 其他字段可选
    """

    # 必需字段
    name: str
    description: str

    # 元数据（可选）
    version: str = "1.0.0"
    keywords: List[str] = field(default_factory=list)
    tier: str = "optional"           # built-in / optional / community
    category: str = ""               # coding / creative / productivity / research
    examples: List[str] = field(default_factory=list)

    # 路径信息
    skill_path: str = ""
    skill_md_path: str = ""

    # 执行器信息
    has_executor: bool = False

    # Schema（对齐 MCP inputSchema 标准）
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None


@dataclass
class SkillResources:
    """
    Skill 完整资源（Activation 阶段产物）

    在 Skill 被选中时按需加载，避免浪费上下文窗口。
    """

    # SKILL.md 正文（注入到系统提示词）
    prose: str = ""

    # 引用文件
    references: Dict[str, str] = field(default_factory=dict)

    # 模板
    templates: Dict[str, str] = field(default_factory=dict)

    # 执行器
    executor: Optional[Any] = None  # execute 函数

    # 原始 SKILL.md 内容
    raw_content: str = ""
