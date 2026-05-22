"""
Agent Loop 基类

定义所有 Agent Loop 模式的标准抽象。
使用模板方法模式，子类只需覆盖特定的步骤。

对齐标准：
- Claude Code: Context-Thought-Action-Observation 循环
- LangGraph: StateGraph with tool nodes
- ReAct: Reason-Act-Observe
"""

import json
import logging
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, Dict, List, Optional

from ..core.interfaces import IAgentLoop
from ..core.types import AgentContext

logger = logging.getLogger(__name__)


class BaseAgentLoop(IAgentLoop, ABC):
    """
    Agent Loop 抽象基类

    模板方法模式：
        run() -> [
            _build_messages()
            -> _build_tools_schema()
            -> loop:
                _call_llm_stream()
                -> _handle_tool_calls() or _handle_final_response()
            -> _finalize()
        ]
    """

    def __init__(self, max_iterations: int = 10):
        self._max_iterations = max_iterations

    async def run(self, context: AgentContext) -> AsyncGenerator[str, None]:
        """
        执行 Agent 循环（流式）

        这是模板方法，定义了整体流程骨架。
        子类通过覆盖 _build_messages / _should_continue 等方法来定制行为。
        """
        messages = await self._build_messages(context)
        tools = self._build_tools_schema(context)

        iteration = 0
        final_content = ""

        while iteration < self._max_iterations:
            collected_content, collected_tool_calls, tool_call_order = (
                await self._call_llm_stream(context, messages, tools)
            )

            if collected_tool_calls:
                # 有工具调用：执行并继续循环
                tool_calls_list = self._format_tool_calls(
                    collected_tool_calls, tool_call_order, collected_content
                )
                messages.append({
                    "role": "assistant",
                    "content": collected_content or "",
                    "tool_calls": tool_calls_list,
                })

                # 流式输出收集到的文本内容
                if collected_content:
                    yield collected_content

                # 执行工具调用
                for tc_data in tool_calls_list:
                    async for chunk in self._execute_single_tool(
                        context, tc_data, messages
                    ):
                        yield chunk

                iteration += 1

                if not self._should_continue(context, iteration):
                    break
            else:
                # 无工具调用：最终响应
                final_content = collected_content
                yield collected_content
                break

        # 安全退出
        if iteration >= self._max_iterations:
            warning = "\n\n[已达到最大迭代次数，停止工具调用]"
            yield warning
            final_content += warning

        # 收尾
        async for chunk in self._finalize(context, user_input=context.user_input, final_content=final_content):
            yield chunk

    async def run_sync(self, context: AgentContext) -> str:
        """同步执行 Agent 循环"""
        result = []
        async for chunk in self.run(context):
            result.append(chunk)
        return "".join(result)

    # =========================================================================
    # 模板方法（可覆盖）
    # =========================================================================

    async def _build_messages(self, context: AgentContext) -> List[Dict[str, Any]]:
        """构建消息列表。子类可覆盖以定制消息格式。"""
        from .system_prompt import build_system_prompt

        messages: List[Dict[str, Any]] = []

        # 系统提示词
        if context.tool_registry:
            system_prompt = build_system_prompt(context.tool_registry)
        else:
            system_prompt = "你是一个智能助手。"
        messages.append({"role": "system", "content": system_prompt})

        # 对话历史
        if context.include_history and context.memory:
            history = await context.memory.get_messages(context.session_id)
            for msg in history:
                if "role" in msg and "content" in msg:
                    messages.append({"role": msg["role"], "content": msg["content"]})

        # 当前用户输入
        messages.append({"role": "user", "content": context.user_input})
        return messages

    def _build_tools_schema(self, context: AgentContext) -> Optional[List[dict]]:
        """构建工具 schema"""
        if not context.tool_registry:
            return None
        schema = context.tool_registry.to_openapi_schema()
        return schema.get("tools", []) if schema else None

    async def _call_llm_stream(
        self,
        context: AgentContext,
        messages: List[Dict[str, Any]],
        tools: Optional[List[dict]],
    ) -> tuple:
        """
        调用 LLM 流式接口，收集文本和 tool_calls。

        Returns:
            (collected_content, collected_tool_calls, tool_call_order)
        """
        if not context.llm_client:
            return ("LLM 客户端未初始化", {}, [])

        collected_content = ""
        collected_tool_calls = {}
        tool_call_order = []

        request_params = {
            "model": context.llm_client.config.model,
            "messages": messages,
            "temperature": context.llm_client.config.temperature,
            "max_tokens": context.llm_client.config.max_tokens,
            "stream": True,
        }
        if tools:
            request_params["tools"] = tools

        raw_stream = await context.llm_client._client.chat.completions.create(
            **request_params
        )

        async for chunk in raw_stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta

            if delta.content:
                collected_content += delta.content

            if delta.tool_calls:
                for tc_delta in delta.tool_calls:
                    tc_id = tc_delta.id
                    tc_index = getattr(tc_delta, "index", 0) or 0

                    if tc_index not in collected_tool_calls:
                        collected_tool_calls[tc_index] = {
                            "id": "",
                            "name": "",
                            "arguments": "",
                        }
                        tool_call_order.append(tc_index)

                    entry = collected_tool_calls[tc_index]
                    if tc_id:
                        entry["id"] = tc_id
                    if hasattr(tc_delta, "function") and tc_delta.function:
                        if tc_delta.function.name:
                            entry["name"] += tc_delta.function.name
                        if tc_delta.function.arguments:
                            entry["arguments"] += tc_delta.function.arguments

        return (collected_content, collected_tool_calls, tool_call_order)

    def _format_tool_calls(
        self,
        collected_tool_calls: dict,
        tool_call_order: list,
        collected_content: str,
    ) -> List[dict]:
        """将收集的 tool_calls 格式化为 OpenAI 标准格式"""
        tool_calls_list = []
        for idx in tool_call_order:
            tc = collected_tool_calls[idx]
            tool_calls_list.append({
                "id": tc["id"],
                "type": "function",
                "function": {
                    "name": tc["name"],
                    "arguments": tc["arguments"],
                },
            })
        return tool_calls_list

    async def _execute_single_tool(
        self,
        context: AgentContext,
        tc_data: dict,
        messages: List[Dict[str, Any]],
    ) -> AsyncGenerator[str, None]:
        """执行单个工具调用并追加结果到 messages"""
        tool_name = tc_data["function"]["name"]
        yield f"\n> 调用工具: {tool_name}\n"

        try:
            arguments = json.loads(tc_data["function"]["arguments"])
            logger.info(f"工具调用: {tool_name}({arguments})")

            # 通过 ToolRegistry 直接执行
            result = None
            if context.tool_registry:
                tool = context.tool_registry.get(tool_name)
                if tool:
                    result = await tool.execute(**arguments)

            if result:
                result_data = {
                    "success": result.success,
                    "data": result.data,
                    "error": result.error,
                }
            else:
                result_data = {"success": False, "error": f"工具未注册: {tool_name}"}

            result_content = json.dumps(result_data, ensure_ascii=False)
            messages.append({
                "role": "tool",
                "tool_call_id": tc_data["id"],
                "content": result_content,
            })

            if result and result.success:
                data_str = str(result.data)
                summary = data_str[:200] + "..." if len(data_str) > 200 else data_str
                yield f"> 工具结果: {summary}\n\n"
            else:
                error = result.error if result else "未知错误"
                yield f"> 工具调用失败: {error}\n\n"

        except Exception as e:
            logger.error(f"工具调用失败 {tool_name}: {e}")
            error_content = json.dumps(
                {"success": False, "error": str(e)},
                ensure_ascii=False,
            )
            messages.append({
                "role": "tool",
                "tool_call_id": tc_data["id"],
                "content": error_content,
            })
            yield f"> 工具调用异常: {e}\n\n"

    def _should_continue(self, context: AgentContext, iteration: int) -> bool:
        """判断是否继续循环"""
        return iteration < self._max_iterations

    async def _finalize(
        self,
        context: AgentContext,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        """收尾工作（追加签名、保存记忆等）。子类可覆盖。"""
        # 保存记忆
        user_input = kwargs.get("user_input", "")
        final_content = kwargs.get("final_content", "")

        if context.memory:
            await context.memory.add_message(
                session_id=context.session_id,
                role="user",
                content=user_input,
            )
            await context.memory.add_message(
                session_id=context.session_id,
                role="assistant",
                content=final_content,
            )
            await context.memory.check_and_summarize(context.session_id)

        return
        yield  # 使其成为空异步生成器
