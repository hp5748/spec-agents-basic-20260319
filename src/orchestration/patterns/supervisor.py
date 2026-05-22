"""
Supervisor 编排模式

LLM 驱动的任务分解和委派。
Supervisor Agent 接收用户请求，分析任务结构，
决定需要调用哪些 Worker Agent，然后综合结果。

流程：
1. 接收用户任务
2. LLM 分析：需要哪些 Worker、如何分解子任务
3. 委派子任务给 Worker Agent
4. 收集结果
5. LLM 评估是否需要继续分解
6. 综合所有 Worker 结果，生成最终响应
"""

import json
import logging
from typing import Any, Dict, List, Optional

from ..base import WorkerAgent, Task, TaskResult

logger = logging.getLogger(__name__)


class SupervisorAgent:
    """
    Supervisor Agent

    通过 LLM 驱动决策的多 Agent 编排器。
    不继承 WorkerAgent，它本身是一个编排器。
    """

    def __init__(
        self,
        workers: Optional[List[WorkerAgent]] = None,
        llm_client=None,
    ):
        self._workers: Dict[str, WorkerAgent] = {}
        self._llm_client = llm_client

        if workers:
            for worker in workers:
                self.register_worker(worker)

    def register_worker(self, worker: WorkerAgent) -> None:
        """注册一个 Worker Agent"""
        self._workers[worker.name] = worker
        logger.info(f"Supervisor: 注册 Worker {worker.name}")

    def unregister_worker(self, name: str) -> None:
        """注销一个 Worker Agent"""
        self._workers.pop(name, None)

    def list_workers(self) -> List[str]:
        """列出所有已注册的 Worker"""
        return list(self._workers.keys())

    def _select_workers(self, task: Task) -> List[WorkerAgent]:
        """根据任务需求选择合适的 Worker"""
        candidates = []
        for worker in self._workers.values():
            if worker.can_handle(task):
                candidates.append(worker)

        if not candidates and self._workers:
            # 如果没有精确匹配，返回所有 Worker（让 LLM 决定）
            candidates = list(self._workers.values())

        return candidates

    async def orchestrate(self, task: Task) -> TaskResult:
        """
        编排执行任务

        如果有 LLM 客户端，使用 LLM 决策如何分解和委派。
        否则使用简单的匹配和顺序执行。
        """
        # 选择 Worker
        candidates = self._select_workers(task)

        if not candidates:
            return TaskResult(
                task_id=task.id,
                success=False,
                error="没有可用的 Worker Agent",
            )

        # 如果只有一个 Worker，直接委派
        if len(candidates) == 1:
            return await candidates[0].process(task)

        # 多个 Worker：如果有 LLM，让 LLM 决定如何分配
        if self._llm_client:
            return await self._llm_orchestrate(task, candidates)

        # 否则并行执行所有候选 Worker
        return await self._parallel_execute(task, candidates)

    async def _llm_orchestrate(
        self,
        task: Task,
        candidates: List[WorkerAgent],
    ) -> TaskResult:
        """使用 LLM 决策编排"""
        # 构建 Worker 能力描述
        worker_descriptions = []
        for w in candidates:
            cap = w.capabilities
            worker_descriptions.append(
                f"- {w.name}: {cap.description} (domains: {', '.join(cap.domains or ['general'])})"
            )

        system_prompt = (
            "你是一个任务分配器。根据用户任务，选择最合适的 Agent 来处理。\n"
            "返回 JSON 格式：{\"agent\": \"agent_name\", \"reason\": \"选择原因\"}\n\n"
            f"可用 Agent:\n" + "\n".join(worker_descriptions)
        )

        try:
            response = await self._llm_client.chat(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"任务: {task.description}"},
                ],
                temperature=0.1,
                max_tokens=200,
            )

            content = response.content or ""
            # 解析 LLM 响应
            decision = json.loads(content.strip())

            chosen_name = decision.get("agent", "")
            worker = self._workers.get(chosen_name)

            if worker:
                result = await worker.process(task)
                result.metadata["supervisor_decision"] = decision
                return result

        except Exception as e:
            logger.warning(f"LLM 编排决策失败，回退到并行模式: {e}")

        # 回退到并行执行
        return await self._parallel_execute(task, candidates)

    async def _parallel_execute(
        self,
        task: Task,
        workers: List[WorkerAgent],
    ) -> TaskResult:
        """并行执行多个 Worker"""
        import asyncio

        results = await asyncio.gather(
            *[w.process(task) for w in workers],
            return_exceptions=True,
        )

        successful = []
        errors = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                errors.append(f"{workers[i].name}: {result}")
            elif result.success:
                successful.append(result)
            else:
                errors.append(f"{workers[i].name}: {result.error}")

        if successful:
            # 合并成功的结果
            combined_output = [r.output for r in successful]
            return TaskResult(
                task_id=task.id,
                success=True,
                output=combined_output if len(combined_output) > 1 else combined_output[0],
                metadata={"workers_used": [w.name for w in workers[:len(successful)]]},
            )

        return TaskResult(
            task_id=task.id,
            success=False,
            error=f"所有 Worker 执行失败: {'; '.join(errors)}",
        )
