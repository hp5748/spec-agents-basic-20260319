"""
工作记忆

当前请求的上下文窗口。
包含当前活跃的消息、工具列表、会话状态等。

对齐标准：
- Hermes: Working Memory (current context)
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class WorkingMemory:
    """
    工作记忆

    每次请求创建，承载：
    - 当前消息列表
    - 活跃工具列表
    - 会话状态
    - 中间结果

    生命周期：单次请求
    """
    session_id: str

    # 当前对话消息
    messages: List[Dict[str, Any]] = field(default_factory=list)

    # 活跃工具 schema
    active_tools: List[Dict[str, Any]] = field(default_factory=list)

    # 会话状态
    state: Dict[str, Any] = field(default_factory=dict)

    # 当前迭代轮次
    iteration: int = 0

    # 中间结果
    intermediate_results: List[Dict[str, Any]] = field(default_factory=list)

    def add_message(self, role: str, content: str, **kwargs) -> None:
        """添加消息"""
        msg = {"role": role, "content": content}
        msg.update(kwargs)
        self.messages.append(msg)

    def add_tool_result(self, tool_name: str, result: Any, success: bool = True) -> None:
        """添加工具执行结果"""
        self.intermediate_results.append({
            "tool": tool_name,
            "success": success,
            "result": result,
        })

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "messages_count": len(self.messages),
            "tools_count": len(self.active_tools),
            "iteration": self.iteration,
            "state": self.state,
        }
