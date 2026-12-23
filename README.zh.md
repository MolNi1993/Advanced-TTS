<p align="center">
  <img src="docs/icon.png" width="112" alt="Advanced TTS 应用图标">
</p>

<h1 align="center">Advanced TTS</h1>

<p align="center">
  <b>在 Windows 和 Linux 上，用自己的显卡在本地把文本和文档转换成自然语音 MP3</b><br>
  TXT、PDF（含 OCR）、DOC、DOCX、Samsung Notes · 朗读和界面均支持 11 种语言 · 安卓远程控制 · 完全离线
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/License-AGPL--3.0-blue"></a>
  <img alt="Windows 10/11 x64" src="https://img.shields.io/badge/Windows-10%2F11%20x64-0078D4">
  <img alt="Linux x64" src="https://img.shields.io/badge/Linux-x64-FCC624">
  <a href="../../releases/latest"><img alt="Version 4.0.0" src="https://img.shields.io/badge/Version-4.0.0-success"></a>
  <img alt="Internet: model download only" src="https://img.shields.io/badge/Internet-model%20download%20only-lightgrey">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <a href="README.ru.md">Русский</a> ·
  <b>中文</b> ·
  <a href="README.hi.md">हिन्दी</a>
</p>

---

Advanced TTS 使用 AI 语音模型朗读文本和整份文档，并把结果保存为 MP3 文件。一切都在**本地**运行：语音合成由
NVIDIA 显卡完成，没有云服务，也没有遥测。只有第一次下载 TTS 运行时和模型时才需要联网。

这个应用专为**长文本**设计：它会把文档拆分成合理的片段，按段落（必要时按句子）判断应该用十一种语言中的哪一种朗读，
把数字、日期和缩写读成文字，最后把各片段拼接成一个没有杂音、没有空隙、音量平稳的 MP3。

**下载：** Windows 安装程序在 [Releases 页面](../../releases/latest)，Linux 的 AppImage 和 .deb 软件包在 [v4.0.0-linux](../../releases/tag/v4.0.0-linux) 版本中。需要 64 位 Windows 11 或 10，或 64 位 Linux 桌面；建议使用显存不少于 8 GB 的 NVIDIA 显卡。

## 截图

![转换过程中的主窗口](docs/images/zh/main-dark.png)

| 主窗口（浅色） | 直接输入文本（深色） |
|---|---|
| ![主窗口（浅色）](docs/images/zh/main-light.png) | ![直接输入文本（深色）](docs/images/zh/text-input.png) |

| 用手机远程访问 | 模型管理器 |
|---|---|
| ![用手机远程访问](docs/images/zh/remote.png) | ![模型管理器](docs/images/zh/models.png) |

| 设置：界面语言 | 发音词典与实时测试 |
|---|---|
| ![设置：界面语言](docs/images/zh/settings.png) | ![发音词典与实时测试](docs/images/zh/pronunciation.png) |

| 首次启动时选择语言 | 阿拉伯语（从右向左） |
|---|---|
| ![首次启动时选择语言](docs/images/zh/first-start.png) | ![阿拉伯语（从右向左）](docs/images/ar/main-light.png) |

| Linux 上的主窗口 | Linux 上的远程访问 |
|---|---|
| ![Linux 上的主窗口](docs/images/zh/linux-main.png) | ![Linux 上的远程访问](docs/images/zh/linux-remote.png) |

> 截图由 `scripts/screenshots.py` 在 Windows 11 上（最后两张在 Linux 上）直接从界面生成，使用虚构的示例文件、路径和地址，不含任何真实数据。

## 目录

