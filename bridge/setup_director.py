import agent_host as host_agent
"""Windows deployment for this user. Install only the reviewed source allowlist."""
import json,os,sys,shutil,subprocess as sp,uuid,zipfile,tempfile,datetime
from pathlib import Path
from sign_in import gate

ROOT=Path(__file__).resolve().parents[1]
FILES=['AGENTS.md','SKILL.md','install.cmd','install-skill-only.cmd','安装说明.md','agents/openai.yaml']
FILES+=['references/'+name for name in 'agents.md edit-recipes.md learning.md creative.md premiere.md relay.md production.md run.md stylekit.md 方卡收束.json 方卡数据.json 方卡章节.json'.split()]
FILES+=['scripts/'+name for name in 'director.py media.py seek.py stylekit.py'.split()]
FILES+=['bridge/'+name for name in '''
 agent_host.py account.js adaptive.py analysis_worker.py animation.js astra.py budget.py caption_sources.py audio.html audio.js bind.py captions.py cast.py check.py project_chat.py editable.py commercial.py commercial.jsx art.py animation_audio.py cinema.jsx editable.jsx editable-render.cjs editable.js
 clockrate.py clone_worker.py contexts.py creative.js creative.py desk.html direct.py addon.py cut_learning.py cut_memory.py cut_evidence.py fastcut.py layers.py director_flow.py dialogue_sync.py director_gate.py director_ui.js edit_recipe.py finish.py ime.ps1
 init_review.py make_review.py mcp.py motion.cjs remotion-card.cjs studio_launch.py studio-local.cjs studio-entry.jsx continuity.py motion.py motion_art.js reference_cut.py variants.py visual_memory.py shot_index.json particles.js relay.js relay.py return_asset.py review.py runtime.cmd scene3d.js
 setup_director.py environment.py deploy_check.py shot_media.js shot_design.py shot_media.py sign_in.py sound.py sound_design.py speak.ps1 start_review.py
 story_tools.py studio.html studio.js studio.py template.html timeline.py voiceclone.py voice_desk.py voice_pool.py workflow.html workflow.py xmlbuild.py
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
  for name in FILES:z.write(ROOT/name,'aidir-cut-studiopr/'+name)
 with zipfile.ZipFile(dest) as z:
  if z.testzip() or len(z.namelist())!=len(FILES):raise RuntimeError('安装包校验未通过')

def install(host):
 if sys.version_info<(3,11):raise RuntimeError('需要 Python 3.11 或更新版本。')
 if host or not host_agent.external():gate.require_install_login()
 from deploy_check import manifest
 skill=host_agent.skill()
 cep=Path(os.environ['APPDATA'])/'Adobe'/'CEP'/'extensions'/'local.aicut.director'
 local=Path(os.environ['LOCALAPPDATA'])/'AIcutDirector'
 backup=local/'backups'/(datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
 tasks=[]
 for name in FILES:
  src=ROOT/name
  if not src.is_file():raise RuntimeError('缺少安装文件 '+name)
  tasks.append((src,skill/name,backup/'skill'/name))
  if host and name.startswith('bridge/cep/'):
   rel=name[len('bridge/cep/'):]
   tasks.append((src,cep/rel,backup/'cep'/rel))
 work=ensure_desk() if host else None
 def write(dest,bak,content):
  if dest.exists() and dest.read_bytes()==content:return
  if dest.exists():
   bak.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,bak)
  dest.parent.mkdir(parents=True,exist_ok=True)
  temp=dest.with_name(dest.name+'.'+uuid.uuid4().hex+'.tmp')
  temp.write_bytes(content)
  if temp.read_bytes()!=content:raise RuntimeError('复制失败 '+dest.name)
  os.replace(temp,dest)
 for src,dest,bak in tasks:
  content=src.read_bytes()
  if dest==cep/'CSXS/manifest.xml':content=manifest(content,host)
  write(dest,bak,content)
 if host:
  write(local/'agent.json',backup/'agent.json',json.dumps(host_agent.config,ensure_ascii=False).encode())
  write(local/'runtime.txt',backup/'runtime.txt',(sys.executable+'\r\n'+str(skill/'bridge/start_review.py')).encode('utf-16'))
 print('Skill 已安装到',skill)
 if host:
  write(Path(os.environ['APPDATA'])/'AIcutDirector/premiere.txt',backup/'premiere.txt',host['path'].encode('utf8'))
  print('Premiere',host['version'],'· 面板已安装到',cep)
  print('本机工作区',work)
 else:print('仅安装 Skill。未安装或更改 Premiere 面板及工程绑定。可在 Agent 对话中使用本地剪辑流程。')
 write(local/'install-mode.txt',backup/'install-mode.txt',b'premiere' if host else b'skill-only')
 if backup.exists():print('旧版备份',backup)
 if not host:return
 if not (work.parent.parent/'.director-tools').exists():print('未发现配套媒体工具。可登录和打开面板，启用检索、渲染、克隆等功能前请按安装说明配置本机依赖。')
 print('请重开 Premiere 后打开「窗口 → 扩展 → AiDir.Cut studioPR」。升级时若旧版审片服务仍在运行，请先重启服务或电脑。')

if __name__=='__main__':
 try:
  if len(sys.argv)==3 and sys.argv[1]=='--package':package(Path(sys.argv[2]))
  else:
   import argparse,deploy_check
   parser=argparse.ArgumentParser()
   parser.add_argument('--install',action='store_true')
   parser.add_argument('--check-install',action='store_true')
   parser.add_argument('--json',action='store_true')
   parser.add_argument('--no-pause',action='store_true')
   parser.add_argument('--non-interactive',action='store_true')
   parser.add_argument('--system-python',action='store_true')
   parser.add_argument('--compat',action='store_true')
   mode=parser.add_mutually_exclusive_group()
   mode.add_argument('--skill-only',action='store_true')
   mode.add_argument('--premiere')
   parser.add_argument('--agent')
   parser.add_argument('--agent-adapter')
   parser.add_argument('--agent-home')
   args=parser.parse_args()
   host_agent.configure(args.agent,args.agent_adapter,args.agent_home)
   if not args.check_install and not args.install:parser.error('请选择 --check-install 或 --install')
   if args.compat and not args.premiere:parser.error('--compat 必须指定 --premiere 路径')
   state=deploy_check.inspect_machine(args.premiere,args.skill_only)
   state['agent']=host_agent.config['name']
   if args.check_install:
    if args.json:print(json.dumps(state,ensure_ascii=False))
    else:deploy_check.display(state)
   else:install(deploy_check.choose(state,sys.stdin.isatty() and not args.non_interactive,args.compat,args.system_python))
 except (RuntimeError,OSError,ValueError,sp.SubprocessError,EOFError) as exc:
  print('安装未完成。',str(exc),file=sys.stderr);raise SystemExit(1)
