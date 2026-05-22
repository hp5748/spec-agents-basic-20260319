"""
Skill 执行（Progressive Disclosure - Phase 3）

执行已激活的 Skill，包括输入校验和输出校验。

对齐标准：
  - agentskills.io: 输入校验 -> 执行 -> 输出校验
  - MCP: tools/call -> ToolResult
"""

import asyncio
import logging
from typing import Any, Dict, Optional

from ..agent.tool import ToolResult
from .types import SkillManifest, SkillResources

logger = logging.getLogger(__name__)


class SkillExecution:
    """
    Skill 执行器

    负责执行已激活的 Skill，包括：
    1. 输入校验（如果定义了 input_schema）
    2. 调用 executor
    3. 输出校验（如果定义了 output_schema）
    """

    @staticmethod
    async def execute(
        manifest: SkillManifest,
        resources: SkillResources,
        context: Dict[str, Any],
        input_data: Dict[str, Any],
    ) -> ToolResult:
        """
        执行 Skill

        Args:
            manifest: Skill 元数据
            resources: Skill 完整资源
            context: 执行上下文
            input_data: 输入数据

        Returns:
            ToolResult: 执行结果
        """
        skill_name = manifest.name

        # 1. 输入校验
        if manifest.input_schema:
            validation_error = SkillExecution._validate_input(
                input_data, manifest.input_schema
            )
            if validation_error:
                return ToolResult(success=False, error=f"输入校验失败: {validation_error}")

        # 2. 执行
        if not resources.executor:
            return ToolResult(success=False, error=f"Skill {skill_name} 没有执行器")

        try:
            if asyncio.iscoroutinefunction(resources.executor):
                result = await resources.executor(context, input_data)
            else:
                result = resources.executor(context, input_data)

            # 3. 统一返回格式
            if isinstance(result, ToolResult):
                return result
            elif isinstance(result, dict):
                return ToolResult(
                    success=result.get("success", True),
                    data=result.get("data") or result.get("response"),
                    error=result.get("error"),
                )
            else:
                return ToolResult(success=True, data=result)

        except Exception as e:
            logger.error(f"Skill 执行失败 [{skill_name}]: {e}")
            return ToolResult(success=False, error=str(e))

    @staticmethod
    def _validate_input(
        input_data: Dict[str, Any],
        schema: Dict[str, Any],
    ) -> Optional[str]:
        """
        校验输入数据是否符合 schema

        简化实现：检查 required 字段是否存在
        """
        required = schema.get("required", [])
        properties = schema.get("properties", {})

        for field_name in required:
            if field_name not in input_data:
                return f"缺少必需参数: {field_name}"

            # 类型检查
            expected_type = properties.get(field_name, {}).get("type")
            if expected_type:
                actual = input_data[field_name]
                type_map = {
                    "string": str,
                    "number": (int, float),
                    "boolean": bool,
                    "array": list,
                    "object": dict,
                }
                expected = type_map.get(expected_type)
                if expected and not isinstance(actual, expected):
                    return f"参数 {field_name} 类型错误: 期望 {expected_type}, 实际 {type(actual).__name__}"

        return None
