"""
内置工具：execute_python

为 LLM 提供在子进程中执行 Python 代码的能力。
"""

import asyncio
import logging
import os
from typing import Optional

from ..agent.tool import Tool, ToolType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 30


async def _execute_python_handler(
    code: str,
    timeout: Optional[int] = None,
) -> ToolResult:
    """
    在子进程中执行 Python 代码，返回 stdout/stderr/exit_code。

    安全措施：
    - 子进程隔离，用户代码崩溃不会影响 Agent 进程
    - 超时机制防止无限循环
    - 工作目录为项目根目录
    """
    actual_timeout = timeout or DEFAULT_TIMEOUT

    try:
        process = await asyncio.create_subprocess_exec(
            "python", "-c", code,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=os.getcwd(),
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(),
                timeout=actual_timeout,
            )
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return ToolResult(
                success=False,
                error=f"Execution timed out after {actual_timeout}s",
                data={"exit_code": -1, "stdout": "", "stderr": "TIMEOUT"},
            )

        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")
        exit_code = process.returncode

        return ToolResult(
            success=(exit_code == 0),
            data={
                "stdout": stdout,
                "stderr": stderr,
                "exit_code": exit_code,
            },
            error=stderr if exit_code != 0 else None,
        )

    except Exception as e:
        logger.error(f"execute_python failed: {e}")
        return ToolResult(success=False, error=str(e))


def create_execute_python_tool() -> Tool:
    """创建并返回 builtin.execute_python 工具。"""
    return Tool(
        name="builtin.execute_python",
        type=ToolType.CUSTOM,
        description=(
            "Execute Python code and return the output. "
            "Use this to run Python scripts, process files, etc. "
            "The code runs in a subprocess with a timeout. "
            "Returns stdout, stderr, and exit_code."
        ),
        handler=_execute_python_handler,
        parameters=[
            ToolParameter(
                name="code",
                type="string",
                description="Python code to execute",
                required=True,
            ),
            ToolParameter(
                name="timeout",
                type="number",
                description=f"Timeout in seconds (default {DEFAULT_TIMEOUT})",
                required=False,
                default=DEFAULT_TIMEOUT,
            ),
        ],
        metadata={
            "builtin": True,
            "safety": "subprocess",
        },
    )
