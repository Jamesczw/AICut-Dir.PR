import os,threading,subprocess,time,http.client,shutil
from pathlib import Path
from workflow import check
import environment
lock=threading.Lock()
def ready():
 try:
  c=http.client.HTTPConnection('127.0.0.1',18729,timeout=1)
  c.request('GET','/')
  r=c.getresponse()
  return r.status==200 and b'remotion' in r.read(300000).lower()
 except OSError:return False
 finally:c.close()
def prepare(home):
 base=Path(__file__).parent
 entry=home/'AI-Cut-Templates.tsx'
 body=(base/'studio-entry.jsx').read_text('utf-8-sig').replace('__INDEX__',(base/'shot_index.json').read_text('utf-8-sig'))
 import hashlib
 marker=home/'.aicut-studio-version'
 version=hashlib.sha256(body.encode()).hexdigest()
 if not entry.exists() or 'registerRoot(' not in entry.read_text('utf-8-sig') or not marker.exists() or marker.read_text()!=version:
  if entry.exists():
   import time
   shutil.copyfile(entry,home/('Studio-backup-'+str(time.time_ns())+'.jsx'))
  tmp=entry.with_suffix('.jsx.tmp');tmp.write_text(body,'utf8');tmp.replace(entry);marker.write_text(version)
 (home/'public').mkdir(exist_ok=True)
 launch=home/'AI-Cut-Studio.jsx'
 wrapper="import './AI-Cut-Templates'\n"
 if not launch.exists() or launch.read_text('utf-8-sig')!=wrapper:
  if launch.exists():
   import time
   shutil.copyfile(launch,home/('Studio-backup-'+str(time.time_ns())+'.jsx'))
  launch.write_text(wrapper,'utf8')
 return entry
def launch(w,opener=os.startfile):
 home=Path(os.environ.get('AICUT_REMOTION_HOME',r'E:\AppData\remotion'))
 cli=home/'node_modules/@remotion/cli/remotion-cli.js'
 node=environment.node(w.tools/'motion')
 check(cli.is_file() and node.is_file(),'未检测到 Remotion Studio，请先安装完整运行环境')
 url='http://127.0.0.1:18729'
 with lock:
  entry=prepare(home)
  running=ready()
  if not running:
   tmp=home/'tmp';tmp.mkdir(exist_ok=True)
   env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),npm_config_cache=str(home/'npm-cache'))
   with (tmp/'studio.log').open('ab') as log:
    p=subprocess.Popen([node,'--require',Path(__file__).with_name('studio-local.cjs').resolve(),cli,'studio',entry,'--port=18729','--no-open','--ipv4'],cwd=home,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
   for _ in range(100):
    if ready():break
    if p.poll() is not None:break
    time.sleep(.25)
   check(ready(),'Studio 启动未完成，请检查端口 18729 和 '+str(tmp/'studio.log'))
  opener(url+'/Card?aicut='+w.scope)
  return dict(message=('已复用' if running else '已启动')+' · '+url)

def latest(w):
 import re,json
 folder=Path(os.environ.get('AICUT_REMOTION_HOME',r'E:\AppData\remotion'))/'public'
 files=sorted(f for f in folder.glob('ac-'+w.scope+'-*.json') if re.fullmatch('ac-'+w.scope+'-[0-9]{13}.json',f.name))
 check(files,'请从当前序列打开 Studio，点击「回传到 Premiere」')
 f=files[-1]
 check(f.resolve().parent==folder.resolve() and f.stat().st_size<12000,'回传文件无效')
 v=json.loads(f.read_text('utf-8-sig'))
 check(v['模板'] in '品牌标题 数字增长 人物名条 数据柱图 流程节点 产品卖点 章节开场 光环标志 节拍波形 划屏转场'.split() and v['动效'] in '自动 上浮 滑入 弹入 淡入'.split(),'模板或动效不可用')
 check(all(re.fullmatch('#[0-9a-fA-F]{6}',v[k]) for k in ['强调色','文字色','背景色']) and .5<=v['时长秒']<=15 and all(isinstance(v[k],str) for k in ['主文案','副标题']),'请核对文案、时长和颜色')
 return {k:v[k] for k in '模板 动效 主文案 副标题 强调色 文字色 背景色 时长秒'.split()}
