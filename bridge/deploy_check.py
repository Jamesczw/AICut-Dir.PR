"""Read-only Windows discovery. Never starts Premiere or changes Adobe settings."""
import json,os,shutil,subprocess as sp,sys
from pathlib import Path
from importlib.util import find_spec

DISCOVER=r"""
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$ErrorActionPreference='SilentlyContinue'
$paths=@()
if($env:AICUT_PR_PATH){
 $paths+= $env:AICUT_PR_PATH
}else{
 $paths+= Get-Content -LiteralPath "$env:APPDATA\AIcutDirector\premiere.txt" -Encoding UTF8 -TotalCount 1
 $paths+= (Get-Process -Name 'Adobe Premiere Pro').Path
 foreach($root in 'HKLM:\SOFTWARE','HKCU:\SOFTWARE','HKLM:\SOFTWARE\WOW6432Node'){
  $paths+= (Get-Item "$root\Microsoft\Windows\CurrentVersion\App Paths\Adobe Premiere Pro.exe").GetValue('')
  $paths+= Get-ItemProperty "$root\Microsoft\Windows\CurrentVersion\Uninstall\*" | Where-Object DisplayName -Like 'Adobe Premiere Pro*' | Select-Object -ExpandProperty InstallLocation
  $paths+= Get-ItemProperty "$root\Adobe\Premiere Pro\*" | Select-Object -ExpandProperty InstallPath
 }
 foreach($drive in [IO.DriveInfo]::GetDrives()){
  if($drive.DriveType -ne 'Fixed' -or !$drive.IsReady){continue}
  foreach($folder in 'Program Files\Adobe','Adobe'){
   $paths+=Get-ChildItem -LiteralPath (Join-Path $drive.RootDirectory.FullName $folder) -Directory -Filter 'Adobe Premiere Pro*' | Select-Object -ExpandProperty FullName
  }
 }
}
foreach($raw in $paths){
 if(!$raw){continue}
 $path=$raw.Trim().Trim('"').Replace('/','\')
 if($path -notmatch '^[A-Za-z]:\\'){continue}
 if(Test-Path -LiteralPath $path -PathType Container){$path=Join-Path $path 'Adobe Premiere Pro.exe'}
 $f=Get-Item -LiteralPath $path
 if(!$f -or $f.Name -ne 'Adobe Premiere Pro.exe' -or $f.VersionInfo.ProductName -notlike '*Premiere Pro*'){continue}
 $engine=Get-Item -LiteralPath (Join-Path $f.DirectoryName 'CEPHtmlEngine\CEPHtmlEngine.exe')
 [pscustomobject]@{path=$f.FullName;version=$f.VersionInfo.ProductVersion;major=[int]$f.VersionInfo.ProductMajorPart;cep=$engine.VersionInfo.ProductVersion;runtime=[int]$engine.VersionInfo.ProductMajorPart} | ConvertTo-Json -Compress
}
exit 0
"""

def discover(path=None):
 env=dict(os.environ,AICUT_PR_PATH=str(path or '').strip().strip('"'))
 if path is not None and not env['AICUT_PR_PATH']:return []
 result=sp.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',DISCOVER],env=env,capture_output=True,timeout=30,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 if result.returncode:raise RuntimeError('无法查询 Windows 软件信息，请检查 PowerShell 权限或选择仅安装 Skill。')
 found={}
 for line in result.stdout.decode('utf-8-sig').splitlines():
  if line.strip():
   row=json.loads(line);found.setdefault(row['path'].casefold(),row)
 return sorted(found.values(),key=lambda r:(rank(r),-r['major']))

def rank(row):
 if row['runtime']!=12:return 2
 if row['major']==25:return 0
 return 1 if row['major'] in (24,26) else 2

def classify(r):
 if rank(r)==0:return '支持自动安装'
 if rank(r)==1:return '可试装，需明确选择；尚未验证此主版本的面板及写轨接口'
 if r['runtime']!=12:return '缺少可确认的 CEP 12。请检查安装目录或通过 Creative Cloud 修复，也可仅安装 Skill'
 return '超出可适配范围。请选择 25.x 或仅安装 Skill'

