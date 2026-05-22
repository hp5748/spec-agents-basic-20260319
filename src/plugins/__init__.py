"""
插件系统

提供完整的生命周期钩子和插件管理。
"""

from .hooks import HookManager, HookResult
from .base import PluginBase
from .manager import PluginManager

__all__ = [
    "HookManager",
    "HookResult",
    "PluginBase",
    "PluginManager",
]
