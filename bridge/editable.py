"""Local Remotion source projects. Creation, preview, export and timeline edits are separate actions."""
import os,sys,json,time,uuid,re,shutil,subprocess as sp,threading,tempfile,socket,hashlib,http.client
from pathlib import Path
from workflow import check
from project_chat import save
from clockrate import dims,fps
import environment
HERE=Path(__file__).resolve().parent
HOME=Path(os.environ.get('AICUT_REMOTION_HOME',r'E:\AppData\remotion')).resolve()
locks={};guard=threading.Lock()
def read(f):return json.loads(f.read_text('utf-8-sig'))
def folder(scope,key):
 check(re.fullmatch('[a-f0-9]{32}|standalone',scope) and re.fullmatch('[a-f0-9]{32}',key),'源工程编号无效')
 p=HOME/'projects'/scope/key
 check(p.resolve()==p,'源工程路径异常')
 return p
def output(p):
 d=HOME/'exports'/p.parent.name/p.name
 check(d.resolve()==d,'导出目录异常')
 return d
CINE=['隧道穿越','空间标注','扫描网格','液态金属','粒子重组','镜面折射','透视景深','水墨显影','折纸展开','能量光环']
def movie_file(d):
 return d/('movie.mov' if (d/'movie.mov').is_file() else 'movie.mp4')
def cinema_params(w,x,params):
 import motion,visual_memory,astra,base64
 kind=x['cine'];check((kind in CINE or x.get('_commercial') is True) and .1<=params['时长秒']<=15,'请核对动画预设和时长')
 ref=motion.fetch(w,x.get('ref'))[0]
 image,pixels=motion.fetch(w,x.get('asset'),True)
 brand=visual_memory.summary(w)
 opt=dict(镜头=kind,透明通道=x.get('opaque') is not True,有图=bool(pixels),锚点X=34,锚点Y=43,反向=False,主文案=str(x.get('text') or '')[:160])
 for key,color in zip(['强调色','背景色','文字色'],brand.get('colors',[])):opt[key]=color
 if brand.get('font'):opt['字体']=brand['font'][:64]
 style=str(x.get('style',''))[:900]
 if style or ref:
  with tempfile.TemporaryDirectory() as td:
   pics=[]
   for k,img in [('reference',ref),('asset',image)]:
    if img is not None:
     path=Path(td)/(k+'.png');img.save(path);pics.append(path)
   astra.select('low')
   ans=astra.decide('仅设计选定预设参数。分析参考图或视频4列3行联系表的起势、方向、落点与停留，按创意及品牌选择高对比配色。避免无关霓虹、装饰堆叠。accent ink base是十六进制颜色，speed为0.6至2，x y是锚点百分数，reverse为是否反向，caption仅提取明确要求展示的原文，无则留空。',[dict(scene=kind,request=style,brand=brand,copy=opt['主文案'])],dict(accent='string',ink='string',base='string',speed='number',x='number',y='number',reverse='boolean',caption='string'),pics)[0]
   for name,key in [('强调色','accent'),('文字色','ink'),('背景色','base')]:
    if re.fullmatch('#[0-9a-fA-F]{6}',ans[key]):opt[name]=ans[key]
   opt.update(动画速度=max(.6,min(2,ans['speed'])),锚点X=max(5,min(95,ans['x'])),锚点Y=max(5,min(95,ans['y'])),反向=ans['reverse'])
   if not opt['主文案'] and ans['caption'] in style:opt['主文案']=ans['caption'][:160]
 if kind in ('液态金属','粒子重组','镜面折射','水墨显影','折纸展开') and not opt['主文案'] and not pixels:opt['主文案']='标题'
 params.update(opt)
 return 'data:image/png;base64,'+base64.b64encode(pixels).decode() if pixels else ''
