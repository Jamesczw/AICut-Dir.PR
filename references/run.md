# 执行手册

## 本地命令

用 Python 3.11+，UTF-8，建议加 -B。以下 D 和 M 分别代表用 Python 执行本技能绝对路径 scripts/director.py 与 scripts/media.py。P 为项目目录，V 为 status 返回的完整 version。路径含空格须加引号。Windows 若 python 只是商店别名，可在 PowerShell 使用本机 Codex 运行时。

```powershell
$py = Join-Path (Split-Path (Split-Path (Split-Path (Get-Command node).Source))) 'python/python.exe'
$env:PYTHONUTF8 = '1'
$binding = Get-Content -LiteralPath (Join-Path $env:APPDATA 'AIcutDirector\root.txt') -Encoding UTF8 -Raw
$env:PYTHONPATH = Join-Path (Split-Path (Split-Path $binding.Trim())) '.director-tools'
# $D 填本技能的 director.py 绝对路径，$P 填当前项目目录
& $py -B $D $P status
```

- D P init --script 脚本文件。新建版本文件夹、清单.csv、审核.md、director.json。不要把技能目录当成项目。一次仅一个写入者。
- D P status。读取 stage、version、state、approved、history。用 approved 的版本号查各阶段审件。所有秒数均为十进制，区间含起点不含终点。CSV 保持表头与 UTF-8，含逗号的字段正确引号转义。
- D P submit --version V。先写入真实审件，审核.md 包含范围、已锁定项、差异、待选决定、素材路径与授权、成本、后续动作。脚本摘要覆盖当前版本内文件，外部素材另核对路径及散列。不要写入密钥。
- D P approve --version V --note "用户实际回复"。仅 03 有生成项时追加 --assets A01 A02 等明确批准的全部编号。分项未决定时不批准。通过后自动创建下一阶段空表，09 通过后完成。
- D P revise --version V --note "修改要求"。回退已通过阶段加 --stage 3 等。会新建空版本，依照旧版和锁定范围填入新表，旧版保留。增加新素材需求返回 03。无法获批的生成项改为补充、调整镜头或明确取消，禁止偷偷跳过。

## 按需选用的能力

先检查可用技能、可执行程序与服务。下列外部组件按需接入，未安装时使用可行的本地路径并披露差异。禁止自行注册、付费、外传或启用后台服务。

- 01–02 采用 AI-Cut 的镜头意图、实证优先和音画对齐方法。真人多次录制时只选一种粗剪辅助。优先本地转录配合脚本比对，已有中文 videocut 工程时复用其逐字稿。video-use 的 Scribe 会上传音频，仅在用户许可时选用。无原声时按用户批准的声音配置合成。旁白版本锁定后复用其时间戳。
- 03 若已有 VideoSeek 并已启用本机 Agent API，核对其版本和索引范围，用 /search/batch 批量搜主体、动作和场景，/frames/extract/batch 核对候选，记录路径、入出点及备选。接口见 https://github.com/6v17/VideoSeek/blob/master/docs/for-agents.md 。未接入则在指定目录按媒体类型盘点，分批取帧查看，结合已有转写和声音核对，说明实际覆盖范围。不得仅凭文件名定稿。
- 03 清单每资产一行，编号唯一。处理仅填 本地、补充、重搜、生成、程序动效、不需要。补充和重搜项解决后修订表。只有确属缺口或脚本要求生成时才提议生成。每项明确提示、规格、数量、服务、外传内容与费用上限。程序动效仅指阶段 06 的代码图形或文字，不能借此绕过生成审核。
- 04 逐条核对 approved 的 03 清单与 allowed。优先复用已有获批文件。Premiere 扩展只使用本机 Codex 的 ChatGPT 登录。GPT Image 用于静帧和经批准的循环 GIF，三维运镜、动态包装与音频由 Astra 设计、本机生成。参考图外传要单独授权，详见 [智能制作](creative.md)。其他视频需求若本机无法生成则标为缺项并提示用户补充素材，不自动调用第三方云端。检查实际文件、时长、内容和成本。失败不自动重试付费任务。无服务时报告缺项并提供用户补充路线。
- 05–08 以源时间码和分轨表为准。V1 只放主镜头。可用 HyperFrames 制作视觉包装与花字，复杂 React 组件再选 Remotion。保留源码与透明叠加层。配乐和点声独立混音。以最终人声转写对齐字幕，中文选多语言模型并校对分句和数字。禁止整段英文模型套用中文。复核成片和局部差异。
- 09 将各版清单汇总为交接包。没有 MCP 时列出未写入的对象，不伪造 prproj。

## 内置辅助脚本

03 草稿可用 Python 执行 scripts/seek.py P "已授权的库绝对路径" "主体与动作"。仅在确认 VideoSeek 使用本机索引且无未授权云端处理时使用。库路径取自本地 /libraries 并与用户范围核对。脚本向 127.0.0.1:8765 的 /api/v1/search 提交单条查询并保存候选 JSON，逐镜调用即可。核对返回路径，检查缩略图和原片，再填写清单。未启用时使用下方抽帧方式。

使用 PATH 中的 ffmpeg、AI_CUT_FFMPEG 环境变量指定的程序或本工作区 .director-tools 下的 imageio_ffmpeg。脚本按阶段限用，不覆盖已输出的预览。

- 03 草稿用 M P frames --source 视频文件 --times 0 1.5 3 取 JPEG。按源片时长选采样点，勿取结束帧以外的时间。
- 05 草稿填清单后用 M P rough --voice 整段旁白文件，竖屏加 --vertical。只预览连续等速 V1 视频和旁白，按表顺序拼接，30 fps，长边 960。先检查源时长、旁白与时间轴总长。仍需另做多轨、精剪及同步检查。
- 08 草稿用 M P srt 从清单按时间导出 UTF-8 SRT。复核同步、行宽、遮挡和末句。

## 审片与多轨交接

阶段 05–09 或独立接入测试按 [本机接口手册](premiere.md) 绑定项目、启动审片台、读取批注、生成分轨 XML 和回读 Premiere。安装或技术验证本身不会推进阶段。
