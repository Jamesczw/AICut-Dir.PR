"""Windows per-user discovery. Never accept an executable path from HTTP."""
import subprocess as sp,os,sys,time,threading,shutil,tempfile
from pathlib import Path
from importlib.util import find_spec
ps=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
home=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'AIcutDirector'
hint=home/'codex-location.txt'
mutex=threading.RLock()
cached=None
source=''
stamp=0
def shell(code,timeout=8):
 r=sp.run([str(ps),'-NoProfile','-NonInteractive','-STA','-Command','[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);'+code],capture_output=True,timeout=timeout,creationflags=sp.CREATE_NO_WINDOW)
 return r.stdout.decode('utf8','replace').strip().splitlines() if not r.returncode else []
def registered():
 try:return shell("Get-AppxPackage -Name OpenAI.Codex | Sort-Object {[version]$_.Version} -Descending | ForEach-Object {Join-Path $_.InstallLocation 'app\\resources\\codex.exe'}")
 except (OSError,sp.TimeoutExpired):return []
def valid(p):
 try:return p.is_absolute() and p.drive.endswith(':') and p.name.lower()=='codex.exe' and p.is_file()
 except (ValueError,OSError):return False
def reset():
 global cached,source
 with mutex:cached=None;source=''
def discover(bad=None):
 global cached,stamp,source
 with mutex:
  if not bad and cached and valid(cached) and time.monotonic()-stamp<300:return str(cached)
  local=home.parent
  for turn in range(2):
   paths=[('Windows 应用包',Path(k)) for k in registered()]
   if hint.is_file():
    try:paths.insert(0,('手动指定',Path(hint.read_text('utf8').strip())))
    except (UnicodeError,OSError):pass
   paths.append(('启动环境',Path(os.getenv('AI_CUT_CODEX_EXE',''))))
   paths.extend(('系统 PATH',Path(v.strip('"'))/'codex.exe') for v in os.getenv('PATH','').split(os.pathsep))
   paths.extend(('本机安装',local/p) for p in ['Programs/Codex/resources/codex.exe','Microsoft/WindowsApps/codex.exe'])
   for label,p in paths:
    if valid(p) and (not bad or p!=Path(bad)):
     cached=p;source=label;stamp=time.monotonic();return str(p)
   if not turn:time.sleep(.4)
  raise FileNotFoundError('未找到可用的 Agent CLI')
def choose():
 lines=shell("""Add-Type -AssemblyName System.Windows.Forms
 $f=New-Object Windows.Forms.OpenFileDialog
 $f.Filter='Agent CLI|codex.exe'
 $f.Title='选择受信任的 Agent CLI（将运行所选文件）'
 if($f.ShowDialog() -eq 'OK' -and [IO.Path]::GetFileName($f.FileName) -eq 'codex.exe'){
 if([Windows.Forms.MessageBox]::Show(('仅在确认来自可信安装时继续。运行 '+$f.FileName+' ?'),'AiDir.Cut studioPR','YesNo') -eq 'Yes'){$f.FileName}}""",120)
 if not lines:return False
 p=Path(lines[-1])
 if not valid(p):raise ValueError('请指定受支持的本地 Agent 程序')
 import astra
 with tempfile.TemporaryDirectory() as tmp:
  if astra.method(str(p),astra.chat_env(),tmp) not in ('ready','signed_out'):raise ValueError('无法验证该 CLI，请检查安装和登录方式')
 home.mkdir(exist_ok=True,parents=True);hint.write_text(str(p),'utf8');reset();return True
def node(base):
 paths=[Path(sys.executable).parents[1]/'node/bin/node.exe']
 try:paths.append(Path((base/'node-path.txt').read_text('utf-8-sig').strip()))
 except OSError:pass
 paths.append(Path(shutil.which('node.exe') or ''))
 return next((p for p in paths if p.is_absolute() and p.name.lower()=='node.exe' and p.is_file()),Path())
def audit(tools):
 import voiceclone
 from types import SimpleNamespace
 pr=Path(os.environ['APPDATA'])/'AIcutDirector/premiere.txt'
 base=tools/'motion'
 edge=any((Path(os.environ[k])/'Microsoft/Edge/Application/msedge.exe').is_file() for k in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA') if k in os.environ)
 rows={'Python '+sys.version.split()[0]:Path(sys.executable).is_file() and sys.version_info>=(3,11),
 'Premiere 绑定':pr.exists() and Path(pr.read_text('utf-8-sig').strip()).is_file(),
 'Node.js':node(base).is_file(),'Edge':edge,'FFmpeg':bool(shutil.which('ffmpeg') or list((tools/'imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))),
 'Vosk 中文完整版 0.22':all((tools/'speech/vosk-model-cn-0.22'/f).is_file() for f in ['am/final.mdl','conf/model.conf','graph/HCLG.fst']) and (tools/'speech/vosk').is_dir(),
 'Qwen3-TTS 1.7B Base':voiceclone.ready(SimpleNamespace(tools=tools)),
 'HyperFrames':all((base/'node_modules'/f).exists() for f in ('hyperframes/dist/hyperframe.runtime.iife.js','playwright-core/package.json','gsap/dist/gsap.min.js')),
 'Three.js':(tools/'particles/node_modules/three/build/three.module.min.js').is_file()}
 rows.update({m:find_spec(m)!=None for m in ('numpy','PIL','openpyxl')})
 return rows
