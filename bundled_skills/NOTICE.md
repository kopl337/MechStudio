# 机序基础技能包

以下是面向工作台的运行资源选集，不是完整上游仓库。使用或再分发时请保留各目录的 LICENSE。

- machine-skill：Air Supply Technologies Inc. (Airsup)，MIT，含 Machine Kit、提示、参考及辅助脚本。
- solidworks-automation 及其子技能 autocad-automation、solidworks-engineering-drawing、solidworks-vibecad：SolidWorks Automation Skill Contributors，MIT，含 Python 脚本、规则与参考；子技能另列顶层入口，保留父包内部依赖。未分发 .NET 工程、测试样例或商业 CAD 软件。
- docx、pptx：机序原创中文机械设计提示词，配合软件自带的 DOCX 和 PPTX 导出器。未复制第三方专有 Office 技能。

勾选技能允许在模型调用时读取其提示词节选，不是让模型执行目录中的任意代码。CAD 桌面操作另需本机软件和必要的 Python 依赖。Machine 独立细节页使用外部 CDN。
