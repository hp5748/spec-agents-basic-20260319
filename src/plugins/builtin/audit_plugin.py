"""
审计插件

记录所有工具调用的详细审计日志。
"""

import json
import logging
import time
from typing import Any, Dict, List

from ..base import PluginBase
from ..hooks import HookManager

logger = logging.getLogger(__name__)


class AuditPlugin(PluginBase):
    """审计插件：记录工具调用的详细日志"""

    name = "audit"
    version = "1.0.0"

    def __init__(self):
        self._audit_log: List[Dict[str, Any]] = []

    def register_hooks(self, hook_manager: HookManager) -> None:
        hook_manager.register("before_tool_execution", self._before_tool)
        hook_manager.register("on_tool_result", self._after_tool)

    async def _before_tool(self, **kwargs):
        self._current_tool_start = time.time()
        self._current_tool_name = kwargs.get("tool_name", "unknown")

    async def _after_tool(self, **kwargs):
        duration = time.time() - getattr(self, "_current_tool_start", time.time())
        entry = {
            "tool": getattr(self, "_current_tool_name", "unknown"),
            "duration_ms": round(duration * 1000, 2),
            "success": kwargs.get("success", False),
        }
        self._audit_log.append(entry)
        logger.debug(f"Audit: {json.dumps(entry)}")

    def get_audit_log(self) -> List[Dict[str, Any]]:
        return self._audit_log.copy()
