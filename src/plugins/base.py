"""
Plugin 基类

所有插件必须继承此基类。
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from .hooks import HookManager


class PluginBase(ABC):
    """
    插件抽象基类

    子类必须实现：
    - name: 插件名称
    - version: 插件版本
    - on_load: 加载时执行
    - on_unload: 卸载时执行

    可选覆盖：
    - register_hooks: 注册钩子
    """

    name: str = ""
    version: str = "1.0.0"

    async def on_load(self, context: Optional[Dict[str, Any]] = None) -> None:
        """插件加载"""
        pass

    async def on_unload(self) -> None:
        """插件卸载"""
        pass

    def register_hooks(self, hook_manager: HookManager) -> None:
        """注册钩子到管理器"""
        pass
