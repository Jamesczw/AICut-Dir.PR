"""Local, install-time provider binding. No executable, URL or credential from panel or project."""
import json,os,sys,subprocess as sp,re,tempfile,time,threading,uuid
from pathlib import Path

def config_file():return Path(os.environ['LOCALAPPDATA'])/'AIcutDirector/agent.json'
def validate(name,adapter='',home=''):
 if not isinstance(adapter,str) or not isinstance(home,str) or not isinstance(name,str) or not re.fullmatch('[a-z0-9][a-z0-9_-]{0,47}',name):raise ValueError('请提供当前 Agent 的标识')
 if name=='codex' and adapter:raise ValueError('内置接入不接受外部适配器')
 if adapter:
  p=Path(adapter)
  if not p.is_absolute() or not p.drive.endswith(':') or p.suffix.lower() not in ('.py','.exe'):raise ValueError('请指定可信本地 Agent 适配器的完整路径')
 if home and (not Path(home).is_absolute() or not Path(home).drive.endswith(':')):raise ValueError('请指定本机技能目录的绝对路径')
 return dict(name=name,adapter=adapter,home=home)

def load():
 f=config_file()
 if not f.exists():return validate('unconfigured' if (f.parent/'runtime.txt').exists() else 'codex') # upgrade legacy installations
 try:return validate(**json.loads(f.read_text('utf8')))
 except (ValueError,TypeError,OSError):return validate('unconfigured')
config=load()
_cache=None
_lock=threading.Lock()
def configure(name=None,adapter=None,home=None):
 global config,_cache
 old=load()
 name=(name or os.getenv('AI_CUT_AGENT') or ('claude' if os.getenv('CLAUDECODE') else 'codex' if os.getenv('CODEX_THREAD_ID') else '') or (old['name'] if config_file().exists() else '')).lower()
 if not name and sys.stdin.isatty() and '--non-interactive' not in sys.argv and '--json' not in sys.argv:name=input('请输入正在部署的 Agent 标识（内置 codex 或 claude，其他使用适配器），回车取消：').strip().lower()
 if not name:raise ValueError('未识别部署 Agent，请由当前 Agent 传入 --agent 标识与适配器，或明确选择 --agent codex。')
 prior=old if old['name']==name else {}
 config=validate(name,adapter or os.getenv('AI_CUT_AGENT_ADAPTER') or prior.get('adapter',''),home or os.getenv('AI_CUT_AGENT_HOME') or prior.get('home',''))
 _cache=None
def external():return config['name']!='codex'
def skill():
 root=config['home'] or (Path.home()/'.claude' if config['name']=='claude' else None) or ((Path(os.environ['LOCALAPPDATA'])/'AIcutDirector') if external() else (os.getenv('CODEX_HOME') or Path.home()/'.codex'))
 folder=Path(root)/'skills'
 target=folder/'aidir-cut-studiopr'
 legacy=folder/'ai-cut-director'
 # Keep the configured MCP command and runtime path on in-place upgrades.
 if not target.exists() and (legacy/'bridge/setup_director.py').is_file() and (legacy/'SKILL.md').is_file():
  header=(legacy/'SKILL.md').read_text(encoding='utf-8-sig').splitlines()[:6]
  if 'name: ai-cut-director' in header or 'name: aidir-cut-studiopr' in header:return legacy
 return target
