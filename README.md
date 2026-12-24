# 机序 MechStudio

面向机械设计课程设计与毕业设计的本地 AI 工作台。

把任务书、设计思路、参考资料和模型服务组织成可重复使用的设计流程：
从总体方案、机构简图、选型与校核，到参数化建模、二维图纸、演示视频和答辩材料。
默认离线运行；模型回复、资料读取和成果写入均由用户主动配置与确认。

> 当前版本 **v0.8**，面向 Windows 10/11 x64。
> 这是持续开发中的课程设计辅助工具，不是生产级 CAD/CAE 平台，也不能替代人工工程复核。

## 主要功能

- **课设与毕设立项**：自由课题或参数化机构模板；五档复杂度；可配置电控设计。
- **九步设计流程**：总体方案与三维 → 方案比选 → 机构运动简图 → 运动与受力分析 → 选型与说明书 → 参数化建模 → 二维图纸 → 视频演示 → 答辩 PPT。
- **自定义流程**：拖拽排序、步骤启停、指令与验收标准编辑、模板保存。
- **多模型配置**：每个步骤可独立配置模型、OpenAI 兼容接口、Key 和流式输出。
- **资料读取**：任务书/教材/参考资料支持 PDF、DOC、DOCX、PPTX、图片和文本；
  扫描 PDF 可按页交给视觉模型，支持本地预览。
- **步骤图片约束**：拖拽、粘贴或选择 PNG/JPEG/WebP，作为当前步骤的参考图。
- **说明书模板**：上传学校 `.doc` / `.docx` 模板，保留封面与页眉页脚并填充正文。
- **实物预算**：记录材料、加工、标准件和电控等预留/已付金额，向模型传递余额摘要。
- **工程记忆与上下文**：历史压缩、关联检索、工程记忆锁定、参数变更影响提示和版本回退。
- **运动与受力分析**：本地运动学采样、名义受力/反力初算，生成 CAE 任务卡；随包附带 CAE-Agent-Hub 的 Adams、Abaqus、CalculiX 技能。
- **教材检索**：本地建 SQLite 索引，按步骤主题检索 PDF 文字层、目录和手动标注。
- **成果输出**：交互式三维示意、SVG 简图、计算表格、Word 说明书、PPTX、DXF 底图、
  WebM 演示视频和 SolidWorks/AutoCAD 自动化脚本。
- **独立桌面窗口**：Windows Forms + WebView2，不依赖普通 Edge 应用窗口。

详细操作说明见 [docs/详细说明.md](docs/详细说明.md)。

测试项目从立项到答辩的完整成果、运动分析和力学分析过程截图见
[docs/测试成果.md](docs/测试成果.md)。

仓库附带一个不依赖 API Key 的合成示例项目：[examples/small-gear-demo](examples/small-gear-demo)。

## 下载与运行

发布包请从本仓库的 **Releases** 页面下载，例如：

```text
MechStudio-0.8-Windows-x64.zip
```

测试项目全流程成果包：

```text
MechStudio-0.8-test-results.zip
```

完整解压后运行 `MechStudio.exe`。请保留同目录下的：

```text
_internal/
desktop/
bundled_skills/
```

运行要求：

- Windows 10/11 x64；
- Microsoft Edge WebView2 Evergreen Runtime；
- 原生 SolidWorks/AutoCAD 脚本执行前，需本机安装相应软件和 Python 依赖。

Windows 桌面窗口使用 WebView2。任务管理器中出现 `msedgewebview2.exe`
属于嵌入控件正常行为，并不代表打开了普通 Edge 浏览器。

## 快速开始

1. 点击「＋ 新建」，填写课题名称、设计思路和额外要求。
2. 选择课程设计/毕业设计和 L1–L5 复杂度，或自定义流程。
3. 添加任务书、教材与参考资料，选择读取方式（视觉读图、整份原件、文字摘录或停用）。
4. 在「模型与 Key」配置 OpenAI 兼容接口；可以统一配置，也可以按步骤分别配置。
5. 首次调用前检查项目权限和上下文容量，确认后开始生成。
6. 「运动与受力分析」离线也可生成运动采样、受力初算与 CAE 任务卡；真实 Adams/Abaqus/CalculiX 求解需要本机软件、许可证或 MCP 桥接。
7. 每一步都会保留独立版本；可在「步骤记录」中查看回复、打开成果或回退参数。

## 模型配置

本软件使用 OpenAI 兼容的 Chat Completions 接口。常见接口地址形如：

```text
https://api.openai.com/v1
```

也可以填写完整的 `/chat/completions` 地址。模型和 Key 的配置保存在当前窗口内存中，
不会写入项目文件。使用在线模型前，请确认你有权把项目内容发送给对应的服务商。

支持：

