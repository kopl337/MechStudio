# 第三方组件与许可声明

本项目包含第三方开源组件、随包技能资源以及 Microsoft WebView2 SDK。
不同组件的版权和许可证分别适用其自身条款；项目根目录的 MIT License
只适用于本项目原创代码和原创文档。

## 随包技能

| 组件 | 上游/说明 | 许可证 |
|---|---|---|
| `bundled_skills/machine-skill` | Air Supply Technologies Inc. (Airsup) | MIT |
| `bundled_skills/solidworks-automation` | SolidWorks Automation Skill Contributors | MIT |
| `bundled_skills/autocad-automation` | 随 solidworks-automation 分发的子技能 | MIT |
| `bundled_skills/solidworks-engineering-drawing` | 随 solidworks-automation 分发的子技能 | MIT |
| `bundled_skills/solidworks-vibecad` | 随 solidworks-automation 分发的子技能 | MIT |
| `bundled_skills/docx` | 机序原创的机械文档提示词 | 与本项目 MIT License 一致 |
| `bundled_skills/pptx` | 机序原创的机械答辩提示词 | 与本项目 MIT License 一致 |
| `bundled_skills/CAE-Agent-Hub` | Cai-aa/CAE-Agent-Hub 的 Adams、Abaqus、CalculiX 技能子集 | MIT，Copyright (c) 2026 Thompson Labs |

每个机械技能的许可证原文保留在对应 `bundled_skills/*/LICENSE` 中，
汇总说明见 `bundled_skills/NOTICE.md`。这些技能不是完整的商业 CAD
软件，也不包含 SolidWorks 或 AutoCAD 的安装程序。

## Microsoft WebView2

桌面窗口使用 Microsoft Edge WebView2 SDK（NuGet 版本 1.0.3405.78）。
SDK 的许可原文和声明保留在 `desktop/LICENSE-WebView2.txt` 与
`desktop/NOTICE-WebView2.txt`（打包后同时位于 `desktop/bin/LICENSE.txt` 与
`desktop/bin/NOTICE.txt`）；构建时 `desktop/build_host.py` 会下载固定版本并校验
SHA-256。最终运行还需要用户电脑安装 Microsoft Edge WebView2 Evergreen Runtime，
该运行时不属于本仓库的分发内容。

## Python 及运行依赖

以下依赖由 `requirements.txt` 安装；本项目把对应许可证原文收录在
`licenses/` 目录（不同补丁版本的许可证文本以安装包为准）：

| 包 | 用途 | 许可证 |
|---|---|---|
| `python-docx` 1.2.0 | 生成/读取 Word 文档 | MIT |
| `python-pptx` 1.0.2 | 生成 PowerPoint 演示文稿 | MIT |
| `pypdf` 7.4.2 | PDF 读取和解密支持 | BSD-3-Clause |
| `olefile` 0.47 | 旧版 `.doc` OLE 正文提取 | BSD-2-Clause |
| `pypdfium2` 5.16.0 | 本地 PDF 页面渲染 | Apache-2.0 / BSD-3-Clause 等组合许可 |
| `Pillow` | 图片处理和 EXIF 方向修正 | HPND（Python Imaging Library 许可） |
| `pywin32` | Windows 原生窗口/文件夹/COM 支持 | PSF 许可（详见包内许可文件） |
| `cryptography` | PDF 加密/解密支持 | Apache-2.0 / BSD-3-Clause |
| `lxml` | Word/PowerPoint XML 处理 | BSD-3-Clause |
| `XlsxWriter` | 由 python-pptx 引入的表格支持依赖 | BSD-2-Clause |

构建期工具 `PyInstaller`、`playwright` 和测试用 Edge/Chromium 不属于运行依赖，
其许可分别遵循各自项目条款。打包产生的 EXE 若重新分发，应保留本文件和
`licenses/`、`desktop/`、`bundled_skills/` 中的许可证文件。`build.cmd` 已把
本文件、`LICENSE` 和 `licenses/` 复制到发行目录。

## 其他说明

- `Machine` 技能生成的独立细节页可能访问 Three.js CDN 和字体服务，
  相关第三方资源按其服务条款使用，不在本仓库中分发。
- 本项目不会分发任何用户的教材、任务书、SolidWorks/AutoCAD 文件或模型 API Key。
- 若后续添加新依赖或替换技能，请同步更新本文件和相应许可证原文。
