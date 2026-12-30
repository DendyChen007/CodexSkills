# 派单格式（工作室 V1.0）

生成 UTF-8 JSON，保存为 jobs.json，包含 schema_version: 1、title，以及 1–50 个 tasks。每项必填 id（小写英文字母开头，后接小写字母、数字、下划线或连字符，最长48字符且唯一）、role、mode、depends_on、inputs、outputs、instruction、approval_required。

role 只能从 design-director、gstarcad-drafting、sketchup-modeling、design-visualization、engineering-excel、design-documentation、design-presentation、design-quality-check 选择。mode 为 agent（Codex执行）或 manual（人工调用桌面软件、供图或核验）。depends_on 是任务 ID 数组且无循环。inputs 是项目 source/ 中实际存在的相对文件路径；不要填写未知文件。outputs 是任务专属 outputs/ 内必须真实存在的文件名及相对路径，禁止绝对路径和上级路径；task ID 对应 deliverables/ 的子目录。instruction 是中文任务要求，写清必要数据、交付、质量标准和缺项处理。approval_required 为布尔值。manual 任务自动等待人工 approve，因此无需额外 approval_required。

各任务均自动读取 brief.md。直接依赖的所有成果会复制到 inputs/dependencies/<任务ID>/，需要间接依赖成果时请显式加入 depends_on。仅在批准方案后执行生产；没有可靠测量信息，不派单生成具体 CAD/SU 施工尺寸。DWG、SKP 必须安排 manual 核验任务，真实应用或经授权 SDK 保存。单价缺失、图像缺失、规范适用性未知等按缺失处理，不猜测。

完整示例见 examples/jobs.json。派单后将 brief.md 和 jobs.json 交给本地 Codex 项目使用，ChatGPT 不宣称直接启动 Windows 软件。