def create(scope,params,width,height,speed,asset=''):
 p=folder(scope,uuid.uuid4().hex)
 (p/'public').mkdir(parents=True)
 save(p/'package.json',{'name':'aicut-film','private':True})
 save(p/'format.json',dict(width=width,height=height,fps=speed))
 save(p/'params.json',dict({'模板':'品牌标题','主文案':'新作品','副标题':'','字体':'Microsoft YaHei','主标题字号':0,'文字色':'#FFFFFF','背景色':'#102338','强调色':'#74EFC8','动效':'自动','水平偏移':0,'垂直偏移':0,'缩放百分比':100,'动画速度':1,'时长秒':4},**params))
 src=(HERE/'studio-entry.jsx').read_text('utf-8-sig')
 scene=src[src.index('function Scene('):src.index('const metadata=')]
 scene=scene[:scene.index(' if(getRemotionEnvironment')] + scene[scene.index(' const {width:w'):]
 scene=scene.replace('{getRemotionEnvironment().isStudio&&!getRemotionEnvironment().isRendering&&<Dock p={p}/>}','').replace('function Scene','export default function Design').replace('t=f/n','t=f/n*p.动画速度')
 scene=scene.replace('p.font||','p.字体||').replace('fontSize:Math.min','fontSize:p.主标题字号||Math.min')
 names=next(line for line in src.splitlines() if line.startswith('const names='))
 (p/'Design.jsx').write_text("import React from 'react'\nimport {AbsoluteFill,useCurrentFrame,useVideoConfig} from 'remotion'\n"+names+'\n'+scene,'utf8')
 import commercial as cm,art
 v=read(p/'params.json');art.defaults(v,params.get('镜头',v['模板']));save(p/'params.json',v)
 kind=params.get('镜头')
 if kind in [*cm.FORMATS,*cm.MOTION,*cm.TYPE]:
  v=read(p/'params.json')
  for k in ['模板','动效','镜头','有图']:v.pop(k,None)
  save(p/'params.json',v)
  save(p/'commercial.json',dict(kind=kind,asset=asset))
  (p/'Design.jsx').write_text((HERE/'commercial.jsx').read_text('utf8'),'utf8')
 elif kind in CINE:
  v=read(p/'params.json')
  for k in ['模板','动效','有图','镜头']:v.pop(k,None)
  save(p/'params.json',v)
  code=(HERE/'cinema.jsx').read_text('utf8').replace('p.镜头',json.dumps(params['镜头'])).replace('p.有图','Boolean(ASSET)').replace('__IMAGE_DATA__',json.dumps(asset))
  (p/'Design.jsx').write_text(code,'utf8')
 (p/'index.jsx').write_text((HERE/'editable.jsx').read_text('utf8')+'\n'+src[src.index("if(typeof window!=="):],'utf8')
 (p/'public'/(p.name+'.txt')).write_text(p.name)
 return p

def node():
 n=environment.node(HOME)
 check(n.is_file() and (HOME/'node_modules/remotion').is_dir(),'请检查 Remotion 与 Node 安装目录')
 return n
def env():
 tmp=HOME/'tmp';tmp.mkdir(exist_ok=True)
 return dict(os.environ,TEMP=str(tmp),TMP=str(tmp),npm_config_cache=str(HOME/'npm-cache'))
def alive(port,p):
 if not isinstance(port,int) or not 1024<=port<=65535:return False
 c=http.client.HTTPConnection('127.0.0.1',port,timeout=1)
 try:
  c.request('GET','/')
  return p.name.encode() in c.getresponse().read(2000000)
 except (OSError,http.client.HTTPException):return False
 finally:c.close()
def sync(p):
 files=sorted(f for f in (p/'public').glob('edit-*.json') if re.fullmatch('edit-[0-9]{13}.json',f.name))
 if not files:return
 f=files[-1];state=p/'.received'
 if state.exists() and state.read_text()>=f.name:return
 check(f.stat().st_size<2000000 and f.resolve()==f,'参数文件异常')
 v=read(f)
 check(isinstance(v,dict) and .1<=v['时长秒']<=3600,'时长无效')
 save(p/'params.json',v);state.write_text(f.name)
