"""
MCP 协议层

实现 MCP 规范要求的核心协议交互：
- initialize / initialized 握手
- 能力协商（capabilities negotiation）
- tools/list, tools/call 标准 RPC

对齐 MCP 规范 (modelcontextprotocol.io, 2024-11-05 版本)
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

MCP_PROTOCOL_VERSION = "2024-11-05"


@dataclass
class ClientCapabilities:
    """客户端能力声明"""
    experimental: Dict[str, Any] = field(default_factory=dict)
    roots: Optional[Dict[str, Any]] = None
    sampling: Optional[Dict[str, Any]] = None


@dataclass
class ServerCapabilities:
    """服务器能力（从 initialize 响应解析）"""
    tools: Optional[Dict[str, Any]] = None
    resources: Optional[Dict[str, Any]] = None
    prompts: Optional[Dict[str, Any]] = None
    logging: Optional[Dict[str, Any]] = None
    experimental: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ServerCapabilities":
        return cls(
            tools=data.get("tools"),
            resources=data.get("resources"),
            prompts=data.get("prompts"),
            logging=data.get("logging"),
            experimental=data.get("experimental", {}),
        )

    @property
    def supports_tools(self) -> bool:
        return self.tools is not None

    @property
    def supports_resources(self) -> bool:
        return self.resources is not None

    @property
    def supports_prompts(self) -> bool:
        return self.prompts is not None

    @property
    def supports_tool_list_changed(self) -> bool:
        return bool(self.tools and self.tools.get("listChanged"))


class MCPProtocol:
    """
    MCP 协议处理器

    负责与 MCP 服务器进行标准协议交互。
    """

    def __init__(self, transport):
        self._transport = transport
        self._server_capabilities: Optional[ServerCapabilities] = None
        self._server_info: Optional[Dict[str, str]] = None
        self._initialized = False

    async def initialize(self) -> ServerCapabilities:
        """
        执行 MCP initialize 握手

        流程：
        1. 发送 initialize 请求（含协议版本和客户端能力）
        2. 接收服务器响应（含服务器能力和信息）
        3. 发送 notifications/initialized 通知

        Returns:
            ServerCapabilities: 服务器声明的能力
        """
        if self._initialized:
            return self._server_capabilities

        request_params = {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": self._build_client_capabilities(),
            "clientInfo": {
                "name": "super-agent",
                "version": "2.0.0",
            },
        }

        response = await self._transport.send_request("initialize", request_params)

        result = response.get("result", {})

        # 解析服务器能力
        self._server_capabilities = ServerCapabilities.from_dict(
            result.get("capabilities", {})
        )
        self._server_info = result.get("serverInfo", {})

        logger.info(
            f"MCP 握手成功: {self._server_info.get('name', 'unknown')} "
            f"v{self._server_info.get('version', '?')} "
            f"(protocol: {result.get('protocolVersion', '?')})"
        )

        # 发送 initialized 通知
        await self._transport.send_notification("notifications/initialized")

        self._initialized = True
        return self._server_capabilities

    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        获取服务器的工具列表

        仅在服务器支持 tools 能力时调用。

        Returns:
            List[Dict]: 工具定义列表
        """
        if not self._server_capabilities or not self._server_capabilities.supports_tools:
            logger.warning("服务器不支持 tools 能力")
            return []

        response = await self._transport.send_request("tools/list", {})
        return response.get("result", {}).get("tools", [])

    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        调用服务器工具

        Args:
            tool_name: 工具名称
            arguments: 工具参数

        Returns:
            Dict: 工具执行结果
        """
        response = await self._transport.send_request("tools/call", {
            "name": tool_name,
            "arguments": arguments,
        })

        result = response.get("result", {})
        # 检查是否是错误
        if result.get("isError"):
            return {
                "success": False,
                "error": self._extract_error_content(result),
            }

        return {
            "success": True,
            "data": self._extract_content(result),
        }

    async def list_resources(self) -> List[Dict[str, Any]]:
        """获取服务器的资源列表"""
        if not self._server_capabilities or not self._server_capabilities.supports_resources:
            return []

        response = await self._transport.send_request("resources/list", {})
        return response.get("result", {}).get("resources", [])

    async def list_prompts(self) -> List[Dict[str, Any]]:
        """获取服务器的提示模板列表"""
        if not self._server_capabilities or not self._server_capabilities.supports_prompts:
            return []

        response = await self._transport.send_request("prompts/list", {})
        return response.get("result", {}).get("prompts", [])

    def _build_client_capabilities(self) -> Dict[str, Any]:
        """构建客户端能力声明"""
        caps = ClientCapabilities()
        result = {}
        if caps.experimental:
            result["experimental"] = caps.experimental
        return result

    def _extract_content(self, result: Dict[str, Any]) -> Any:
        """从 tool result 中提取内容"""
        content = result.get("content", [])
        if not content:
            return None

        # 合并文本内容
        texts = []
        for item in content:
            if item.get("type") == "text":
                texts.append(item.get("text", ""))

        if len(texts) == 1:
            return texts[0]
        elif len(texts) > 1:
            return "\n".join(texts)

        return content

    def _extract_error_content(self, result: Dict[str, Any]) -> str:
        """从错误结果中提取错误信息"""
        content = result.get("content", [])
        for item in content:
            if item.get("type") == "text":
                return item.get("text", "Unknown error")
        return "Unknown error"

    @property
    def server_capabilities(self) -> Optional[ServerCapabilities]:
        return self._server_capabilities

    @property
    def is_initialized(self) -> bool:
        return self._initialized
