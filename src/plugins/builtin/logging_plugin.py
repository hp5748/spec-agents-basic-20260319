"""
日志插件

记录 Agent Loop 的关键事件。
"""

import logging
from typing import Any, Dict, Optional

from ..base import PluginBase
from ..hooks import HookManager, HookResult

logger = logging.getLogger(__name__)


class LoggingPlugin(PluginBase):
    """日志插件：记录请求、工具调用、响应等关键事件"""

    name = "logging"
    version = "1.0.0"

    def __init__(self, log_level: int = logging.INFO):
        self._log_level = log_level
        self._logger = logging.getLogger("agent.audit")

    def register_hooks(self, hook_manager: HookManager) -> None:
        hook_manager.register("on_request_start", self._on_request_start)
        hook_manager.register("before_tool_execution", self._on_tool_execution)
        hook_manager.register("on_loop_end", self._on_loop_end)
        hook_manager.register("on_error", self._on_error)

    async def _on_request_start(self, **kwargs):
        self._logger.log(self._log_level, f"请求开始: {kwargs.get('user_input', '')[:100]}")

    async def _on_tool_execution(self, **kwargs):
        self._logger.log(self._log_level, f"工具执行: {kwargs.get('tool_name', 'unknown')}")

    async def _on_loop_end(self, **kwargs):
        self._logger.log(self._log_level, f"Loop 结束: {kwargs.get('iteration', 0)} 轮迭代")

    async def _on_error(self, **kwargs):
        self._logger.error(f"错误: {kwargs.get('error', 'unknown')}")
