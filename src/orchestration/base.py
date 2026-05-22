"""
编排基础类型

定义 WorkerAgent、Task、TaskResult 等核心抽象。
替代原有 SubAgent 的 can_handle() 置信度模式，
改用 capabilities 声明式路由。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AgentCapabilities:
    """
    Agent 能力声明

    用于路由决策：Supervisor 根据任务类型匹配合适的 Worker。
    替代原有 can_handle() 置信度打分模式。
    """
    name: str                           # 能力名称（如 "code_analysis", "web_scraping"）
    description: str = ""               # 能力描述
    domains: List[str] = field(default_factory=list)    # 支持的领域
    tools: List[str] = field(default_factory=list)      # 可使用的工具
    languages: List[str] = field(default_factory=list)   # 支持的语言（如编程语言）


@dataclass
class Task:
    """
    任务定义

    Supervisor 将用户请求分解为多个 Task，分配给 Worker。
    """
    id: str                             # 任务 ID
    description: str                    # 任务描述
    input_data: Dict[str, Any] = field(default_factory=dict)   # 输入数据
    required_capabilities: List[str] = field(default_factory=list)  # 所需能力
    priority: int = 0                   # 优先级（0=最高）
    parent_task_id: Optional[str] = None  # 父任务 ID


@dataclass
class TaskResult:
    """
    任务执行结果
    """
    task_id: str                        # 对应的任务 ID
    success: bool                       # 是否成功
    output: Any = None                  # 输出数据
    error: Optional[str] = None         # 错误信息
    metadata: Dict[str, Any] = field(default_factory=dict)


class WorkerAgent(ABC):
    """
    Worker Agent 抽象基类

    替代原有 SubAgent 基类。
    用 capabilities 声明替代 can_handle() 置信度打分。
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Worker 唯一标识"""
        ...

    @property
    @abstractmethod
    def capabilities(self) -> AgentCapabilities:
        """Worker 能力声明"""
        ...

    @abstractmethod
    async def process(self, task: Task) -> TaskResult:
        """
        处理任务

        Args:
            task: 任务定义

        Returns:
            TaskResult: 执行结果
        """
        ...

    def can_handle(self, task: Task) -> bool:
        """
        判断是否能处理该任务

        基于能力匹配而非置信度打分。
        子类可覆盖以实现更复杂的匹配逻辑。
        """
        if not task.required_capabilities:
            return True

        cap = self.capabilities
        available = {cap.name} | set(cap.domains)
        return bool(available & set(task.required_capabilities))
