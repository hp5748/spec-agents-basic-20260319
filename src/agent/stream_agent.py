"""
流式 Agent (Agentic 架构)

基于 Function Calling 的智能体，让 LLM 自主决策工具调用。
支持多轮迭代工具调用（Agent Loop）。

核心流程：
  用户输入 → 构建 messages + system prompt → LLM 决策
    ↓
  while has_tool_calls:
    执行工具 → 追加结果到 messages → 再次请求 LLM → 继续循环
    ↓
  无 tool_calls → 输出最终响应

工具执行路径：
  LLM → tool_registry.get(name) → tool.execute(params) → ToolResult
"""

import json
import logging
from typing import AsyncGenerator, List, Dict, Optional, Any

from ..llm_client import LLMClient, LLMConfig
from ..memory.conversation import ConversationMemory
from ..memory.shared_state import SharedState, ToolResult as SharedToolResult
from ..agent.tool_registry import ToolRegistry
from ..agent.chain_tracker import ChainTracker
from ..agent.hooks import HookManager


logger = logging.getLogger(__name__)

DEFAULT_MAX_ITERATIONS = 10


class StreamAgent:
    """
    流式 Agent（Agentic 版本）

    所有工具通过 ToolRegistry 直接执行。
    工具注册由 IToolProvider（SkillProvider, MCPProvider）完成。
    """

    def __init__(
        self,
        session_id: str,
        llm_client: Optional[LLMClient] = None,
        memory: Optional[ConversationMemory] = None,
        tool_registry: Optional[ToolRegistry] = None,
        project_root: str = ".",
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
    ):
        self.session_id = session_id
        self._project_root = project_root
        self._max_iterations = max_iterations

        self._llm_client = llm_client or self._create_llm_client()
        self._memory = memory or ConversationMemory()
        self._tool_registry = tool_registry or ToolRegistry()

        self._shared_state = SharedState(session_id=self.session_id)
        self._chain_tracker = ChainTracker()
        self._hooks = HookManager()
        self._initialized = False

    async def _execute_tool(self, tool_name: str, parameters: dict):
        """通过 ToolRegistry 直接执行工具"""
        tool = self._tool_registry.get(tool_name)
        if tool is None:
            from .tool import ToolResult
            return ToolResult(success=False, error=f"工具未注册: {tool_name}")
        return await tool.execute(**parameters)

    def _create_llm_client(self) -> LLMClient:
        config = LLMConfig.from_env()
        return LLMClient(config)

    async def initialize(self) -> None:
        if self._initialized:
            return
        logger.info(f"初始化 StreamAgent: {self.session_id}")
        self._initialized = True

    # =========================================================================
    # System Prompt 构建
    # =========================================================================

    def _build_system_prompt(self) -> str:
        from .system_prompt import build_system_prompt
        return build_system_prompt(self._tool_registry)

    # =========================================================================
    # Messages 构建
    # =========================================================================

    async def _build_messages(
        self,
        user_input: str,
        include_history: bool,
    ) -> List[Dict[str, Any]]:
        messages: List[Dict[str, Any]] = []
        messages.append({"role": "system", "content": self._build_system_prompt()})

        if include_history:
            history = await self._memory.get_messages(self.session_id)
            for msg in history:
                if "role" in msg and "content" in msg:
                    messages.append({"role": msg["role"], "content": msg["content"]})

        messages.append({"role": "user", "content": user_input})
        return messages

    # =========================================================================
    # Agentic Loop（核心循环）
    # =========================================================================

    async def chat_stream(
        self,
        user_input: str,
        include_history: bool = True,
    ) -> AsyncGenerator[str, None]:
        """流式对话（Agentic Loop）"""
        await self.initialize()

        messages = await self._build_messages(user_input, include_history)
        tools_schema = self._tool_registry.to_openapi_schema()
        tools = tools_schema.get("tools", []) if tools_schema else None

        iteration = 0
        final_content = ""

        await self._hooks.fire("on_loop_start", messages=messages, tools=tools)

        while iteration < self._max_iterations:
            await self._hooks.fire("before_model_call", messages=messages, iteration=iteration)

            collected_content = ""
            collected_tool_calls = {}
            tool_call_order = []
            has_tool_calls = False

            try:
                request_params = {
                    "model": self._llm_client.config.model,
                    "messages": messages,
                    "temperature": self._llm_client.config.temperature,
                    "max_tokens": self._llm_client.config.max_tokens,
                    "stream": True,
                }
                if tools:
                    request_params["tools"] = tools

                raw_stream = await self._llm_client._client.chat.completions.create(
                    **request_params
                )

                async for chunk in raw_stream:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta

                    if delta.content:
                        collected_content += delta.content
                        yield delta.content

                    if delta.tool_calls:
                        for tc_delta in delta.tool_calls:
                            tc_id = tc_delta.id
                            tc_index = tc_delta.index if hasattr(tc_delta, 'index') and tc_delta.index is not None else 0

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
                            if hasattr(tc_delta, 'function') and tc_delta.function:
                                if tc_delta.function.name:
                                    entry["name"] += tc_delta.function.name
                                if tc_delta.function.arguments:
                                    entry["arguments"] += tc_delta.function.arguments

                    if chunk.choices[0].finish_reason == "tool_calls":
                        has_tool_calls = True

            except Exception as e:
                logger.error(f"LLM 流式调用失败: {e}")
                raise

            has_tool_calls = has_tool_calls or bool(collected_tool_calls)

            await self._hooks.fire("after_model_call", response=None, iteration=iteration)

            if has_tool_calls and collected_tool_calls:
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

                messages.append({
                    "role": "assistant",
                    "content": collected_content or "",
                    "tool_calls": tool_calls_list,
                })

                await self._hooks.fire("before_tool_calls", tool_calls=None, iteration=iteration)
                for tc_data in tool_calls_list:
                    try:
                        tool_name = tc_data["function"]["name"]
                        yield f"\n> 调用工具: {tool_name}\n"

                        arguments = json.loads(tc_data["function"]["arguments"])
                        logger.info(f"[Loop {iteration}] 工具调用: {tool_name}({arguments})")

                        result = await self._execute_tool(tool_name, arguments)

                        self._chain_tracker.add(
                            source_type="tool",
                            source_name=tool_name,
                            confidence=1.0,
                        )

                        result_data = {
                            "success": result.success,
                            "data": result.data,
                            "error": result.error,
                        }
                        result_content = json.dumps(result_data, ensure_ascii=False)

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc_data["id"],
                            "content": result_content,
                        })

                        if result.success:
                            data_str = str(result.data)
                            summary = data_str[:200] + "..." if len(data_str) > 200 else data_str
                            yield f"> 工具结果: {summary}\n\n"
                        else:
                            yield f"> 工具调用失败: {result.error}\n\n"

                        await self._shared_state.add_tool_result(
                            SharedToolResult(
                                tool_name=tool_name,
                                success=result.success,
                                data=result.data if result.success else None,
                                error=result.error,
                            )
                        )

                    except Exception as e:
                        logger.error(f"工具调用失败 {tc_data['function']['name']}: {e}")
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

                iteration += 1
                logger.info(f"[Agent Loop] 完成第 {iteration} 轮工具调用")
                await self._hooks.fire("after_tool_calls", iteration=iteration)

            else:
                final_content = collected_content
                break

        if iteration >= self._max_iterations:
            warning = "\n\n[已达到最大迭代次数，停止工具调用]"
            yield warning
            final_content += warning
            logger.warning(f"Session {self.session_id}: 达到最大迭代次数 {self._max_iterations}")

        await self._hooks.fire("on_loop_end", iteration=iteration)

        signature = self._chain_tracker.format_signature()
        if signature:
            yield signature

        full_response = final_content
        await self._save_to_memory(user_input, full_response)
        self._chain_tracker.clear()
        logger.info(f"[Agent Loop] 结束, 共 {iteration} 轮工具调用")

    async def chat(
        self,
        user_input: str,
        include_history: bool = True,
    ) -> str:
        """非流式对话（Agentic Loop）"""
        await self.initialize()

        messages = await self._build_messages(user_input, include_history)
        tools_schema = self._tool_registry.to_openapi_schema()
        tools = tools_schema.get("tools", []) if tools_schema else None

        iteration = 0

        while iteration < self._max_iterations:
            response = await self._llm_client.chat(messages=messages, tools=tools)

            if response.has_tool_calls():
                messages.append({
                    "role": "assistant",
                    "content": response.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function_name,
                                "arguments": tc.arguments,
                            },
                        }
                        for tc in response.tool_calls
                    ],
                })

                for tool_call in response.tool_calls:
                    try:
                        arguments = json.loads(tool_call.arguments)
                        result = await self._execute_tool(tool_call.function_name, arguments)

                        self._chain_tracker.add(
                            source_type="tool",
                            source_name=tool_call.function_name,
                            confidence=1.0,
                        )

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps({
                                "success": result.success,
                                "data": result.data,
                                "error": result.error,
                            }, ensure_ascii=False),
                        })

                        await self._shared_state.add_tool_result(
                            SharedToolResult(
                                tool_name=tool_call.function_name,
                                success=result.success,
                                data=result.data if result.success else None,
                                error=result.error,
                            )
                        )

                    except Exception as e:
                        logger.error(f"工具调用失败 {tool_call.function_name}: {e}")
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps(
                                {"success": False, "error": str(e)},
                                ensure_ascii=False,
                            ),
                        })

                iteration += 1

            else:
                full_response = response.content or ""
                signature = self._chain_tracker.format_signature()
                full_response += signature
                await self._save_to_memory(user_input, full_response)
                self._chain_tracker.clear()
                return full_response

        full_response = "[已达到最大迭代次数，停止工具调用]"
        signature = self._chain_tracker.format_signature()
        full_response += signature
        await self._save_to_memory(user_input, full_response)
        self._chain_tracker.clear()
        return full_response

    # =========================================================================
    # 记忆管理
    # =========================================================================

    async def _save_to_memory(self, user_input: str, response: str) -> None:
        await self._memory.add_message(
            session_id=self.session_id,
            role="user",
            content=user_input,
        )
        await self._memory.add_message(
            session_id=self.session_id,
            role="assistant",
            content=response,
        )
        summary = await self._memory.check_and_summarize(self.session_id)
        if summary:
            logger.info(f"Session {self.session_id}: 对话已自动总结")

    # =========================================================================
    # 辅助方法
    # =========================================================================

    async def get_history(self) -> List[Dict]:
        return await self._memory.get_messages(self.session_id)

    async def clear_history(self) -> None:
        await self._memory.clear_session(self.session_id)
        self._shared_state.clear()

    async def get_shared_state(self) -> Dict[str, Any]:
        return self._shared_state.to_dict()

    async def get_available_tools(self) -> List[Dict[str, Any]]:
        return self._tool_registry.to_openapi_schema()
