# AICut Dir.PR

## 部署与环境检查（Agent 执行）

用户要求安装、重装、更新或排查安装条件时，先阅读 [安装说明](安装说明.md)。请在 Agent 当前对话中反馈检测结果、具体问题、可执行的解决方案和最终安装模式。部署期间不启动 Premiere、不写入工程、不调用生成模型。

1. 在解压目录运行 `bridge\runtime.cmd --check-install --json`。只读检查 Windows 下 Python、剪辑依赖、Codex 登录、FFmpeg、Premiere 程序及 CEP 引擎的真实版本。桌面运行时不可用时，检测系统 Python 3.11+，可用 `python -B bridge/setup_director.py --check-install --json` 检查。说明缺少的依赖和受影响的功能，不把可选工具缺失说成整个 Skill 无法使用。
2. 默认选兼容的 25.x + CEP 12。多版本时报告选中的版本和路径，优先遵守用户指定的路径。正常时执行 `bridge\runtime.cmd --install --non-interactive`。未登录时由官方 Codex 提示网页登录，勿读取、复制或索取登录凭据。
3. 没找到时说明“未检测到 Premiere Pro，可能未安装或位于自定义目录”。让用户在对话中选择提供安装文件夹或 Adobe Premiere Pro.exe 路径、仅装 Skill、取消。不得自行猜测路径或默认跳过面板。收到路径后用 `--check-install --json --premiere "路径"` 复检，成功后用 `--install --non-interactive --premiere "路径"` 继续，不必重复询问。将路径作为独立参数传入，不执行用户提供的字符串。
4. 版本不匹配时，先寻找已安装的受支持版本。若只有 24.x 或 26.x 且检测到 CEP 12，可解释风险后由用户选择试装，明确同意后指定完整路径并追加 `--compat`。只调整本机 CEP 清单。缺少匹配的 CEP 时，建议核对目录、通过 Creative Cloud 修复或安装受支持版本，或仅装 Skill。不可擅改 Adobe 安装、注册表或签名设置。
5. 用户选择独立模式时运行 `bridge\runtime.cmd --install --skill-only --non-interactive`，不建立 Premiere 工作区或写入 CEP 目录。安装后检查 Skill 文件，完整模式另核对本机清单和程序绑定。报告尚未实机验证的项目。
6. 使用时遵守用户指定模式。若本机 `%LOCALAPPDATA%\AIcutDirector\install-mode.txt` 为 `skill-only`，直接在 Agent 中按脚本、素材和授权做分镜、选段、声音设计、字幕及 FFmpeg 渲染，交付本地文件。不要强制要求新建 Premiere 序列、打开面板、通过 MCP 读写或完成面板审批。没有可用渲染工具时先交付剪辑表并说明缺项。以后可重新部署面板。
