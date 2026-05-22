"""
核心接口定义

所有组件必须实现的标准接口（协议/ABC）。
遵循业界主流 Agent 框架的设计模式：
- IToolProvider: 工具发现与提供（对齐 MCP tools/list）
- IAgentLoop: Agent 循环模式（ReAct / Plan-Execute / Supervisor）
- IMemory: 记忆存储（会话 / 长期 / 工作记忆）
- IPlugin: 插件生命周期
"""

from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, Dict, List, Optional

from .types import AgentContext


class IToolProvider(ABC):
    """
    工具提供者接口

    任何能发现和提供工具的组件都应实现此接口。
    用于 Skill、MCP、SubAgent 等模块统一注册工具。

    对齐标准：
    - MCP: tools/list, tools/call
    - agentskills.io: progressive disclosure (discovery -> activation)
    """

    @abstractmethod
    async def discover_tools(self) -> List[dict]:
        """
        发现可用工具，返回工具元数据列表。

        Returns:
            List[dict]: 工具定义列表（OpenAI Function Calling 格式）
        """
        ...

    @abstractmethod
    async def refresh_tools(self) -> List[dict]:
        """
        刷新工具列表（用于动态更新场景）。

        Returns:
            List[dict]: 更新后的工具定义列表
        """
        ...


class IAgentLoop(ABC):
    """
    Agent 循环接口

    所有 Agent Loop 模式的标准接口。
    支持 ReAct、Plan-Execute、Supervisor 等模式。

    对齐标准：
    - Claude Code: Context-Thought-Action-Observation
    - LangGraph: StateGraph with tool nodes
    """

    @abstractmethod
    async def run(
        self,
        context: AgentContext,
    ) -> AsyncGenerator[str, None]:
        """
        执行 Agent 循环

        Args:
            context: 执行上下文

        Yields:
            str: 响应片段（流式输出）
        """
        ...

    @abstractmethod
    async def run_sync(
        self,
        context: AgentContext,
    ) -> str:
        """
        同步执行 Agent 循环（收集完整响应）

        Args:
            context: 执行上下文

        Returns:
            str: 完整响应
        """
        ...


class IMemory(ABC):
    """
    记忆接口

    多层记忆系统的标准接口。

    对齐标准：
    - Hermes: 4 层记忆（Working / Session / Long-term / User modeling）
    """

    @abstractmethod
    async def store(self, key: str, value: Any, **kwargs) -> None:
        """存储记忆"""
        ...

    @abstractmethod
    async def recall(self, key: str, **kwargs) -> Optional[Any]:
        """检索记忆"""
        ...

    @abstractmethod
    async def delete(self, key: str) -> bool:
        """删除记忆"""
        ...


class IPlugin(ABC):
    """
    插件接口

    框架扩展点的标准接口。

    对齐标准：
    - OpenClaw: Plugin hooks (before_model_resolve, before_tool_call, etc.)
    - Claude Code: Hooks in settings.json
    """

    name: str
    version: str

    @abstractmethod
    async def on_load(self, context: Optional[Dict[str, Any]] = None) -> None:
        """插件加载"""
        ...

    @abstractmethod
    async def on_unload(self) -> None:
        """插件卸载"""
        ...

    def register_hooks(self, hook_manager: Any) -> None:
        """注册钩子到管理器（可选覆盖）"""
        pass
