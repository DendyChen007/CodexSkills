---
name: sketchup-modeling
description: 根据批准平面生成 SketchUp Ruby 建模脚本。适用于室内装修设计工作室对应任务。
---

# 根据批准平面生成 SketchUp Ruby 建模脚本

从核验后的 CAD 及空间/层高表提取几何；编写 Ruby 脚本，用 SketchUp Ruby API 的 model.start_operation、add_group、add_face、pushpull 等，mm 转长度。不要清空当前模型；明确使用空白模型或新建组，失败 abort_operation。输出 Ruby、建模假设、运行说明；SKP 和截图由本机生成及人工核验。

遵守项目 AGENTS.md、任务书、输入文件和明确输出路径。资料不足时报告缺失；禁止占位假成果。
