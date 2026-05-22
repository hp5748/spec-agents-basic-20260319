"""
Skill 激活（Progressive Disclosure - Phase 2）

当 Skill 被 LLM 选中时，按需加载完整资源：
- SKILL.md 正文（prose）
- executor.py 执行器
- 引用文件、模板等

对齐 agentskills.io 标准：
  Activation: 加载完整 SKILL.md 指令 + 可执行代码
"""

import importlib.util
import logging
from pathlib import Path
from typing import Callable, Dict, Optional

import yaml

from .types import SkillManifest, SkillResources

logger = logging.getLogger(__name__)


class SkillActivation:
    """
    Skill 激活器

    在 Skill 被选中时按需加载完整资源。
    """

    @staticmethod
    def activate(manifest: SkillManifest) -> SkillResources:
        """
        激活一个 Skill，加载完整资源

        Args:
            manifest: Skill 元数据（来自 Discovery）

        Returns:
            SkillResources: 完整资源
        """
        skill_path = Path(manifest.skill_path)
        skill_md_path = Path(manifest.skill_md_path)

        resources = SkillResources()

        # 加载 SKILL.md 正文
        if skill_md_path.exists():
            content = skill_md_path.read_text(encoding="utf-8")
            resources.raw_content = content
            resources.prose = SkillActivation._extract_prose(content)

        # 加载 executor
        if manifest.has_executor:
            resources.executor = SkillActivation._load_executor(skill_path)

        # 加载引用文件
        references_dir = skill_path / "references"
        if references_dir.exists():
            for ref_file in references_dir.iterdir():
                if ref_file.is_file() and ref_file.suffix in (".md", ".txt", ".json"):
                    resources.references[ref_file.name] = ref_file.read_text(encoding="utf-8")

        # 加载模板
        templates_dir = skill_path / "templates"
        if templates_dir.exists():
            for tmpl_file in templates_dir.iterdir():
                if tmpl_file.is_file():
                    resources.templates[tmpl_file.name] = tmpl_file.read_text(encoding="utf-8")

        logger.info(f"Skill Activated: {manifest.name}")
        return resources

    @staticmethod
    def _extract_prose(content: str) -> str:
        """提取 SKILL.md 的正文（YAML frontmatter 之后的内容）"""
        lines = content.split("\n")

        if not lines or lines[0].strip() != "---":
            return content.strip()

        # 找到第二个 ---
        end_idx = None
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end_idx = i
                break

        if end_idx is None:
            return content.strip()

        prose = "\n".join(lines[end_idx + 1:]).strip()
        return prose

    @staticmethod
    def _load_executor(skill_path: Path) -> Optional[Callable]:
        """加载 executor.py 的 execute 函数"""
        executor_path = skill_path / "scripts" / "executor.py"
        if not executor_path.exists():
            return None

        try:
            spec = importlib.util.spec_from_file_location(
                f"skill.{skill_path.name}.executor",
                executor_path,
            )
            if spec is None or spec.loader is None:
                return None

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if hasattr(module, "execute"):
                return module.execute

            logger.warning(f"Skill {skill_path.name} 的 executor.py 没有 execute 函数")
            return None

        except Exception as e:
            logger.error(f"加载 Skill {skill_path.name} 的 executor 失败: {e}")
            return None
