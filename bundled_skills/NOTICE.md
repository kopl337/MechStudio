# 机序基础技能包

以下是面向工作台的运行资源选集，不是完整上游仓库。使用或再分发时请保留各目录的 LICENSE。

- machine-skill：Air Supply Technologies Inc. (Airsup)，MIT，含 Machine Kit、提示、参考及辅助脚本。
- solidworks-automation 及其子技能 autocad-automation、solidworks-engineering-drawing、solidworks-vibecad：SolidWorks Automation Skill Contributors，MIT，含 Python 脚本、规则与参考；子技能另列顶层入口，保留父包内部依赖。未分发 .NET 工程、测试样例或商业 CAD 软件。
- docx、pptx：机序原创中文机械设计提示词，配合软件自带的 DOCX 和 PPTX 导出器。未复制第三方专有 Office 技能。
- CAE-Agent-Hub 子集（`CAE-Agent-Hub/`）：Cai-aa/CAE-Agent-Hub，MIT，Copyright (c) 2026 Thompson Labs；包含 Adams 多体动力学、Abaqus 建模/分析/执行/后处理与 CalculiX 技能。源仓库、提交号与许可原文见 `CAE-Agent-Hub/SOURCE.txt` 和 `CAE-Agent-Hub/LICENSE`。技能只是模型可读的任务指南；真实求解需要本机 Adams/Abaqus/CalculiX、许可证或 MCP 桥接。

勾选技能允许在模型调用时读取其提示词节选，不是让模型执行目录中的任意代码。CAD 桌面操作另需本机软件和必要的 Python 依赖。Machine 独立细节页使用外部 CDN。