def native_claude():return config['name']=='claude' and not config['adapter']
def claude(op,data,timeout,env):
 import shutil,base64
 exe=shutil.which('claude.exe',path=os.getenv('PATH',''))
 if not exe or Path(exe).resolve().parent==Path.cwd().resolve():raise ValueError('请安装当前 Agent 的原生 CLI 或指定适配器。')
 with tempfile.TemporaryDirectory(prefix='aicut-agent-') as tmp:
  def run(args,payload=b''):
   return sp.run([exe,*args],cwd=tmp,capture_output=True,input=payload,env=env,timeout=timeout,creationflags=sp.CREATE_NO_WINDOW)
  if op=='status':
   if run(['auth','status']).returncode:raise ValueError('请先在当前 Agent 完成登录。')
   return dict(ok=True,agent='claude',capabilities=['decide','vision'])
  if op!='decide':raise ValueError('该操作需在当前 Agent 原对话完成。')
  content=[]
  for file in data['images']:
   p=Path(file)
   mime={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'}.get(p.suffix.lower())
   if not mime or p.stat().st_size>5*1024**2:raise ValueError('请使用不超过 5MB 的参考缩略图。')
   content.append(dict(type='image',source=dict(type='base64',media_type=mime,data=base64.b64encode(p.read_bytes()).decode())))
  content.append(dict(type='text',text=data['prompt']))
  line=dict(type='user',message=dict(role='user',content=content))
  args=['-p','--effort',{'xhigh':'high','max':'high'}.get(data['effort'],data['effort']),'--tools','','--disable-slash-commands','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--no-session-persistence','--input-format','stream-json','--output-format','stream-json','--verbose','--json-schema',json.dumps(data['schema'])]
  r=run(args,(json.dumps(line,ensure_ascii=False)+'\n').encode())
  if not r.returncode:
   for line in reversed(r.stdout.splitlines()):
    o=json.loads(line)
    if isinstance(o,dict) and o.get('type')=='result' and not o.get('is_error') and isinstance(o.get('structured_output'),dict):return dict(ok=True,rows=o['structured_output'].get('rows'))
  raise ValueError('当前 Agent 未返回结构化结果，请检查 CLI 版本、授权和额度。')

def call(op,timeout=12,**data):
 p=Path(config['adapter'])
 if not external() or (not native_claude() and not p.is_file()):raise ValueError('当前 Agent 未连接，请由部署端提供本地适配器后重新检测。')
 cmd=[sys.executable,'-I','-B',str(p)] if p.suffix.lower()=='.py' else [str(p)]
 env={k:v for k,v in os.environ.items() if not k.upper().startswith(('CODEX_','OPENAI_','AZURE_OPENAI_','AI_CUT_AGENT_THREAD')) and not k.upper().endswith(('_API_KEY','_ACCESS_TOKEN','_AUTH_TOKEN'))}
 try:
  if native_claude():return claude(op,data,timeout,env)
  r=sp.run(cmd,input=json.dumps(dict(protocol=1,agent=config['name'],op=op,**data),ensure_ascii=False).encode(),capture_output=True,cwd=p.parent,env=env,creationflags=sp.CREATE_NO_WINDOW,timeout=timeout)
  obj=json.loads(r.stdout.decode('utf-8-sig')) if not r.returncode and len(r.stdout)<10000000 else None
 except (json.JSONDecodeError,UnicodeError,OSError,sp.TimeoutExpired):obj=None
 if not isinstance(obj,dict) or obj.get('ok') is not True or obj.get('agent',config['name'])!=config['name']:raise ValueError('当前 Agent 未完成请求（'+op+'），请检查登录和适配器。未切换服务。')
 return obj

def status(force=False):
 global _cache
 with _lock:
  if not force and _cache and time.monotonic()<_cache[0]:return _cache[1]
  try:
   r=call('status',timeout=5)
   caps=r.get('capabilities')
   if r.get('agent')!=config['name'] or not isinstance(caps,list) or 'decide' not in caps:raise ValueError('当前 Agent 身份不匹配或缺少剪辑决策接口')
   s=dict(ok=True,state='ready',message='Agent 已连接',external=True,capabilities=[k for k in ('decide','vision','chat','image','gif') if k in caps])
  except ValueError as e:s=dict(ok=False,state='error',external=True,message=str(e),capabilities=[])
  _cache=(time.monotonic()+(20 if s['ok'] else 2),s)
  return s
def require(cap):
 s=status()
 if not s['ok']:raise ValueError(s['message'])
 if cap not in s['capabilities']:raise ValueError('当前 Agent 未提供'+dict(vision='看图',chat='工程对话跳转',image='生图',gif='动图')[cap]+'接口，请在原对话处理。')
def generate(op,**kw):
 import budget
 budget.check_open()
 require(op)
 f=budget.current.get()
 try:return call(op,**kw)
 finally:
  if f:budget.record_usage(f,b'')
def decide(prompt,schema,images,effort,count):
 paths=[str(Path(i).resolve()) for i in images]
 if paths:require('vision')
 rows=generate('decide',timeout=dict(low=220,medium=320,high=480,xhigh=720,max=1200)[effort],prompt=prompt,schema=schema,images=paths,effort=effort).get('rows')
 keys=schema['properties']['rows']['items']['properties']
 types=dict(string=str,number=(int,float),integer=int,boolean=bool,array=list,object=dict)
 if not isinstance(rows,list) or len(rows)!=count or any(not isinstance(x,dict) or set(x)!=set(keys) or any(not isinstance(x[k],types.get(t.get('type'),object)) or (type(x[k])==bool and t.get('type')!='boolean') for k,t in keys.items()) for x in rows) or sorted(x['id'] for x in rows)!=list(range(count)):raise ValueError('Agent 返回的剪辑数据与任务不匹配')
 return sorted(rows,key=lambda x:x['id'])
def picture(prompt,animated,reference):
 d=config_file().parent/'generated'/uuid.uuid4().hex
 d.mkdir(parents=True)
 op='gif' if animated else 'image'
 generate(op,timeout=540,brief=json.loads(prompt.rsplit('\n',1)[1]),reference=str(Path(reference).resolve()) if reference else '',output=str(d))
 files=list(d.iterdir())
 if len(files)!=1 or files[0].resolve()!=files[0] or not files[0].is_file() or files[0].suffix.lower() not in (('.gif',) if animated else ('.png','.jpg','.jpeg','.webp')) or not 0<files[0].stat().st_size<=64*1024**2:raise ValueError('当前 Agent 未返回唯一的有效图片')
 return files[0]
def chatfile(base):return base/('agent-'+config['name']+'.json')
def thread(value):
 if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9_.:@-]{1,256}',value):raise ValueError('当前 Agent 对话标识无效，请在原对话提供 AI_CUT_AGENT_THREAD')
 return value