def manifest(raw,host):
 if rank(host)==2:raise ValueError('主机不兼容')
 if rank(host)==0:return raw
 major=host['major']
 marker=b'Name="PPRO" Version="[25.0,26.0)"'
 if raw.count(marker)!=1:raise ValueError('扩展清单与当前版本不一致')
 return raw.replace(marker,f'Name="PPRO" Version="[{major}.0,{major+1}.0)"'.encode())

def inspect_machine(path=None,only=False):
 from sign_in import gate
 issues=[];hosts=[]
 if not only:
  try:hosts=discover(path)
  except (OSError,ValueError,RuntimeError,sp.TimeoutExpired) as e:issues.append('Premiere 检测失败，请检查路径或 PowerShell。'+str(e)[:85])
 if sys.version_info<(3,11):issues.append('请安装 Python 3.11 或更新版本。')
 missing=[pkg for mod,pkg in [('numpy','numpy'),('PIL','Pillow'),('openpyxl','openpyxl')] if find_spec(mod) is None]
 pointer=Path(os.environ['APPDATA'])/'AIcutDirector/root.txt'
 tools=Path(os.environ['LOCALAPPDATA'])/'AIcutDirector/workspace/.director-tools'
 if pointer.is_file():
  value=pointer.read_text('utf-8-sig').strip()
  if not value or not (Path(value)/'tracks.json').is_file():
   if not only:issues.append('已有工作区不可用。请恢复目录或重新绑定，原配置不会被覆盖。')
  else:tools=Path(value).parent.parent/'.director-tools'
 ff=shutil.which('ffmpeg') or next((tools/'imageio_ffmpeg/binaries').glob('ffmpeg*.exe'),None)
 for r in hosts:r['status']=classify(r)
 import environment
 return dict(components=environment.audit(tools),python=sys.version.split()[0],missing=missing,login=gate.status(fresh=True),ffmpeg=str(ff) if ff else None,
             hosts=hosts,issues=issues,skillOnly=only,manual=path is not None)

def display(state):
 print('Python',state['python'],'·',state['login']['message'])
 if state['missing']:print('缺少依赖，请在对应 Python 环境安装',', '.join(state['missing']),'。缺少依赖会影响部分剪辑能力。')
 if not state['ffmpeg']:print('未发现 FFmpeg。请安装并加入 PATH 后使用转码、导出等功能。')
 for issue in state['issues']:print(issue)
 if state['skillOnly']:return
 if not state['hosts'] and not any('检测失败' in issue for issue in state['issues']):
  print('指定路径找不到有效的 Adobe Premiere Pro.exe。' if state['manual'] else '未检测到 Premiere Pro，可能未安装或位于自定义目录。')
 for i,r in enumerate(state['hosts'],1):
  print(f"{i}. Premiere {r['version']} · CEP {r['cep'] or '未检测到'} · {r['status']} · {r['path']}")
 if not state['hosts'] or rank(state['hosts'][0]) or state['missing'] or state['issues']:
  print('可提供安装文件夹或 Adobe Premiere Pro.exe 的完整路径，或选择仅安装 Skill。')

def choose(state,interactive,compat=False,system=False):
 while True:
  display(state)
  if state['skillOnly']:return None
  hosts=state['hosts']
  ready=not state['missing'] and not state['issues']
  if ready and hosts and rank(hosts[0])==0:return hosts[0]
  if ready and compat and state['manual'] and hosts and rank(hosts[0])==1:return hosts[0]
  if not interactive:raise ValueError('需要选择。请传入 --premiere "路径" 或 --skill-only。试装需另外指定 --compat。')
  answer=input('粘贴 Premiere 路径后回车重检，输入 S 仅安装 Skill，Q 取消。试装可输入 TRY 加序号（如 TRY 1）\n> ').strip().strip('"')
  if answer.lower()=='s':return None
  if answer.lower()=='q':raise ValueError('用户已取消，未安装')
  if answer.upper().startswith('TRY '):
   n=answer[4:].strip()
   if ready and n.isdecimal() and 1<=int(n)<=len(hosts) and rank(hosts[int(n)-1])==1:return hosts[int(n)-1]
   print('该选项不可试装。');continue
  if answer:
   state=inspect_machine(answer)
   if system:state['issues'].append('面板缺少桌面运行环境，请输入 S 或安装 Codex 桌面端。')

