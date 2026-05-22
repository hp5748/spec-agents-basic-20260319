"""
依赖注入

提供 FastAPI 依赖注入组件。
使用 Runtime 容器替代全局单例。
"""

import logging
from typing import Optional

from ..core.runtime import Runtime
from ..llm_client import LLMClient, LLMConfig
from ..agent.stream_agent import StreamAgent

logger = logging.getLogger(__name__)

# Runtime 单例（在 lifespan 中创建）
_runtime: Optional[Runtime] = None


def set_runtime(runtime: Runtime) -> None:
    """设置 Runtime 实例（在 lifespan 启动时调用）"""
    global _runtime
    _runtime = runtime


def get_runtime() -> Runtime:
    """获取 Runtime 实例"""
    if _runtime is None:
        raise RuntimeError("Runtime 未初始化，请先启动应用")
    return _runtime


def get_llm_client() -> LLMClient:
    """获取 LLM 客户端"""
    runtime = get_runtime()
    if not runtime.llm_client:
        raise RuntimeError("LLM 客户端未初始化")
    return runtime.llm_client


def get_tool_registry():
    """获取工具注册表"""
    return get_runtime().tool_registry


def get_memory():
    """获取记忆管理器"""
    return get_runtime().memory


# StreamAgent 缓存（按 session_id）
_agent_cache: dict = {}


def get_stream_agent(session_id: str) -> StreamAgent:
    """获取 StreamAgent（按会话缓存）"""
    runtime = get_runtime()
    if session_id not in _agent_cache:
        _agent_cache[session_id] = StreamAgent(
            session_id=session_id,
            llm_client=runtime.llm_client,
            memory=runtime.memory,
            tool_registry=runtime.tool_registry,
        )
    return _agent_cache[session_id]


def get_session_id(session_id: Optional[str] = None) -> str:
    """获取或创建会话 ID"""
    if session_id:
        return session_id
    import uuid
    return str(uuid.uuid4())
