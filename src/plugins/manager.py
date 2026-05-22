"""
Plugin 管理器

管理插件的生命周期：加载、注册钩子、卸载。
"""

import logging
from typing import Dict, List, Optional, Type

from .base import PluginBase
from .hooks import HookManager

logger = logging.getLogger(__name__)


class PluginManager:
    """
    插件管理器

    管理：
    - 插件加载/卸载
    - 钩子注册
    - 插件生命周期
    """

    def __init__(self, hook_manager: Optional[HookManager] = None):
        self._hook_manager = hook_manager or HookManager()
        self._plugins: Dict[str, PluginBase] = {}

    @property
    def hooks(self) -> HookManager:
        return self._hook_manager

    async def load_plugin(
        self,
        plugin: PluginBase,
        context: Optional[Dict] = None,
    ) -> bool:
        """加载一个插件"""
        if plugin.name in self._plugins:
            logger.warning(f"插件 {plugin.name} 已加载，跳过")
            return False

        try:
            await plugin.on_load(context)
            plugin.register_hooks(self._hook_manager)

            self._plugins[plugin.name] = plugin
            logger.info(f"PluginManager: 已加载插件 {plugin.name} v{plugin.version}")

            await self._hook_manager.fire("on_plugin_load", plugin_name=plugin.name)
            return True

        except Exception as e:
            logger.error(f"加载插件 {plugin.name} 失败: {e}")
            return False

    async def unload_plugin(self, name: str) -> bool:
        """卸载一个插件"""
        plugin = self._plugins.get(name)
        if not plugin:
            return False

        try:
            await plugin.on_unload()
            del self._plugins[name]

            await self._hook_manager.fire("on_plugin_unload", plugin_name=name)
            logger.info(f"PluginManager: 已卸载插件 {name}")
            return True

        except Exception as e:
            logger.error(f"卸载插件 {name} 失败: {e}")
            return False

    async def unload_all(self) -> None:
        """卸载所有插件"""
        for name in list(self._plugins.keys()):
            await self.unload_plugin(name)

    def list_plugins(self) -> List[Dict[str, str]]:
        """列出所有已加载插件"""
        return [
            {"name": p.name, "version": p.version}
            for p in self._plugins.values()
        ]

    def get_plugin(self, name: str) -> Optional[PluginBase]:
        """获取插件"""
        return self._plugins.get(name)
