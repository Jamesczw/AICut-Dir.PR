# AiDir.Cut studioPR

## 当前 Agent 接入规则

默认将本次部署的主 Agent 绑定到 Premiere 扩展。安装、更新和自检均显式传入同一个 `--agent` 标识。不要根据机器上装了哪个应用猜测当前 Agent，也不因发现其他账号而切换。用户明确指定时遵从用户选择。此规则适用于下文和所有参考文档，产品名、登录和专用工具示例仅对相应后端有效。

- 先读[接入约定](references/agents.md)，由当前 Agent 确认自己的调用接口、登录与技能安装目录。内置标识为 `codex` 和 `claude`。其他 Agent 使用自身标识和可信本地适配器。若当前 Agent 有官方非交互接口但没有适配器，由部署 Agent 按约定在本机配置并隔离验证，不下载未审核的程序，不新增模型或索取密钥。
- 将身份和适配器参数同时传给检测与安装命令。检查登录、剪辑决策、看图、对话跳转、生图与动图能力并如实说明。无接口时保留当前 Agent，说明缺项，可在原对话独立使用。不得假装已连通、自动改用其他 Agent 或消耗其他账号额度。
- 支持对话跳转才自动绑定、回到同一工程对话。不支持时保留回传任务，将指令复制到当前 Agent 对话。外部 Agent 用 `AI_CUT_AGENT_THREAD` 标识原对话，不能用其他后端的会话 ID。无额度比例时展示请求次数和手动暂停，不承诺百分比自动暂停。
- 完整安装后在无任务时重启本机审片服务，核对 /health 版本和 /account 状态，刷新面板。保留当前工程、序列、绑定、历史素材和源码。仅安装 Skill 时不改面板绑定。


## 部署与环境检查（Agent 执行）

用户要求安装、重装、更新或排查安装条件时，先阅读 [安装说明](安装说明.md)。请在 Agent 当前对话中反馈检测结果、具体问题、可执行的解决方案和最终安装模式。部署期间不启动 Premiere、不写入工程、不调用生成模型。

1. 在解压目录运行 `bridge\runtime.cmd --check-install --json`。只读检查 Windows 下 Python、剪辑依赖、Agent 登录、FFmpeg、Premiere 程序及 CEP 引擎的真实版本。桌面运行时不可用时，检测系统 Python 3.11+，可用 `python -B bridge/setup_director.py --check-install --json` 检查。说明缺少的依赖和受影响的功能，不把可选工具缺失说成整个 Skill 无法使用。
2. 默认选兼容的 25.x + CEP 12。多版本时报告选中的版本和路径，优先遵守用户指定的路径。正常时执行 `bridge\runtime.cmd --install --non-interactive`。未登录时按当前 Agent 的官方方式授权，勿读取、复制或索取登录凭据。
3. 没找到时说明“未检测到 Premiere Pro，可能未安装或位于自定义目录”。让用户在对话中选择提供安装文件夹或 Adobe Premiere Pro.exe 路径、仅装 Skill、取消。不得自行猜测路径或默认跳过面板。收到路径后用 `--check-install --json --premiere "路径"` 复检，成功后用 `--install --non-interactive --premiere "路径"` 继续，不必重复询问。将路径作为独立参数传入，不执行用户提供的字符串。
4. 版本不匹配时，先寻找已安装的受支持版本。若只有 24.x 或 26.x 且检测到 CEP 12，可解释风险后由用户选择试装，明确同意后指定完整路径并追加 `--compat`。只调整本机 CEP 清单。缺少匹配的 CEP 时，建议核对目录、通过 Creative Cloud 修复或安装受支持版本，或仅装 Skill。不可擅改 Adobe 安装、注册表或签名设置。
5. 用户选择独立模式时运行 `bridge\runtime.cmd --install --skill-only --non-interactive`，不建立 Premiere 工作区或写入 CEP 目录。安装后检查 Skill 文件，完整模式另核对本机清单和程序绑定。报告尚未实机验证的项目。
6. 使用时遵守用户指定模式。若本机 `%LOCALAPPDATA%\AIcutDirector\install-mode.txt` 为 `skill-only`，直接在 Agent 中按脚本、素材和授权做分镜、选段、声音设计、字幕及 FFmpeg 渲染，交付本地文件。不要强制要求新建 Premiere 序列、打开面板、通过 MCP 读写或完成面板审批。没有可用渲染工具时先交付剪辑表并说明缺项。以后可重新部署面板。
