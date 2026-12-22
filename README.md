# AICut Dir.PR

**AI-Cut-Director** 是一套用于 Windows 和 Adobe Premiere Pro 2025 的中文剪辑工作流，包含 Codex Skill、Premiere CEP 面板、本地审片服务和 MCP 桥接。适合在 Premiere 中完成初剪、审片和逐镜返修。

[下载 Windows 安装包](https://github.com/Jamesczw/AICut-Dir.PR/releases/latest) · [安装与登录](安装说明.md) · [工作流说明](SKILL.md) · [Premiere 与 MCP](references/premiere.md)

## 选择安装模式

把解压目录交给 Agent，要求“检测这台电脑并部署 AI-Cut-Director”。也可以直接双击 `install.cmd`。

| 模式 | 适用情况 | 操作 |
| --- | --- | --- |
| 自动匹配 | 发现 Premiere 25.x 和 CEP 12 | 默认安装 Skill 和面板 |
| 指定目录 | 软件位于其他盘或自定义目录 | 粘贴安装文件夹或 EXE 路径继续检测 |
| 兼容试装 | 24.x 或 26.x 且有 CEP 12 | 确认可接受未验证的风险后试装 |
| 独立 Skill | 没有 Premiere 或不使用面板 | 双击 `install-skill-only.cmd` |

独立模式在 Agent 中完成分镜、选材、剪辑表和可用的本地媒体处理。导出视频需安装 FFmpeg。面板操作和 Premiere 轨道写入仅限完整模式。

## 从一条新序列开始

1. 准备 Windows 版 Premiere Pro 25.x、CEP 12 和带 Codex CLI 与 Python 运行环境的桌面端。解压发行包，在 `ai-cut-director` 中运行 `install.cmd`，按提示登录。
2. 在 Premiere 的「窗口 → 扩展」打开 **AI Cut Director**。若未连接，启动本地服务并重连。
3. 保存工程，新建空序列。在「Codex 导演」导入脚本，粘贴素材目录，填写时长及风格。先用测试工程验证环境。自动剪辑可以直接写入当前序列，开始前请备份已有剪辑。
4. 在 Premiere 监看初剪。可逐镜替换、补充画面、重配单句、添加音乐和字幕。进入人工精修后，本机该工程的导演入口将锁定。

## 主要能力

| 环节 | 功能 |
| --- | --- |
| 脚本与粗剪 | 台词和动作拆镜、优先编排对白、本地检索、剪点与多轨铺排 |
| 素材与精修 | 原片引用、补充素材、单镜入出点、失败项重试、Codex 候选版本回传 |
| 声音 | 勾选台词配音、分段配乐、击点匹配、对白避让和音频库检索 |
| 包装 | 动画、透明花字、参考效果、SRT 识别进度与字幕轨导入 |
| 交付 | 终稿确认、可选剪辑差异复盘与本地经验库 |

## 安装范围和限制

- 发布包提供源代码及安装脚本。安装器检查 Python 3.11+、NumPy、Pillow 和 openpyxl。媒体处理需另备 FFmpeg。字幕识别需要 Vosk 中文模型，声音克隆需要 GPT-SoVITS。检索、动效和渲染等功能还需按 [接入手册](references/premiere.md) 配置本机工具、模型与相关 Skills。
- 不包含 Adobe 软件、模型权重、运行环境、项目文件、个人素材或登录凭据。未签名 CEP 的加载取决于本机 Adobe 配置。不同桌面版本、账号和模型权限可能影响功能。
- 声音设计使用本地信号分析和 Codex，未集成 CLAP。对节奏、声音类别和情绪的推断需试听确认。图片、视频和音频任务的实际生成能力取决于本机可用工具。
- 本机服务默认使用 `127.0.0.1:18719`。使用 AI 功能可能向 Codex 发送脚本、音频特征、转写、文件名、提示词及抽帧，消耗账号额度。仅处理有权使用和分享的内容，声音克隆需获得授权。
- [素材回传](references/relay.md) · [模板与参考片](references/stylekit.md) · [终稿复盘](references/learning.md)

## 从源码打包

在仓库根目录用 Windows Python 运行 `python -B bridge/setup_director.py --package AICut-Dir.PR-Windows.zip`。打包使用明确的文件清单，不要将本地工作区直接提交到公共仓库。

