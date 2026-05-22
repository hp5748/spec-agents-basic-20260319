"""
多 Agent 编排模块

实现 Supervisor 模式的多 Agent 编排。
"""

from .base import WorkerAgent, AgentCapabilities, Task, TaskResult

__all__ = [
    "WorkerAgent",
    "AgentCapabilities",
    "Task",
    "TaskResult",
]
