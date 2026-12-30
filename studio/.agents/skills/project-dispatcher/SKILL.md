---
name: project-dispatcher
description: 编排设计任务与项目交付。适用于室内装修设计工作室对应任务。
---

# 编排设计任务与项目交付

读取 jobs.json 的依赖图、state.json 与日志；协调任务，禁止绕过批准或把 awaiting_manual 当成 done。只允许在证据清楚时报告实际成果；故障记录并重试独立失败任务。汇报 blocked/failed、手动环节和后续行动。

遵守项目 AGENTS.md、任务书、输入文件和明确输出路径。资料不足时报告缺失；禁止占位假成果。