def digest(p):
 h=hashlib.sha256()
 for f in sorted(p.rglob('*')):
  rel=f.relative_to(p)
  if rel.parts[0] in ('node_modules','.remotion','.cache','studio.log','.port','.received') or f.name.startswith('edit-'):continue
  check(f.resolve()==f,'请将素材放在独立工程内，勿使用目录链接')
  if f.is_file():
   h.update(rel.as_posix().encode())
   if f.suffix in ('.jsx','.tsx','.js','.ts','.json','.css'):h.update(f.read_bytes())
   else:h.update(str((f.stat().st_size,f.stat().st_mtime_ns)).encode())
 return h.hexdigest()
def preview(p,opener=os.startfile):
 sync(p)
 stamp=p/'.port'
 port=int(stamp.read_text()) if stamp.exists() else 0
 if not alive(port,p):
  with socket.socket() as sock:
   sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
  cli=HOME/'node_modules/@remotion/cli/remotion-cli.js'
  with (p/'studio.log').open('ab') as log:
   proc=sp.Popen([node(),'--require',HERE/'studio-local.cjs',cli,'studio','index.jsx','--port='+str(port),'--no-open','--ipv4'],cwd=p,env=env(),stdout=log,stderr=log,stdin=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW)
  stamp.write_text(str(port))
  for _ in range(36):
   if alive(port,p):break
   if proc.poll()!=None:break
   time.sleep(.25)
  else:raise ValueError('Studio 尚未就绪，请重新打开源工程或查看 studio.log')
  check(alive(port,p),'Studio 启动失败，请查看 '+str(p/'studio.log'))
 url='http://127.0.0.1:'+str(port)+'/Film'
 opener(url)
 return url
def export(p,tools=None):
 sync(p)
 check((p/'.port').exists(),'请先打开实时预览')
 stamp=digest(p)
 d=output(p)/uuid.uuid4().hex
 shutil.copytree(p,d,ignore=shutil.ignore_patterns('node_modules','.cache','.remotion','.port','studio.log','.received','edit-*.json'))
 with tempfile.TemporaryDirectory(dir=HOME/'tmp') as tmp, (d/'render.log').open('wb') as log:
  r=sp.run([node(),HERE/'editable-render.cjs',tmp,HOME],cwd=d,env=env(),stdout=log,stderr=log,timeout=3600,creationflags=sp.CREATE_NO_WINDOW)
 check(not r.returncode and (d/'frames.json').exists(),'渲染失败，旧版本保留。请查看 '+str(d/'render.log'))
 movie=movie_file(d)
 if movie.suffix=='.mov':
  import sound
  from types import SimpleNamespace
  proxy=sound.ff(SimpleNamespace(project=HOME,tools=tools or HERE.parents[1]/'.director-tools'),'-i',movie,'-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2','-c:v','libx264','-pix_fmt','yuv420p',d/'movie.mp4')
  check(not proxy.returncode,'透明成品已保存，预览转码失败')
 save(d/'receipt.json',dict(hash=stamp,size=movie.stat().st_size,mtime=movie.stat().st_mtime_ns))
 return d
def selected(w,x,data):
 import direct
 bits=x.get('pick','').split('|')
 check(len(bits)==7 and re.fullmatch('V[1-9][0-9]*',bits[0]),'请在 Premiere 单选一段代码视频')
 hits=[r for r in data if r[0]==bits[0] and r[7]==bits[-1] and direct.frames(r)==(int(bits[1]),int(bits[2]))]
 check(len(hits)==1 and hits[0][5]=='online','选中片段已变化，请重新选择')
 f=Path(hits[0][6]).resolve()
 if f.parent== (w.d/'studio').resolve():
  ref=w.d/'code-links'/(f.name+'.json')
  if ref.is_file():
   import studio
   rec=read(ref)
   check(studio.media_key(f)==rec['stamp'],'回传素材已经变更')
   p=folder(w.scope,rec['source'])
   check((p/'Design.jsx').is_file(),'源工程已移走')
   return p,hits[0]
 check(f.name in ('movie.mp4','movie.mov') and re.fullmatch('[0-9a-f]{32}',f.parent.name),'此片段没有独立源工程记录')
 p=folder(w.scope,f.parent.parent.name)
 check(f.parent.parent==output(p) and (f.parent/'receipt.json').is_file(),'当前序列没有这条素材的源工程')
 return p,hits[0]
