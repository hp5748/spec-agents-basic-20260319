"""
MCP 工具提供者

将 MCP 服务器发现的工具注册到 ToolRegistry。
实现 IToolProvider 接口。

对齐 MCP 规范：
- initialize 握手
- tools/list 发现
- tools/call 执行
"""

import logging
from typing import Any, Dict, List, Optional

from ...core.interfaces import IToolProvider
from ...agent.tool import Tool, ToolType, ToolParameter, ToolResult
from ...agent.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


class MCPProvider(IToolProvider):
    """
    MCP 工具提供者

    连接 MCP 服务器，发现工具，并注册到 ToolRegistry。
    """

    def __init__(self, mcp_client=None):
        self._client = mcp_client
        self._discovered_tools: Dict[str, dict] = {}

    async def discover_tools(self) -> List[dict]:
        """发现所有 MCP 服务器的工具"""
        if not self._client:
            return []

        all_tools = await self._client.list_all_tools()
        tool_schemas = []

        for server_name, tools in all_tools.items():
            for tool_def in tools:
                tool_name = tool_def.get("name", "")
                full_name = f"mcp.{server_name}.{tool_name}"

                self._discovered_tools[full_name] = {
                    "server_name": server_name,
                    "tool_name": tool_name,
                    "definition": tool_def,
                }

                tool_schemas.append({
                    "type": "function",
                    "function": {
                        "name": full_name,
                        "description": tool_def.get("description", ""),
                        "parameters": tool_def.get("inputSchema", {
                            "type": "object",
                            "properties": {},
                        }),
                    },
                })

        logger.info(f"MCPProvider: 发现 {len(tool_schemas)} 个 MCP 工具")
        return tool_schemas

    async def refresh_tools(self) -> List[dict]:
        """刷新 MCP 工具列表"""
        self._discovered_tools.clear()
        return await self.discover_tools()

    def register_to_registry(self, registry: ToolRegistry) -> List[str]:
        """
        将 MCP 工具注册到 ToolRegistry

        Args:
            registry: 工具注册表

        Returns:
            List[str]: 已注册的工具名称列表
        """
        registered = []

        for full_name, tool_info in self._discovered_tools.items():
            server_name = tool_info["server_name"]
            tool_name = tool_info["tool_name"]
            tool_def = tool_info["definition"]

            # 构建参数
            input_schema = tool_def.get("inputSchema", {})
            parameters = self._schema_to_parameters(input_schema)

            # 创建 handler
            handler = self._create_handler(server_name, tool_name)

            tool = Tool(
                name=full_name,
                type=ToolType.MCP,
                description=tool_def.get("description", ""),
                handler=handler,
                parameters=parameters,
                metadata={
                    "server_name": server_name,
                    "tool_name": tool_name,
                },
            )

            registry.register_tool(tool)
            registered.append(full_name)
            logger.info(f"MCPProvider: 已注册 {full_name}")

        return registered

    def _create_handler(self, server_name: str, tool_name: str):
        """为 MCP 工具创建异步 handler"""

        async def handler(**kwargs) -> ToolResult:
            if not self._client:
                return ToolResult(success=False, error="MCP 客户端未初始化")

            # 过滤掉 session_id 等非业务参数
            arguments = {
                k: v for k, v in kwargs.items()
                if k not in ("session_id", "context")
            }

            result = await self._client.call_tool(server_name, tool_name, arguments)

            return ToolResult(
                success=result.get("success", False),
                data=result.get("data"),
                error=result.get("error"),
            )

        return handler

    def _schema_to_parameters(
        self, schema: Dict[str, Any]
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