- 全局共享一个模型；
- 每个步骤选择不同模型；
- 流式/非流式输出；
- 每个模型独立的上下文窗口、输出预留和自动压缩阈值。

## 数据与隐私

- 默认离线运行；只有用户确认后才向模型服务发送必要资料。
- API Key 不写入项目、不写入源码；关闭窗口后需要重新填写。
- 项目数据目录包含 `projects/`、`skills/` 和 `WindowProfile/`，默认位于程序旁的
  `UserData/`，也可通过环境变量 `MECH_HOME` 指定。
- 项目目录包含 `project.json`、原件副本、说明书模板、生成成果和教材索引
  `books.sqlite3`。教材索引为明文文件，请妥善保护。
- 权限按项目、模型地址、步骤、资料、图片、技能、记忆和输出目录确认；范围变化时重新核对。
- 不要把 `UserData/`、个人项目、教材、Key 或截图推到 GitHub。

## 从源码运行

需要 Python 3.10+（推荐 Windows x64 Python 3.12）。

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

# 首次构建桌面窗口：下载固定版本 WebView2 SDK 并调用 .NET Framework csc 编译
.venv\Scripts\python desktop\build_host.py

.venv\Scripts\python app.py
```

如果只需要运行本地 Web 服务进行开发测试，可以加 `--test`，它会写出
`test.url.txt` 供自动化测试使用；正常启动使用独立 WebView2 窗口。

### 打包 Windows 桌面版

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python desktop\build_host.py
cmd /c build.cmd
```

产物位于：

```text
dist/MechStudio/MechStudio.exe
```

`desktop/bin/` 是构建生成物，默认不提交 Git；发布时由构建流程生成，或放入
GitHub Releases 资产中。

## 测试

基础测试（临时目录、本地模拟接口，不访问真实 API）：

```powershell
.venv\Scripts\python -m unittest discover -s . -p "test_*.py"
```

部分 UI 测试需要本机 Edge/Chromium 与 Playwright：

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:TEST_BOOKS_UI = "1"
.venv\Scripts\python -m unittest discover -s . -p "test_*.py"

# 针对已构建 EXE 的桌面回归
.venv\Scripts\python test_v07.py dist\MechStudio\MechStudio.exe
.venv\Scripts\python test_desktop.py dist\MechStudio\MechStudio.exe
.venv\Scripts\python test_ui.py dist\MechStudio\MechStudio.exe
```

个别测试使用环境变量指定合成/临时测试文件；不要用真实个人资料运行 UI 测试。

## 项目结构

```text
app.py / app.js / index.html    本地服务与工作台界面
engine.py / engineering.py      模型调用、计算与流程引擎
mechanics.py                    运动学采样、名义受力初算与 CAE 任务卡
memory.py / context_manager.py 工程记忆、参数保护与上下文预算
books.py                        教材索引与检索
materials.py / constraints.py  原件、PDF、图片和权限检查
desktop/                        WebView2 桌面窗口源码与构建脚本
bundled_skills/                 随包基础 Skill 与许可证
  CAE-Agent-Hub/                随包 Adams / Abaqus / CalculiX 技能子集（MIT）
docs/                           详细使用说明
examples/                       不需 API Key 的示例项目
licenses/                       Python 依赖许可证原文
test_*.py                       回归测试
```

## 已知限制

- 自由课题离线模式主要生成任务单、工作表和复核清单，不会凭空生成任意机构 CAD。
- 参数化三维预览目前覆盖分送料、曲柄滑块、齿轮减速、带式输送等教学模板；
  真实 SolidWorks 原生建模与 DXF 发布仍需本机软件和人工验证。
- 教材检索依赖文字层/目录/手动标注；纯扫描页需要视觉读图，OCR 需要本机额外组件。
- 上下文 Token 和图片成本是本地估算，实际额度、计费和图片计量以模型服务商为准。
- 运动与受力分析首先是解析初算和任务规划，不是自动运行的 Adams/Abaqus FEA；随包 CAE 技能需要本机求解器/MCP 与许可证才能执行。
- 当前没有自动付费摘要模型、自动跨步骤重算或自动发布到 GitHub。
- 代码未做代码签名；其他电脑首次运行可能出现 Windows SmartScreen 提示。

## 许可证与贡献

本项目原创代码和文档采用 [MIT License](LICENSE)。

随包机械技能和第三方 Python/WebView2 组件保留各自许可，详见
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)、`bundled_skills/*/LICENSE`、
`desktop/LICENSE-WebView2.txt`、`desktop/NOTICE-WebView2.txt` 和 `licenses/`。

安全报告方式见 [SECURITY.md](SECURITY.md)，变更记录见 [CHANGELOG.md](CHANGELOG.md)；
参与开发请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。
