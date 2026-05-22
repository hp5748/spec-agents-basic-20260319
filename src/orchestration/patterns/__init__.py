"""
编排模式包

提供三种编排模式：
- Sequential: 顺序管道
- Parallel: 并行扇出/扇入
- Supervisor: LLM 驱动的任务分解和委派
"""

from .supervisor import SupervisorAgent

__all__ = ["SupervisorAgent"]
