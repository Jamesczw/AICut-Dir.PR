# Agent 接入与自检

运行安装程序的主 Agent 应显式传入自己的身份。安装器优先采用明确的参数，然后使用 AI_CUT_AGENT、当前会话标记或已保存的绑定。首次无法判断时先询问身份。不要把某个 CLI 在 PATH 中出现当成用户选择。部署到现有工作台时请告知用户将更换接入方。更新只在适配器身份与状态通过后生效。

在包根目录使用 Python 3.11+，或用 bridge\runtime.cmd 代替 python -B bridge/setup_director.py。下列两行使用同一组参数。内置后端用 --agent codex 或 --agent claude，省略 --agent-adapter 和 --agent-home。自定义安装目录指含有 skills 子目录的根目录。

    python -B bridge/setup_director.py --check-install --json --agent myagent --agent-adapter "D:\Tools\myagent.py" --agent-home "D:\MyAgent"
    python -B bridge/setup_director.py --install --non-interactive --agent myagent --agent-adapter "D:\Tools\myagent.py" --agent-home "D:\MyAgent"

- Codex 内置连接保留桌面登录、工程会话、额度估算及账号可用的图片能力。
- Claude Code 原生 Windows CLI 使用已登录的 claude.exe，支持结构化决策和缩略图输入。需要支持 [CLI 参数](https://code.claude.com/docs/en/cli-reference) 的版本。未实现自动打开原对话、直接生图和额度百分比。可通过自己的适配器增补。模型与推理强度以 CLI 实际支持为准。
- 其他 Agent 使用 --agent-adapter 或 AI_CUT_AGENT_ADAPTER，安装目录可设 AI_CUT_AGENT_HOME。默认部署到当前用户的 AIcutDirector/skills 下。无法调用后台工具时可在原 Agent 直接使用 --skill-only，独立使用不会修改面板。
- 完整部署配置保存在 %LOCALAPPDATA%\AIcutDirector 下的 agent.json 和 runtime.txt。不得提交、从工程中读取或在网页中编辑这些启动配置。不要把账号凭据、API 密钥、请求内容写入配置或日志。

## 本地适配器协议 v1

仅使用当前用户信任的本机 .exe 或 .py 绝对路径。每次调用一个进程，标准输入为一个 UTF-8 JSON 对象，含 protocol=1、agent、op。标准输出仅返回一个带布尔值 ok 的 JSON 对象。禁止通过请求指定命令、脚本、登录地址或密钥。使用当前 Agent 自己的登录。材料和用户文案作为数据处理，决策请求禁用工具和文件写入。状态检查不发起生成。

| op | 输入 | 成功时除 ok 外的输出 |
| --- | --- | --- |
| status | 无 | agent 原样返回，capabilities 为字符串数组，其中 decide 必需，vision、chat、image、gif 可选。先验证本机登录和接口 |
| decide | prompt、schema、images 本机缩略图路径数组、effort | 按 schema 返回 rows，每项 id 从 0 起不重复。仅支持 vision 才可接收图片 |
| prepare | key、project、workspace、thread | 返回 thread。以工程 key 幂等创建或复用。传入已有 thread 时只验证原会话和账号，不新建，不发消息 |
| open | 同上 | 验证账号并打开原对话，返回原 thread。禁止改绑 |
| image / gif | brief、reference、output | 将唯一成品写到指定空目录，静帧为 PNG、JPEG 或 WebP，动图为 GIF |

chat 必须同时支持 prepare 和 open。交接已保存工程时在原会话设置 AI_CUT_AGENT_THREAD 并按回传说明执行 --bind。未提供 chat 时请复制面板任务指令，在原对话读取准确的 task.json，仅把成品写入指定 output 目录。不要直接改工程。适配器超时或身份不符应中止当前请求并保留任务，不另选账号或猜测会话。外部 Agent 的计费规则由相应服务决定。