def execute(w,x):
 import contexts,direct,studio_launch,director_gate
 contexts.verify(w);w.active(x['version'])
 op=x['op'];scope=w.scope;root=HOME/'projects'/scope
 if op=='list':
  items=[]
  for f in sorted(root.glob('*/params.json'),key=lambda f:f.stat().st_mtime,reverse=True):
   try:items.append(dict(key=f.parent.name,name=str(read(f)['主文案'])[:34] or '未命名'))
   except Exception:continue
  return dict(items=items)
 h,data=direct.current(w,allow_empty=True)
 import commercial as cm
 report={}
 if op in ('eventList','eventRetry'):
  import animation_audio
  return animation_audio.run(w,x.get('ids',[])[:80],op=='eventList',x.get('agent') is True)
 if op in ('templates','storeTemplate','archiveTemplate','restoreTemplate'):return cm.library(w,x)
 if op=='campaign':
  paths,errors=cm.campaign(w,x);p=paths[0]
  report=dict(count=len(paths),errors=errors)
 elif op=='reuseTemplate':p=cm.library(w,x)
 elif op in ('new','import'):
  params=studio_launch.latest(w) if op=='import' else {'主文案':str(x.get('text') or '新作品')[:160],'副标题':str(x.get('sub',''))[:48],'时长秒':max(.1,min(3600,float(x.get('seconds',4))))}
  asset=''
  if op=='new' and x.get('cine'):
   import commercial as cm
   asset=cm.configure(w,x,params) if x['cine'] in cm.TYPE+cm.MOTION else cinema_params(w,{**x,'_commercial':False},params)
  p=create(scope,params,*dims(),fps(),asset)
 elif op=='selected':p,_=selected(w,x,data)
 else:p=folder(scope,x.get('key',''))
 check((p/'index.jsx').is_file(),'请选择有效源工程')
 with guard:lock=locks.setdefault(p,threading.Lock())
 check(lock.acquire(False),'此源工程正在处理，请稍候')
 try:
  result=dict(key=p.name,path=str(p))
  if op=='refine':
   import art
   draft,note=art.polish(w,p,x)
   return dict(key=draft.name,path=str(draft),url=preview(draft),advice=note)
  if op=='history':
   versions=[]
   for f in sorted(output(p).glob('*/receipt.json'),key=lambda f:f.stat().st_mtime,reverse=True):
    movie=movie_file(f.parent)
    if movie.resolve()!=movie or not movie.is_file():continue
    versions.append(dict(id=f.parent.name,date=time.strftime('%m-%d %H:%M:%S',time.localtime(f.stat().st_mtime)),url=w.register(f.parent/'movie.mp4')['url']))
   return dict(result,versions=versions)
  if op in ('new','import','open','selected','campaign','reuseTemplate'):
   result.update(report)
   result['url']=preview(p)
   return result
  if op=='chat':
   import project_chat
   import agent_host
   if not agent_host.external() or 'chat' in agent_host.status()['capabilities']:project_chat.open_for(w)
   return dict(prompt='请使用 $aidir-cut-studiopr 编辑代码视频源工程「'+str(p)+'」。先同步已保存参数，修改 Design.jsx 和 params.json，保留未涉及的细节。完成后打开实时预览，不渲染、不写时间轴。我的要求是：')
  if op=='export':
   check(x.get('confirm') is True,'需要确认渲染')
   sync(p)
   if (p/'commercial.json').is_file() and read(p/'commercial.json')['kind'] in cm.TYPE:
    check(read(p/'params.json')['时长秒']<=5,'花字不超过 5 秒，请在 Studio 更改并保存时长')
   d=export(p,w.tools) if read(p/'params.json').get('透明通道') else export(p)
   return dict(result,revision=d.name,url=w.register(d/'movie.mp4')['url'])
  check(op in ('apply','update') and x.get('confirm') is True,'需要确认写入')
  check(re.fullmatch('[a-f0-9]{32}',x['revision']),'版本无效')
  d=output(p)/x['revision'];f=movie_file(d)
  sync(p);r=read(d/'receipt.json')
  check(d.resolve()==d and f.resolve()==f and f.stat().st_size==r['size'] and f.stat().st_mtime_ns==r['mtime'],'视频文件已变化，请重新确认渲染')
  info=read(d/'frames.json');n=int(info['frames'])
  check(abs(info['fps']-fps())<.001,'当前序列帧率已改变')
  if op=='update':
   target,row=selected(w,x,data)
   check(target==p and Path(row[6])!=f,'请选择同一源工程的其他版本')
   a,b=direct.frames(row);lane=row[0]
   check(b-a==n and abs(float(row[4]))<.001,'片段已经裁切或时长改变。保留原片段，请采用到空轨')
   check('CODE1' in h,'请重开扩展加载新版桥接')
   job=(lane,a,b,f,0,'video',1 if lane=='V1' else 0)
   msg=direct.put(w,h,[job],data,code_node=row[7])
  else:
   a=round(float(h[3])*fps());b=a+n
   lane=direct.free_lane(h,data,'V',a,b)
   msg=direct.put(w,h,[(lane,a,b,f,0,'video',0)],data,position=a)
  note=''
  if (d/'commercial.json').is_file():
   try:
    import visual_memory as vm
    k=read(d/'commercial.json')['kind'];params=read(d/'params.json')
    art=vm.suggest(w,k+' '+params['主文案'],k in cm.TYPE)
    save(d/'recipe.json',dict(kind=k,motion=k,accent=params['强调色'],tempo=params['动画速度'],visual=art,brandId=vm.selected(w),title=k in cm.TYPE))
    note=vm.record(w,f)
   except Exception:note=' · 已写轨，未保存动效使用记录'
  if op=='apply' and x.get('foley',True):
   try:
    import animation_audio
    spec=read(d/'commercial.json') if (d/'commercial.json').is_file() else {}
    v=read(d/'params.json')
    note+=animation_audio.schedule(w,f,lane,a,b,spec.get('kind',v.get('模板','')),v,spec)
   except Exception:note+=' · 画面已保留，音效待检查'
  return dict(message=msg+' · '+lane+note)
 finally:lock.release()

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser()
 parser.add_argument('action',choices=['new','sync','preview','export'])
 parser.add_argument('--scope',default='standalone');parser.add_argument('--key')
 parser.add_argument('--text',default='新作品');parser.add_argument('--seconds',type=float,default=5)
 parser.add_argument('--width',type=int,default=1920);parser.add_argument('--height',type=int,default=1080);parser.add_argument('--fps',type=float,default=25)
 parser.add_argument('--confirmed',action='store_true')
 parser.add_argument('--task',type=Path)
 a=parser.parse_args()
 if a.action=='new':
  p=create(a.scope,{'主文案':a.text,'时长秒':a.seconds},a.width,a.height,a.fps)
 else:p=folder(a.scope,a.key)
 print(p)
 if a.action=='sync':sync(p)
 if a.action=='preview':print(preview(p))
 if a.action=='export':
  check(a.confirmed,'请在用户确认后追加 --confirmed')
  movie=movie_file(export(p))
  print(movie)
  if a.task:
   job=read(a.task);dest=a.task.parent/'output'
   check(job['scope']==a.scope and job['kind']=='video' and job['task']==a.task.parent.name and dest.resolve()==dest and dest.is_dir(),'生成任务不匹配')
   tmp=dest/(movie.parent.name+'.tmp')
   shutil.copyfile(movie,tmp)
   tmp.rename(dest/('code-'+p.name+'-'+movie.parent.name+movie.suffix))
