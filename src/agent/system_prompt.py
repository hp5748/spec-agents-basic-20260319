"""
系统提示词构建器

从 StreamAgent 中提取，负责构建注入了 Skill 上下文的系统提示词。
支持渐进式加载：仅注入已激活 Skill 的完整指令。
"""

import logging
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from .tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


def build_system_prompt(tool_registry: "ToolRegistry") -> str:
    """
    构建系统提示词

    包含：
    1. 基础角色定义
    2. Skill 上下文（已注册 Skill 的 prose）

    Args:
        tool_registry: 工具注册表

    Returns:
        str: 完整系统提示词
    """
    prompt_parts = [
        "你是一个智能助手，可以使用工具来完成任务。",
        "请根据用户的需求，选择合适的工具进行操作。",
        "如果需要多步操作，请逐步调用工具完成。\n",
    ]

    # 注入 Skill 上下文
    skill_tools = tool_registry.list_tools(enabled_only=True)
    skill_contexts = []
    for tool in skill_tools:
        metadata = getattr(tool, "metadata", None) or {}
        prose = metadata.get("prose", "")
        if prose:
            skill_contexts.append({
                "name": tool.name,
                "description": tool.description,
                "prose": prose,
            })

    if skill_contexts:
        prompt_parts.append("## 可用技能指南\n")
        for ctx in skill_contexts:
            prompt_parts.append(f"### {ctx['name']}\n")
            prompt_parts.append(f"{ctx['prose']}\n\n")

    return "".join(prompt_parts)
