"""
增强版 Hook 系统

在原有 HookManager 基础上升级：
- 支持返回值（HookResult）
- 支持短路（short_circuit=True 阻止后续执行）
- 15+ 个标准钩子点

对齐标准：
- OpenClaw: 15+ plugin hook points
- Claude Code: settings hooks
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class HookResult:
    """
    Hook 执行结果

    支持返回值和短路：
    - continue_execution=True: 继续执行后续 Hook
    - short_circuit=True: 中断后续 Hook 和原始操作
    - modified_data: 修改后的数据（用于修改参数/结果）
    """
    continue_execution: bool = True
    short_circuit: bool = False
    modified_data: Optional[Any] = None
    message: str = ""


# 标准 Hook 事件名称（对齐 OpenClaw）
HOOK_EVENTS = {
    # 请求生命周期
    "on_request_start": "请求处理开始",
    "on_system_prompt_built": "系统提示词构建完成",
    "before_llm_call": "LLM API 调用前",
    "after_llm_call": "LLM API 调用后",
    "before_tool_execution": "工具执行前",
    "on_tool_result": "工具返回结果后",
    "after_tool_execution": "一轮工具执行后",
    "on_iteration_end": "Agent Loop 迭代结束",
    "on_loop_end": "Agent Loop 结束",
    # 记忆
    "on_memory_save": "保存记忆前",
    # 响应
    "on_response": "发送响应前",
    # 错误
    "on_error": "发生错误时",
    # Skill 生命周期
    "on_skill_activate": "Skill 激活时",
    # MCP 生命周期
    "on_mcp_connect": "MCP 服务器连接时",
    "on_mcp_disconnect": "MCP 服务器断开时",
    # 插件生命周期
    "on_plugin_load": "插件加载时",
    "on_plugin_unload": "插件卸载时",
}


class HookManager:
    """
    Hook 管理器

    支持：
    - 注册/注销 Hook 回调
    - 触发 Hook 事件
    - 返回值和短路控制
    """

    def __init__(self):
        self._hooks: Dict[str, List[Callable]] = {}

    def register(self, event: str, callback: Callable) -> None:
        """注册 Hook 回调"""
        if event not in self._hooks:
            self._hooks[event] = []
        self._hooks[event].append(callback)
        logger.debug(f"Hook 注册: {event} -> {callback.__name__}")

    def on(self, event: str) -> Callable:
        """装饰器方式注册 Hook"""
        def decorator(func: Callable) -> Callable:
            self.register(event, func)
            return func
        return decorator

    async def fire(self, event: str, **kwargs: Any) -> HookResult:
        """
        触发 Hook 事件

        按注册顺序执行所有回调。
        如果某个回调返回 HookResult 且 short_circuit=True，
        则立即停止后续回调并返回该结果。

        Args:
            event: 事件名称
            **kwargs: 传递给回调的参数

        Returns:
            HookResult: 聚合结果
        """
        callbacks = self._hooks.get(event, [])
        last_result = HookResult()

        for callback in callbacks:
            try:
                result = await callback(**kwargs) if _is_async(callback) else callback(**kwargs)

                if result is None:
                    continue

                if isinstance(result, HookResult):
                    last_result = result
                    if result.short_circuit:
                        logger.info(f"Hook [{event}] 短路: {result.message}")
                        return result
                elif isinstance(result, dict):
                    last_result = HookResult(
                        modified_data=result.get("data"),
                        short_circuit=result.get("short_circuit", False),
                    )
                    if last_result.short_circuit:
                        return last_result

            except Exception as e:
                logger.warning(f"Hook [{event}] {callback.__name__} 执行失败: {e}")

        return last_result

    def unregister(self, event: str, callback: Callable) -> bool:
        """注销指定 Hook"""
        callbacks = self._hooks.get(event, [])
        if callback in callbacks:
            callbacks.remove(callback)
            return True
        return False

    def clear(self, event: Optional[str] = None) -> None:
        """清除 Hook"""
        if event:
            self._hooks.pop(event, None)
        else:
            self._hooks.clear()

    def list_hooks(self) -> Dict[str, int]:
        """列出已注册的 Hook"""
        return {event: len(callbacks) for event, callbacks in self._hooks.items()}

    def get_supported_events(self) -> Dict[str, str]:
        """获取所有支持的 Hook 事件"""
        return HOOK_EVENTS.copy()


def _is_async(func: Callable) -> bool:
    """判断函数是否是异步函数"""
    import asyncio
    return asyncio.iscoroutinefunction(func)
