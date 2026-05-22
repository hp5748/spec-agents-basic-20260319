"""
核心类型定义

统一的类型系统，供所有模块共享。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AgentContext:
    """
    Agent 执行上下文

    每次请求创建一个，携带所有必要信息。
    替代之前散落在各处的参数传递。
    """

    session_id: str
    user_input: str
    include_history: bool = True

    # 组件引用（由 Runtime 注入）
    tool_registry: Optional[Any] = None
    memory: Optional[Any] = None
    llm_client: Optional[Any] = None
    hooks: Optional[Any] = None

    # 运行时状态
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Agent Loop 配置
    max_iterations: int = 10