- [功能](#功能)
- [性能](#性能)
- [安装](#安装)
- [Linux](#linux)
- [使用方法](#使用方法)
- [界面语言](#界面语言)
- [隐私与调试日志](#隐私与调试日志)
- [技术实现](#技术实现)
- [从源代码构建](#从源代码构建)
- [项目结构](#项目结构)
- [许可证与第三方组件](#许可证与第三方组件)
- [已知限制](#已知限制)

## 功能

**输入**
- 用于直接输入的大文本框，文件名可自由指定
- 单个文件、多选、整个文件夹（可包含子文件夹）、拖放
- **TXT**：自动识别 UTF-8（带或不带 BOM）、UTF-16 和 Windows 代码页（cp1252、cp850 等）
- **DOCX**：按阅读顺序读取标题、段落、列表、表格和文本框
- **DOC**：通过后台的 LibreOffice 处理（无需 Microsoft Word；应用可以在没有管理员权限的情况下自行部署 LibreOffice）
- **PDF**：使用 PyMuPDF，支持分栏识别、去除页眉页脚和页码、按字号识别标题；没有文字层的页面使用**离线 OCR**
  （Tesseract，支持全部十一种语言，逐页识别文字和语言）读取
- **Samsung Notes（SDOCX）**：自带解析器，支持键入文本、表格和代码块；手写内容在本地渲染后用 OCR 识别；
  已锁定或损坏的笔记会被拒绝并给出明确提示

**文本**
- 转换前可预览和编辑；以 `# ` 开头的行视为标题
- 可选的清理功能（空格、空行、PDF 断字、句子内部的换行）；原始文件绝不会被修改
- **支持 11 种语言朗读：**德语、英语、法语、西班牙语、葡萄牙语、俄语、中文（普通话）、印地语、阿拉伯语、孟加拉语和乌尔都语——
  按段落自动判断，混合段落则按句子判断，也可以固定为一种语言
- 按语言规范化：“3.10.2026” → “dritter Oktober zweitausendsechsundzwanzig”、“14:30 Uhr”、“12,50 €”、
  “87,5 %”、“z. B.”、“km/h”……以及 “$42.50” → “forty-two dollars and fifty cents”
- **发音词典**：可为所有语言或某一种语言设置规则，并支持实时测试（例如 `ADV` → “A De Fau”）

**音色与输出**
- 每种语言可单独选择音色：四个内置 Qwen3-TTS 音色（德语：Lena 和 Jonas；英语：Emma 和 Daniel）、八个能说全部十一种语言的
  Libra-TTS 音色、CustomVoice 模型的内置说话人，以及作为快速 CPU 备选方案的 Piper
- 点击“▶”试听音色；也可以用一段 5–15 秒的参考录音克隆自己的声音
- 语速、比特率 128/192/256/320 kbit/s、MP3 质量、可选的响度标准化
- 输出文件夹可自选，也可放在源文件旁边；文件已存在时：追加序号、覆盖或跳过
- 拆分方式：每个文档一个 MP3、按标题、每 X 分钟或每 X 个字符

**长文本与队列**
- 分块顺序为 段落 → 句子 → 标点 → 万不得已才在词边界处切分；句子、段落和标题使用各自独立的停顿
- 无缝拼接（去除静音、电平匹配、淡入淡出），中间文件无损，最后才生成 MP3
- 队列显示状态、识别出的语言、以真实文本片段计的进度（“37 / 112”）、预计音频时长和结果；
  另有总体进度、已用时间和剩余时间
- 暂停、继续、取消当前文件、全部取消——已完成的 MP3 会保留；单个文件出错不会中断整批任务

**运行与操作**
- 最小化或在通知区域中继续工作；转换期间误关闭窗口会被拦截
- GPU 检测并显示显卡、显存、设备和精度；显存不足时自动改用更小的批次
- 浅色、深色或跟随系统的主题；适应窄屏和竖屏
- **界面支持 11 种语言**（首次启动时选择）；阿拉伯语和乌尔都语从右向左显示
- 模型管理器：引导式下载、进度、存放位置、删除和切换模型
- 每次启动生成详细的**调试日志**——不含文档内容，也不含个人路径

**用手机远程访问**
- 安卓应用 [Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote)：发送文件和文本、控制转换、更改音色和语速、收听或下载 MP3 文件
- 在家直接通过 Wi-Fi，外出时通过 Tailscale（无需端口转发）
- 连接加密，仅限通过二维码配对的设备，默认关闭（[详细说明，英语](docs/REMOTE-ACCESS.md)）

## 性能

在 Windows 11 和 NVIDIA GeForce RTX 3090（24 GB）上测得：

| | 数值 |
|---|---|
| Qwen3-TTS 1.7B 速度（bf16，CUDA Graphs） | 约为实时速度的 2.5–3 倍（14,133 个字符 → 851 秒音频，耗时 283 秒） |
| Libra-TTS 速度（bf16） | 全部 11 种语言均约为实时速度的 5 倍 |
| 显存 | 约 4.3 GB（Base）或 8.5 GB（Base + CustomVoice）；Libra-TTS 1.6 GB |
| 模型加载 | 6–16 秒，每次会话一次 |
| Qwen3-TTS 完整性（用 Whisper 检查） | 词错误率 4.5–6.3 %，没有缺失片段，0 处杂音，0 处多余停顿 |
| Libra-TTS 可懂度（语音识别的字符错误率） | 德语、英语、法语、西班牙语、葡萄牙语、俄语 0–0.4 %；阿拉伯语 0–5.3 %；中文 3.6 %；印地语 1.4–5.6 %；孟加拉语 2.8–5.2 %；乌尔都语 1.4–5.7 % |

全部测量结果和测试结果（德语）：[`docs/TESTBERICHT.md`](docs/TESTBERICHT.md)。

## 安装

安装程序 **`Advanced-TTS-v4.0.0-Setup.exe`** 在 [Releases 页面](../../releases/latest)。无需管理员权限，安装到
`%LOCALAPPDATA%\Programs\Advanced TTS`，并创建开始菜单快捷方式（可选桌面快捷方式）。

首次启动时会打开**模型管理器**。点击“安装推荐组件”会下载以下内容（显示模型、大小、进度和目标位置）：

- TTS 运行时（Python 3.12 + 支持 CUDA 12.8 的 PyTorch 2.8），约 3.5 GB
- Qwen3-TTS 1.7B Base，约 4.3 GB
- Libra-TTS，约 1 GB（朗读印地语、阿拉伯语、孟加拉语和乌尔都语，也可以朗读其他所有语言）
- Piper 音色 Thorsten（德语）和 Lessac（英语），各约 110 MB

所有内容都保存在 `%LOCALAPPDATA%\Advanced TTS`；之后应用可以**完全离线**工作。模型不包含在 EXE 中。

**系统要求：** 64 位 Windows 11（或 10）；建议使用显存不少于 8 GB、驱动版本 ≥ 570 的 NVIDIA 显卡；16 GB 内存
（建议 32–64 GB）；约 15–20 GB 可用磁盘空间。没有支持 CUDA 的显卡时，语音合成会在 CPU 上运行（慢得多，
应用会给出提示）；Piper（德语、英语）和 Libra-TTS 就是为这种情况准备的。

SHA-256 校验和在 Release 的 `SHA256SUMS.txt` 中。安装程序没有代码签名，因此 Windows SmartScreen 在首次运行时可能会
要求确认。

**从版本 3 升级：**安装程序会直接就地更新；设置、音色和模型都会保留。首次启动时，应用会提示下载 Libra-TTS。

**从版本 2（“ADV TTS”）或版本 1（“TextToMP3”）升级：** 安装程序会卸载旧程序。首次启动时，应用会接管旧的数据文件夹
（`%LOCALAPPDATA%\ADV TTS (W01)` 或 `%LOCALAPPDATA%\TextToMP3`），包括运行时、模型、自定义音色、设置和发音词典——无需重新下载。

## Linux

Linux 版与 Windows 版具有相同的功能、声音和模型。[v4.0.0-linux](../../releases/tag/v4.0.0-linux) 版本包含两个文件，程序内容相同：

**AppImage**——无需安装，可在 glibc 2.28 或更新的 64 位发行版上运行（Ubuntu、Debian、Linux Mint、Fedora、openSUSE、Arch 等）：

```bash
chmod +x Advanced-TTS-v4.0.0-linux-x86_64.AppImage
./Advanced-TTS-v4.0.0-linux-x86_64.AppImage
```

**.deb 软件包**，适用于 Debian、Ubuntu 和 Linux Mint——带菜单项，并可用“打开方式”打开文档：

```bash
sudo apt install ./Advanced-TTS-v4.0.0-linux-amd64.deb
```

- **显卡：** 使用专有驱动 ≥ 570 的 NVIDIA 显卡。没有时应用在 CPU 上计算；Libra-TTS 和 Piper 适合这种情况。
- **数据**（模型、设置、日志）：`~/.local/share/advanced-tts`
- **`.doc` 文件：** 使用已安装的 LibreOffice；没有时可由模型管理器部署，无需管理员权限。
- **测试情况：** 软件包已在没有显卡的 Ubuntu 24.04 上测试，包括全部十一种语言的 Libra-TTS 以及 Piper。
  在 NVIDIA 显卡上的计算与 Windows 使用相同的代码，但尚未在 Linux 上实际验证——欢迎反馈。

通知区域、防火墙、字体、卸载和故障排除：[`docs/LINUX.md`](docs/LINUX.md)（英文）。

## 使用方法

1. 把文件拖入窗口，或选择“添加文件…”/“添加文件夹…”——也可以在“输入文本”选项卡中粘贴文本。
2. 可以点击“显示文本”，在预览中检查或编辑识别出的文本。
3. 选择语言、TTS 模型和音色；用“▶”试听。
4. 设置输出文件夹、比特率和拆分方式，然后点击**开始**。

模型管理器中的可选项：用于内置说话人的 CustomVoice 模型（4.3 GB），以及用于旧版 `.doc` 文件的 LibreOffice
（无需安装，直接解压）。

**远程控制：** 在手机上安装 [Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote)，在电脑上打开 *工具 → 远程访问（安卓）*，开启后扫描二维码。

| 问题 | 解决办法 |
|---|---|
| “TTS 运行时尚未安装” | 工具 → 模型管理器 → “安装推荐组件” |
| “处理 .doc 文件需要 LibreOffice” | 模型管理器 → 附加组件 → “部署 LibreOffice” |
| 非常慢，系统信息显示“CPU” | 更新 NVIDIA 驱动（≥ 570），重新安装运行时 |
| “显存不足” | 关闭其他使用 GPU 的程序；设置 → GPU 和技术 → 减小批处理大小 |
| 文本顺序错误（PDF）或手写识别有误 | 在文本预览中修正，然后开始 |
| TTS 进程无法启动 | 运行 `Advanced-TTS.exe --selftest-worker`（Linux：`advanced-tts --selftest-worker`）；结果记录在调试日志中 |

## 界面语言

首次启动时，应用会询问界面语言：**英语**、**德语**、**汉语（普通话）**、**印地语**、**西班牙语**、**法语**、
**阿拉伯语（现代标准阿拉伯语）**、**孟加拉语**、**葡萄牙语**、**俄语**和**乌尔都语**。

更改方式：*工具 → 设置 → 常规 → 界面语言*。该列表默认折叠，点击标题即可展开。新语言在重启后生效，应用会
立即提供重启选项。阿拉伯语和乌尔都语从右向左显示；对于中文、印地语和孟加拉语，应用会选用合适的系统字体。

**语音朗读**支持同样的十一种语言，与界面语言无关。如何翻译新文本：
[`docs/UEBERSETZUNG.md`](docs/UEBERSETZUNG.md)（德语）。

## 隐私与调试日志

- 文档和文本只在本地处理；没有云端 TTS，没有遥测。只有当你在模型管理器中主动下载组件时才会联网。
- 每次启动都会在 `%LOCALAPPDATA%\Advanced TTS\logs` 中生成 `Advanced-TTS_YYYY-MM-DD_HH-MM-SS.txt`，
  内容包括应用和 Windows 版本、CPU、GPU、CUDA、显存、模型、文件名、提取步骤、字符数和片段数、耗时、警告和完整的错误信息。
- **不含文档内容。** 用户文件夹、用户名和计算机名会被替换为 `%USERPROFILE%`、`%USERNAME%` 和
  `%COMPUTERNAME%`，因此日志可以放心分享。
- 菜单 *帮助 → 调试日志*：查看、打开、打开所在文件夹、导出、删除旧日志。

## 技术实现

```
Advanced-TTS.exe (PySide6, PyInstaller)           TTS 进程（独立的 Python 3.12 运行时）
├─ 界面、队列、对话框                             ├─ Qwen3-TTS 1.7B，bf16，SDPA，CUDA Graphs
├─ 导入：TXT · DOCX · DOC · PDF · SDOCX + OCR     │  （faster-qwen3-tts），声音克隆
├─ 清理 → 语言检测 → 规范化                       ├─ Libra-TTS 0.3B（全部 11 种语言，GPU 或 CPU）
│                                                 └─ Piper（ONNX，CPU）
├─ 分块 → 合成 ── 通过 stdin/stdout 传输 JSON 行 ──┘
└─ 拼接（RF64 WAV）→ MP3（FFmpeg/LAME）
```

- **两个进程：** 合成期间界面保持流畅；TTS 进程中的 CUDA 错误或显存不足不会拖垮界面，相应片段会重试。
  PyTorch 和 CUDA（数 GB）不在 EXE 中，而是放在单独管理的运行时里。
- **Qwen3-TTS 1.7B**（Apache-2.0），使用 `faster-qwen3-tts` 的 CUDA Graphs；模型每次会话只加载一次。
  对音频时长做合理性检查并重试；显存不足时使用更小的批次。
- **Libra-TTS**（Apache-2.0，3 亿参数）在同一个运行时中运行，负责朗读 Qwen3-TTS 不支持的语言。混合文档中，每种语言由其音色所属的
  模型朗读；显存达到 10 GB 时，两个模型会同时保持加载。
- **语言检测**根据文字（西里尔文、中文、天城文、孟加拉文、阿拉伯文/乌尔都文）判断，拉丁字母语言则使用 py3langid 和常用词匹配；
  **规范化**使用 num2words 以及为 11 种语言分别定制的规则。
- **音频：** 去除静音、电平匹配（±9 dB，峰值 −1 dBFS）、淡入淡出、固定的停顿、无损的 RF64 WAV 中间文件，
  MP3 由 libmp3lame 生成（44.1 kHz，CBR）。
- **翻译：** 使用 `tr()`，以德语为源文本，每种语言一个 JSON 文件；脚本会检查完整性、占位符和遗漏的文本。

详细说明（德语）：[`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) · 模型选择：
[`docs/MODELLE.md`](docs/MODELLE.md) · 测试：[`docs/TESTBERICHT.md`](docs/TESTBERICHT.md)。

## 从源代码构建

Linux 软件包由 `packaging/linux` 中的脚本生成，参见 [`docs/LINUX.md`](docs/LINUX.md#building-from-source)（英文）。Windows 版本：

要求：Windows 11、Python 3.12、[uv](https://docs.astral.sh/uv/)，可选 Inno Setup 6。

```powershell
# 1. 构建环境
uv venv build_env --python 3.12
uv pip install --python build_env\Scripts\python.exe -r requirements-build.txt uv

# 2. 把发布所需的工具（FFmpeg、带 deu/eng 的 Tesseract、uv）放入缓存
#    （事先安装 Tesseract，例如 winget install UB-Mannheim.TesseractOCR）
build_env\Scripts\python.exe packaging\ci\prepare_tools.py ..\toolcache ffmpeg uv tesseract

# 3. 构建发布版（翻译检查、PyInstaller、worker、音色、工具、ZIP）
powershell -ExecutionPolicy Bypass -File packaging\build_release.ps1 -BuildEnv build_env -ToolCache ..\toolcache -Out ..\release

# 4. 安装程序（可选）
powershell -ExecutionPolicy Bypass -File packaging\build_installer.ps1 -BuildEnv build_env -Out ..\release
```

结果：`release\dist\Advanced TTS\Advanced-TTS.exe`、`release\Advanced-TTS-v4.0.0-portable.zip`
和 `release\Advanced-TTS-v4.0.0-Setup.exe`。

其他脚本：`scripts/i18n_extract.py`、`scripts/i18n_check.py`、`scripts/i18n_lint.py`、
`scripts/i18n_ui_scan.py`（翻译），`scripts/screenshots.py`（截图），
`packaging/ci/bench.py`（GPU 测量和 Whisper 检查），`tests/`（测试文档和测试运行；
Samsung Notes 示例由 `tests/fetch_sdocx_samples.py` 下载）。

## 项目结构

```
src/main.py                    入口（Advanced-TTS.exe）
src/advtts/
  i18n/                        界面翻译（以 de 为源，10 个 JSON 文件）
  text/                        导入器、OCR、清理、语言检测、规范化、分块、词典
  tts/                         模型目录、下载、运行时管理、worker 客户端
  audio/                       拼接、MP3 编码
  jobs/                        队列与批处理
  remote/                      远程访问：HTTPS 服务器、配对、防火墙和自动启动（Windows 与 Linux）
  ui/                          PySide6 界面和对话框
worker/ttsworker/              TTS 进程（在 TTS 运行时中运行），引擎：qwen3、libra、piper
worker/libra_tts/              Libra-TTS 的推理代码（Apache-2.0）
assets/                        应用图标、内置音色（参考录音）
packaging/                     PyInstaller 配置、发布脚本、安装程序、CI 辅助文件
packaging/linux/               辅助程序、AppImage 和 .deb 软件包
scripts/                       翻译工具、截图
docs/                          架构、模型、测试报告、翻译、图片
tests/                         测试文档和测试脚本
third_party_bin/               sdocx-cli.exe（GPL-3.0），用于渲染手写的 Samsung 笔记
```

## 许可证与第三方组件

Advanced TTS 是采用 [GNU Affero 通用公共许可证 3.0](LICENSE)（AGPL-3.0）的自由软件：你可以使用、修改和分享它；如果分发修改过的版本，
则必须以相同的许可证公开其源代码。原因在于程序包中包含的 PyMuPDF 本身采用 AGPL-3.0。版本 2.0.0 以 MIT 许可证发布。

模型、音色和随附程序保留各自的许可证——见 [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md)。FFmpeg 和 sdocx-cli 采用 GPL-3.0。
只有可选的 Piper 音色“Lessac”仅限非商业用途，它不包含在程序包中。内置的音色 Lena、Jonas、Emma 和 Daniel 是用
Qwen3-TTS-VoiceDesign 根据文字描述在本地生成的，并不代表真实的人。

## 已知限制

- 印地语、阿拉伯语、孟加拉语和乌尔都语只能由 Libra-TTS 朗读；自己克隆的音色可用于 Qwen3-TTS 支持的七种语言。
- 阿拉伯语和乌尔都语通常不写短元音，模型需要自行推断，遇到生僻词和人名时可能读错。可以用发音词典纠正。
- 手写 OCR（Samsung Notes）本质上容易出错——转换前请在预览中检查文本。
- 版式非常复杂的 PDF，阅读顺序可能与视觉顺序不一致——可以在预览中修正。
- 已锁定的 Samsung 笔记和有密码保护的 PDF 无法读取。
- 更改界面语言需要重启后才会生效。
