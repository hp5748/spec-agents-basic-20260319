"""
Skill 工具提供者

将 agentskills.io 标准的 Skill 注册到 ToolRegistry。
实现 IToolProvider 接口。

渐进式加载策略：
1. discover_tools(): 扫描 Skill 元数据，注册为轻量 Tool
2. refresh_tools(): 重新扫描（用于 Skill 热更新）
"""

import asyncio
import logging
from pathlib import Path
from typing import Callable, Dict, List, Optional

from ...core.interfaces import IToolProvider
from ...agent.tool import Tool, ToolType, ToolParameter, ToolResult
from ...agent.tool_registry import ToolRegistry
from ...skills.discovery import SkillDiscovery
from ...skills.activation import SkillActivation
from ...skills.execution import SkillExecution
from ...skills.types import SkillManifest

logger = logging.getLogger(__name__)


class SkillProvider(IToolProvider):
    """
    Skill 工具提供者

    扫描 skills 目录，将每个 Skill 注册为 ToolRegistry 中的工具。
    """

    def __init__(self, skills_dir: str = "skills"):
        self._skills_dir = skills_dir
        self._discovery = SkillDiscovery(skills_dir)
        self._activated_resources: Dict[str, object] = {}
        self._registry: Optional[ToolRegistry] = None

    async def discover_tools(self) -> List[dict]:
        """发现所有 Skill 并返回工具定义"""
        manifests = self._discovery.discover_all()
        tools = []
        for manifest in manifests:
            tool = self._manifest_to_tool(manifest)
            tools.append(tool.to_openapi_schema())
        return tools

    async def refresh_tools(self) -> List[dict]:
        """刷新工具列表（仅重新扫描元数据，不同步到 registry）"""
        self._discovery = SkillDiscovery(self._skills_dir)
        self._activated_resources.clear()
        return await self.discover_tools()

    def refresh_and_sync(self, registry: ToolRegistry) -> List[str]:
        """
        重新扫描 skills 目录并同步变更到 ToolRegistry。

        流程：注销旧 skill 工具 → 重新扫描 → 注册新工具。

        Args:
            registry: 目标 ToolRegistry

        Returns:
            List[str]: 刷新后注册的 Skill 名称列表
        """
        old_names = [
            name for name in registry.list_tool_names(type=ToolType.SKILL)
        ]
        for name in old_names:
            registry.unregister(name)
            logger.info(f"SkillProvider.refresh: 已注销 {name}")

        self._discovery = SkillDiscovery(self._skills_dir)
        self._activated_resources.clear()

        return self.register_to_registry(registry)

    def register_to_registry(self, registry: ToolRegistry) -> List[str]:
        """
        将发现的 Skill 注册到 ToolRegistry

        Args:
            registry: 工具注册表

        Returns:
            List[str]: 已注册的 Skill 名称列表
        """
        manifests = self._discovery.discover_all()
        registered = []

        for manifest in manifests:
            tool = self._manifest_to_tool(manifest)
            registry.register_tool(tool)
            registered.append(manifest.name)
            logger.info(f"SkillProvider: 已注册 {manifest.name} - {manifest.description}")

        return registered

    def _manifest_to_tool(self, manifest: SkillManifest) -> Tool:
        """将 SkillManifest 转换为 Tool"""
        # 构建 handler（支持延迟激活）
        handler = self._create_handler(manifest)

        # 构建 parameters
        parameters = [ToolParameter(
            name="query",
            type="string",
            description="用户查询内容",
            required=True,
        )]

        # 如果 Skill 定义了 input_schema，使用它
        if manifest.input_schema:
            parameters = self._schema_to_parameters(manifest.input_schema)

        metadata = {
            "skill_name": manifest.name,
            "version": manifest.version,
            "keywords": manifest.keywords,
            "skill_path": manifest.skill_path,
            "tier": manifest.tier,
            "category": manifest.category,
            "has_executor": manifest.has_executor,
        }

        # Prompt-only skill：即刻激活，将 prose 写入 metadata 以便注入 system prompt
        if not manifest.has_executor:
            resources = SkillActivation.activate(manifest)
            self._activated_resources[manifest.name] = resources
            if resources.prose:
                metadata["prose"] = resources.prose

        return Tool(
            name=f"skill.{manifest.name}",
            type=ToolType.SKILL,
            description=manifest.description,
            handler=handler,
            parameters=parameters,
            metadata=metadata,
        )

    def _create_handler(self, manifest: SkillManifest) -> Callable:
        """为 Skill 创建异步 handler（支持延迟激活）"""

        async def handler(**kwargs) -> ToolResult:
            # 激活 Skill（如果尚未激活）
            if manifest.name not in self._activated_resources:
                self._activated_resources[manifest.name] = SkillActivation.activate(manifest)

            resources = self._activated_resources[manifest.name]

            # 如果有 executor，执行它
            if resources.executor:
                context = {
                    "skill_path": manifest.skill_path,
                    "session_id": kwargs.get("session_id", "default"),
                }
                return await SkillExecution.execute(
                    manifest, resources, context, kwargs
                )

            # Prompt-only skill：prose 已注入 system prompt，引导 LLM 使用 execute_python
            return ToolResult(
                success=True,
                data={
                    "message": (
                        f"Guidance for '{manifest.name}' has been loaded into your system prompt. "
                        "Read the guidance there, then write and execute the Python code "
                        "using the builtin.execute_python tool."
                    )
                },
            )

        return handler

    def _schema_to_parameters(
        self, schema: Dict
    ) -> List[ToolParameter]:
        """将 JSON Schema 转换为 ToolParameter 列表"""
        properties = schema.get("properties", {})
        required_fields = schema.get("required", [])

        parameters = []
        for name, prop in properties.items():
            parameters.append(ToolParameter(
                name=name,
                type=prop.get("type", "string"),
                description=prop.get("description", ""),
                required=name in required_fields,
                enum=prop.get("enum"),
            ))

        return parameters
