"""
Skill 发现（Progressive Disclosure - Phase 1）

扫描 skills 目录，仅解析 SKILL.md 的 YAML frontmatter 元数据。
不加载 executor.py、模板、引用等重资源。

对齐 agentskills.io 标准：
  Discovery: name + description -> 注册为轻量 Tool 元数据
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from .types import SkillManifest

logger = logging.getLogger(__name__)


class SkillDiscovery:
    """
    Skill 发现器

    扫描指定目录，发现所有合规的 Skill 并返回其元数据。
    """

    def __init__(self, skills_dir: str = "skills"):
        self._skills_dir = Path(skills_dir)
        self._manifests: Dict[str, SkillManifest] = {}

    def discover_all(self) -> List[SkillManifest]:
        """
        扫描所有 Skill 目录，返回元数据列表

        Returns:
            List[SkillManifest]: 发现的 Skill 元数据列表
        """
        if not self._skills_dir.exists():
            logger.warning(f"Skills 目录不存在: {self._skills_dir}")
            return []

        manifests = []

        for skill_path in sorted(self._skills_dir.iterdir()):
            if not skill_path.is_dir():
                continue
            if skill_path.name.startswith("_"):
                continue

            manifest = self._discover_one(skill_path)
            if manifest:
                self._manifests[manifest.name] = manifest
                manifests.append(manifest)

        logger.info(f"Skill Discovery: 发现 {len(manifests)} 个 Skill")
        return manifests

    def _discover_one(self, skill_path: Path) -> Optional[SkillManifest]:
        """发现单个 Skill 的元数据"""
        skill_md = skill_path / "SKILL.md"
        if not skill_md.exists():
            logger.debug(f"Skill {skill_path.name} 没有 SKILL.md，跳过")
            return None

        try:
            manifest = self._parse_frontmatter(skill_md, skill_path)

            # 检查是否有 executor
            executor_path = skill_path / "scripts" / "executor.py"
            manifest.has_executor = executor_path.exists()

            return manifest

        except Exception as e:
            logger.error(f"解析 Skill {skill_path.name} 失败: {e}")
            return None

    def _parse_frontmatter(
        self, skill_md: Path, skill_path: Path
    ) -> SkillManifest:
        """
        解析 SKILL.md 的 YAML frontmatter

        使用 yaml.safe_load() 替换手写解析器，完整支持 YAML 语法。
        """
        content = skill_md.read_text(encoding="utf-8")

        # 提取 YAML frontmatter
        frontmatter = self._extract_frontmatter(content)

        if frontmatter:
            # 用 yaml.safe_load 解析
            parsed = yaml.safe_load(frontmatter) or {}
        else:
            parsed = {}

        # 构建 Manifest
        name = parsed.get("name", skill_path.name)
        description = parsed.get("description", "")

        # 如果没有 description，从 prose 中提取第一个标题
        if not description:
            prose = content.split("---")[-1] if "---" in content else content
            for line in prose.strip().split("\n"):
                if line.startswith("# "):
                    description = line[2:].strip()
                    break

        manifest = SkillManifest(
            name=name,
            description=description,
            version=parsed.get("version", "1.0.0"),
            keywords=parsed.get("keywords", []),
            tier=parsed.get("tier", "optional"),
            category=parsed.get("category", ""),
            examples=parsed.get("examples", []),
            skill_path=str(skill_path),
            skill_md_path=str(skill_md),
            input_schema=parsed.get("input_schema"),
            output_schema=parsed.get("output_schema"),
        )

        return manifest

    def _extract_frontmatter(self, content: str) -> Optional[str]:
        """提取 --- 之间的 YAML frontmatter"""
        lines = content.split("\n")

        if not lines or lines[0].strip() != "---":
            return None

        # 找到第二个 ---
        end_idx = None
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end_idx = i
                break

        if end_idx is None:
            return None

        return "\n".join(lines[1:end_idx])

    def get_manifest(self, name: str) -> Optional[SkillManifest]:
        """获取指定 Skill 的元数据"""
        return self._manifests.get(name)

    def list_manifests(self) -> List[SkillManifest]:
        """列出所有已发现的元数据"""
        return list(self._manifests.values())
