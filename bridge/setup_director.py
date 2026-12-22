"""Windows deployment for this user. Install only the reviewed source allowlist."""
import json,os,sys,shutil,subprocess as sp,uuid,zipfile,tempfile,datetime
from pathlib import Path
from sign_in import gate

ROOT=Path(__file__).resolve().parents[1]
FILES=['SKILL.md','install.cmd','安装说明.md','agents/openai.yaml']
FILES+=['references/'+name for name in 'edit-recipes.md learning.md creative.md premiere.md relay.md production.md run.md stylekit.md 方卡收束.json 方卡数据.json 方卡章节.json'.split()]
FILES+=['scripts/'+name for name in 'director.py media.py seek.py stylekit.py'.split()]
FILES+=['bridge/'+name for name in '''
 account.js analysis_worker.py animation.js astra.py budget.py audio.html audio.js bind.py captions.py cast.py check.py
 clockrate.py clone_worker.py contexts.py creative.js creative.py desk.html direct.py addon.py cut_learning.py cut_memory.py cut_evidence.py fastcut.py layers.py director_flow.py dialogue_sync.py director_gate.py director_ui.js edit_recipe.py finish.py ime.ps1
 init_review.py make_review.py mcp.py motion.cjs motion.py particles.js relay.js relay.py return_asset.py review.py runtime.cmd scene3d.js
 setup_director.py shot_media.js shot_media.py sign_in.py sound.py sound_design.py speak.ps1 start_review.py
 studio.html studio.js studio.py template.html timeline.py voiceclone.py workflow.html workflow.py xmlbuild.py
 cep/bridge.jsx cep/index.html cep/launch.vbs cep/CSXS/manifest.xml
'''.split()]

def ensure_desk():
 # Always preserve a prior machine-local binding. Never ship a project or its metadata.
 q=Path(os.environ['APPDATA'])/'AIcutDirector';q.mkdir(parents=True,exist_ok=True)
 pointer=q/'root.txt'
 if pointer.exists():
  raw=pointer.read_text(encoding='utf-8-sig').strip()
  if raw and (Path(raw)/'tracks.json').is_file():return Path(raw)
  raise RuntimeError('旧工作区不存在。请先恢复本机绑定的目录或用 bind.py 重新绑定，未覆盖旧设置。')
 base=Path(os.environ['LOCALAPPDATA'])/'AIcutDirector'/'workspace'
 project=base/'starter'
 project.mkdir(parents=True,exist_ok=True)
 if not (project/'director.json').exists():
  sp.run([sys.executable,'-B',str(ROOT/'scripts/director.py'),str(project),'init','--panel'],
      capture_output=True,check=True,timeout=30,creationflags=sp.CREATE_NO_WINDOW)
 sp.run([sys.executable,'-B',str(ROOT/'bridge/init_review.py'),str(project)],
      capture_output=True,check=True,timeout=30,creationflags=sp.CREATE_NO_WINDOW)
 work=project/'前期审片'
 if not (work/'tracks.json').is_file():raise RuntimeError('无法初始化本机空白工作区。')
 with pointer.open('x',encoding='utf8') as f:f.write(str(work))
 return work

def package(dest):
 with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as z:
  for name in FILES:z.write(ROOT/name,'ai-cut-director/'+name)
 with zipfile.ZipFile(dest) as z:
  if z.testzip() or len(z.namelist())!=len(FILES):raise RuntimeError('安装包校验未通过')

def install():
 gate.require_install_login()
 if sys.version_info<(3,11):raise RuntimeError('需要 Python 3.11 或更新版本。')
 from importlib.util import find_spec
 missing=[n for n in ('numpy','PIL','openpyxl') if not find_spec(n)]
 if missing:raise RuntimeError('运行环境缺少 '+', '.join(missing)+'。请安装包含 Python 运行环境的 Codex 桌面版。')
 skill=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'skills'/'ai-cut-director'
 cep=Path(os.environ['APPDATA'])/'Adobe'/'CEP'/'extensions'/'local.aicut.director'
 local=Path(os.environ['LOCALAPPDATA'])/'AIcutDirector'
 backup=local/'backups'/(datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
 tasks=[]
 for name in FILES:
  src=ROOT/name
  if not src.is_file():raise RuntimeError('缺少安装文件 '+name)
  tasks.append((src,skill/name,backup/'skill'/name))
  if name.startswith('bridge/cep/'):
   rel=name[len('bridge/cep/'):]
   tasks.append((src,cep/rel,backup/'cep'/rel))
 work=ensure_desk()
 for src,dest,bak in tasks:
  if dest.exists() and (src.samefile(dest) or src.read_bytes()==dest.read_bytes()):continue
  if dest.exists():
   bak.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,bak)
  dest.parent.mkdir(parents=True,exist_ok=True)
  temp=dest.with_name(dest.name+'.'+uuid.uuid4().hex+'.tmp')
  shutil.copyfile(src,temp)
  if temp.read_bytes()!=src.read_bytes():raise RuntimeError('复制失败 '+dest.name)
  os.replace(temp,dest)
 print('Skill 已安装到',skill)
 print('Premiere CEP 面板已安装到',cep)
 print('本机工作区',work)
 if backup.exists():print('旧版备份',backup)
 if not (work.parent.parent/'.director-tools').exists():print('未发现配套媒体工具。可登录和打开面板，启用检索、渲染、克隆等功能前请按安装说明配置本机依赖。')
 print('请重开 Premiere 后打开「窗口 → 扩展 → AI Cut Director」。升级时若旧版审片服务仍在运行，请先重启服务或电脑。')

if __name__=='__main__':
 try:
  if len(sys.argv)==3 and sys.argv[1]=='--package':package(Path(sys.argv[2]))
  elif sys.argv[1:]==['--install']:install()
  else:raise SystemExit('Use install.cmd')
 except (RuntimeError,OSError,ValueError,sp.SubprocessError) as exc:
  print('安装未完成。',str(exc),file=sys.stderr);raise SystemExit(1)