def record(base):
 f=chatfile(base)
 if not f.exists():return {}
 r=json.loads(f.read_text('utf8'))
 if not isinstance(r,dict) or r.get('key')!=base.name or r.get('agent')!=config['name']:raise ValueError('Agent 工程对话不匹配')
 thread(r.get('thread'))
 return r
def connect(base,path,origin=None,opening=False):
 import project_chat as pc
 require('chat')
 with pc.exclusive(base):
  r=record(base)
  if origin is not None:thread(origin)
  if r and origin and origin!=r['thread']:raise ValueError('工程已绑定其他对话，请在原对话继续')
  if not r or opening:
   wanted=r.get('thread',origin)
   pending=chatfile(base).with_suffix('.pending')
   if not r and not origin:
    if pending.exists():raise ValueError('上次对话创建结果不明，请在原对话重新绑定。')
    pending.touch(exist_ok=False)
   reply=call('open' if r else 'prepare',key=base.name,project=str(path),workspace=str(base),thread=wanted)
   actual=thread(reply.get('thread'))
   if wanted and actual!=wanted:raise ValueError('Agent 未能复用原对话')
   if not r:pc.save(chatfile(base),dict(key=base.name,agent=config['name'],thread=actual,source='agent' if origin else 'premiere'))
   if not r:pending.unlink(missing_ok=True)
   if opening and not r:
    if call('open',key=base.name,project=str(path),workspace=str(base),thread=actual).get('thread')!=actual:raise ValueError('Agent 未能复用原对话')

def origin():return os.environ.get('AI_CUT_AGENT_THREAD' if external() else 'CODEX_THREAD_ID')
