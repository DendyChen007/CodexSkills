# CodexSkills · 装修设计工作室

2026-12-30 快照。调度核心及项目技能来自通过本机验证的独立部署版 V1.1，附带原框架的诊断、样例和测试。使用 Windows、浩辰 CAD 2020、SketchUp Pro 2022、WPS。

## 目录与运行

- skills/interior-design-director 包含设计总监技能与任务契约。要在本机跨项目使用，可在检查重名后把该目录复制至用户目录下的 .agents/skills。
- studio/.agents/skills 包含设计总监、调度、CAD、SU、视觉、工程量、说明文档、演示和质检九项专业技能。在 Codex 打开 studio 目录使用。
- studio/Studio.cmd 是本机验收入口。studio.ps1 是补充入口，使用不同的依赖目录。不要混用 .packages 和 .venv。部署版本.json 记录测试环境，依赖请在本机配置。
- tools/global 包含 Windows 全局技能安装器。第三方源码按需下载，已有同名目录会保留。find-skills 来自 https://github.com/vercel-labs/skills ，按当前 main 获取，无法保证与原电脑保留的版本一致。grill-me、grilling、tdd 来自 https://github.com/mattpocock/skills 的 558baad362af1352fb24c7998d758ba15ed8d581。安装器跳过上游 YAML 并生成本地调用策略。请先核对上游许可和内容。
- tools/cli 含只读诊断与 CLI 代理入口，真实模型测试消耗额度。桌面启动曾出现 WinError 5，未提供该快捷入口。诊断工具不属于日常执行的必要步骤。

在 studio 下运行以下命令检查环境和示例，不发起模型请求。

```powershell
.\Studio.cmd doctor
.\Studio.cmd validate examples/jobs.json
```

优先按本页及部署版本选择入口。使用说明与联调任务书含历史步骤。SKP 本机验收采用 SketchUpAPI.dll，Ruby 方案仍待验证，未分发第三方 SDK。自动跨端派单尚未实现。真实项目须单独保管，审批前请在原生软件复核结果。
