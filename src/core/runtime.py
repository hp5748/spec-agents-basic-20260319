"""
Runtime 容器

应用运行时容器，持有所有核心组件实例。
在 FastAPI lifespan 中创建一次，通过 DI 注入到各组件。
"""

import logging
from typing import List, Optional, TYPE_CHECKING

from ..agent.tool_registry import ToolRegistry
from ..llm_client import LLMClient, LLMConfig
from ..memory.conversation import ConversationMemory

if TYPE_CHECKING:
    from ..tools.providers.skill_provider import SkillProvider

logger = logging.getLogger(__name__)


class Runtime:
    """
    应用运行时容器

    持有 tool_registry, llm_client, memory 等核心组件。
    在 FastAPI lifespan 中创建，通过依赖注入使用。

    工具注册由 IToolProvider 实现（SkillProvider, MCPProvider）
    在 lifespan 中调用 provider.register_to_registry() 完成。
    """

    def __init__(self):
        self.tool_registry: ToolRegistry = ToolRegistry()
        self.llm_client: Optional[LLMClient] = None
        self.memory: Optional[ConversationMemory] = None
        self._skill_provider: Optional["SkillProvider"] = None
        self._initialized = False

    async def initialize(self) -> None:
        """初始化所有核心组件"""
        if self._initialized:
            return

        logger.info("Runtime: 正在初始化核心组件...")

        # LLM 客户端
        llm_config = LLMConfig.from_env()
        if llm_config.api_key:
            self.llm_client = LLMClient(llm_config)
            logger.info(f"Runtime: LLM 客户端就绪 ({llm_config.model})")

        # 记忆管理器
        self.memory = ConversationMemory()
        await self.memory.initialize()
        logger.info("Runtime: 记忆管理器就绪")

        self._initialized = True
        logger.info("Runtime: 初始化完成")

    def register_skill_provider(self, provider: "SkillProvider") -> List[str]:
        """注册 SkillProvider 并将 skills 注册到 tool_registry"""
        self._skill_provider = provider
        return provider.register_to_registry(self.tool_registry)

    def refresh_skills(self) -> List[str]:
        """
        热刷新 skills：重新扫描 skills 目录并同步到 tool_registry。

        Returns:
            List[str]: 刷新后注册的 Skill 名称列表
        """
        if self._skill_provider is None:
            logger.warning("Runtime.refresh_skills: 未注册 SkillProvider")
            return []
        registered = self._skill_provider.refresh_and_sync(self.tool_registry)
        logger.info(f"Runtime.refresh_skills: 已刷新 {len(registered)} 个 Skills")
        return registered

    async def shutdown(self) -> None:
        """关闭所有组件"""
        logger.info("Runtime: 正在关闭...")

        if self.memory:
            await self.memory.cleanup()

        self._initialized = False
        logger.info("Runtime: 已关闭")

    @property
    def is_initialized(self) -> bool:
        return self._initialized
