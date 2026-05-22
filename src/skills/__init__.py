"""
Skills 模块

实现 agentskills.io 开放标准的 Skill 系统。
支持渐进式加载（Progressive Disclosure）：
  Discovery -> Activation -> Execution
"""

from .types import SkillManifest, SkillResources, SkillState
from .discovery import SkillDiscovery
from .activation import SkillActivation

__all__ = [
    "SkillManifest",
    "SkillResources",
    "SkillState",
    "SkillDiscovery",
    "SkillActivation",
]
