# SubAgent 模块说明

## 状态：已移除

SubAgent 旧模块（`src/subagent/`）已在 2026-05-21 的架构清理中移除。

### 移除原因

- 旧 SubAgent 系统使用 `can_handle()` 置信度打分进行路由，不符合业界标准
- 与 `src/adapters/` 适配器模式深度耦合，适配器层已一并移除
- `src/orchestration/` 编排模块尚未建成，暂时不具备替代能力

### 计划

多 Agent 编排能力将在后续通过 `src/orchestration/` 模块重建，采用 Supervisor 模式：

- `WorkerAgent` 替代 `SubAgent`，用 `capabilities` 声明式路由
- `SupervisorAgent` 通过 LLM 决策分解任务和委派 Worker
- 参考 AutoGen / LangGraph 的编排模式

### 移除的文件

```
src/subagent/              # 整个目录已移除
├── __init__.py
├── base_agent.py          # SubAgent, SubAgentInput, SubAgentOutput
├── config.py              # SubAgentLoader, SubAgentScanner
└── orchestrator.py        # SubAgentOrchestrator
```

---

*文档更新时间: 2026-05-21*
