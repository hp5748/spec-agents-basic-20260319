"""
ReAct Loop

Reason-Act-Observe 模式的 Agent Loop。
当前 StreamAgent 的逻辑重构为此类。

核心流程：
  Reason: LLM 分析用户输入，决定是否调用工具
  Act: 执行工具调用
  Observe: 将工具结果反馈给 LLM
  重复直到 LLM 认为任务完成（无 tool_calls）
"""

import json
import logging
from typing import Any, AsyncGenerator, Dict, List, Optional

from .loop import BaseAgentLoop
from .chain_tracker import ChainTracker
from ..core.types import AgentContext

logger = logging.getLogger(__name__)


class ReActLoop(BaseAgentLoop):
    """
    ReAct Agent Loop

    在 BaseAgentLoop 基础上增加：
    - ChainTracker 调用链追踪
    - HookManager 钩子支持
    """

    def __init__(self, max_iterations: int = 10):
        super().__init__(max_iterations=max_iterations)

    async def run(self, context: AgentContext) -> AsyncGenerator[str, None]:
        """执行 ReAct 循环"""
        chain_tracker = ChainTracker()

        # 构建消息和工具
        messages = await self._build_messages(context)
        tools = self._build_tools_schema(context)

        iteration = 0
        final_content = ""

        # 触发钩子
        if context.hooks:
            await context.hooks.fire("on_loop_start", messages=messages, tools=tools)

        while iteration < self._max_iterations:
            if context.hooks:
                await context.hooks.fire("before_model_call", messages=messages, iteration=iteration)

            # 调用 LLM
            collected_content, collected_tool_calls, tool_call_order = (
                await self._call_llm_stream(context, messages, tools)
            )

            if context.hooks:
                await context.hooks.fire("after_model_call", response=None, iteration=iteration)

            if collected_tool_calls:
                # 有工具调用
                tool_calls_list = self._format_tool_calls(
                    collected_tool_calls, tool_call_order, collected_content
                )
                messages.append({
                    "role": "assistant",
                    "content": collected_content or "",
                    "tool_calls": tool_calls_list,
                })

                # 流式输出文本内容
                if collected_content:
                    yield collected_content

                # 触发钩子
                if context.hooks:
                    await context.hooks.fire("before_tool_calls", tool_calls=None, iteration=iteration)

                # 执行工具
                for tc_data in tool_calls_list:
                    tool_name = tc_data["function"]["name"]
                    yield f"\n> 调用工具: {tool_name}\n"

                    try:
                        arguments = json.loads(tc_data["function"]["arguments"])
                        logger.info(f"[Loop {iteration}] 工具调用: {tool_name}({arguments})")

                        # 通过 ToolRegistry 直接执行
                        result = None
                        if context.tool_registry:
                            tool = context.tool_registry.get(tool_name)
                            if tool:
                                result = await tool.execute(**arguments)

                        # 调用链追踪
                        chain_tracker.add(
                            source_type="tool",
                            source_name=tool_name,
                            confidence=1.0,
                        )

                        result_data = {
                            "success": result.success if result else False,
                            "data": result.data if result else None,
                            "error": result.error if result else f"工具未注册: {tool_name}",
                        }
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
                        logger.error(f"工具调用失败 {tc_data['function']['name']}: {e}")
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc_data["id"],
                            "content": json.dumps({"success": False, "error": str(e)}, ensure_ascii=False),
                        })
                        yield f"> 工具调用异常: {e}\n\n"

                iteration += 1
                logger.info(f"[Agent Loop] 完成第 {iteration} 轮工具调用")

                if context.hooks:
                    await context.hooks.fire("after_tool_calls", iteration=iteration)
            else:
                # 无工具调用：最终响应
                final_content = collected_content
                break

        # 安全退出
        if iteration >= self._max_iterations:
            warning = "\n\n[已达到最大迭代次数，停止工具调用]"
            yield warning
            final_content += warning

        if context.hooks:
            await context.hooks.fire("on_loop_end", iteration=iteration)

        # 追加调用链签名
        signature = chain_tracker.format_signature()
        if signature:
            yield signature

        # 保存记忆
        if context.memory:
            await context.memory.add_message(
                session_id=context.session_id,
                role="user",
                content=context.user_input,
            )
            await context.memory.add_message(
                session_id=context.session_id,
                role="assistant",
                content=final_content,
            )
            await context.memory.check_and_summarize(context.session_id)

        logger.info(f"[Agent Loop] 结束, 共 {iteration} 轮工具调用")
