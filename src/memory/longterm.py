"""
长期记忆

跨会话的持久化记忆存储。
基于文件存储，未来可扩展为向量数据库。

对齐标准：
- Hermes: Long-term Memory (cross-session recall)
- Claude Code: MEMORY.md / USER.md
"""

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core.interfaces import IMemory

logger = logging.getLogger(__name__)


class LongTermMemory(IMemory):
    """
    长期记忆

    将记忆项持久化到文件系统（JSON）。
    支持按 key 存储、检索、删除。

    存储位置：data/memory/
    """

    def __init__(self, storage_dir: str = "data/memory"):
        self._storage_dir = Path(storage_dir)
        self._cache: Dict[str, Any] = {}
        self._loaded = False

    def _ensure_dir(self) -> None:
        self._storage_dir.mkdir(parents=True, exist_ok=True)

    def _get_file_path(self, key: str) -> Path:
        # 安全化 key 作为文件名
        safe_key = key.replace("/", "_").replace("\\", "_").replace("..", "_")
        return self._storage_dir / f"{safe_key}.json"

    async def store(self, key: str, value: Any, **kwargs) -> None:
        """存储记忆"""
        self._ensure_dir()

        entry = {
            "key": key,
            "value": value,
            "metadata": kwargs,
        }

        # 写入文件
        file_path = self._get_file_path(key)
        file_path.write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")

        # 更新缓存
        self._cache[key] = entry

        logger.debug(f"长期记忆: 已存储 {key}")

    async def recall(self, key: str, **kwargs) -> Optional[Any]:
        """检索记忆"""
        # 先查缓存
        if key in self._cache:
            return self._cache[key].get("value")

        # 查文件
        file_path = self._get_file_path(key)
        if not file_path.exists():
            return None

        try:
            entry = json.loads(file_path.read_text(encoding="utf-8"))
            self._cache[key] = entry
            return entry.get("value")
        except Exception as e:
            logger.error(f"读取长期记忆失败 [{key}]: {e}")
            return None

    async def delete(self, key: str) -> bool:
        """删除记忆"""
        file_path = self._get_file_path(key)

        self._cache.pop(key, None)

        if file_path.exists():
            file_path.unlink()
            logger.debug(f"长期记忆: 已删除 {key}")
            return True

        return False

    async def list_keys(self) -> List[str]:
        """列出所有记忆键"""
        self._ensure_dir()

        keys = []
        for file in self._storage_dir.glob("*.json"):
            key = file.stem
            keys.append(key)

        return keys

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """简单文本搜索"""
        results = []
        query_lower = query.lower()

        self._ensure_dir()
        for file in self._storage_dir.glob("*.json"):
            try:
                content = file.read_text(encoding="utf-8")
                if query_lower in content.lower():
                    entry = json.loads(content)
                    results.append({
                        "key": entry.get("key"),
                        "value": entry.get("value"),
                    })
                    if len(results) >= limit:
                        break
            except Exception:
                continue

        return results

    async def clear(self) -> None:
        """清空所有长期记忆"""
        if self._storage_dir.exists():
            for file in self._storage_dir.glob("*.json"):
                file.unlink()
        self._cache.clear()
        logger.info("长期记忆已清空")
