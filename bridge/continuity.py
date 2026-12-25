import os,json,re,uuid,subprocess
from pathlib import Path
from clockrate import fps,dims
from workflow import check
def group(rows,ordered):
 scene=seg=0;prev=None;last=None
 for r,u in zip(rows,ordered):
  loc=next(iter(re.findall('办公室|会场|展馆|街道|展台|医院|药店|仓库|海边|室内|室外',r['picture'])),None)
  if not scene or loc and prev and loc!=prev or re.search('转场至|切至|次日|另一边',r['picture']) or u['kind']=='ending':
   scene+=1;seg=0;last=None
  prev=loc or prev
  if last!=r['originalRow'] or u['kind'] not in ('cover','pause'):seg+=1
  last=r['originalRow']
  u.update(scene='场%02d'%scene,segment='段%02d'%seg)
def references(w,c,brief,data,idx,s,x):
 import visual_memory,shot_media,direct,motion,relay
 text=' '.join(str(c.get(k,'')) for k in ['line','desc','original','role'])+' '+brief['requirements']
 refs=re.split('[；;\n]',visual_memory.profile(w).get('refs',''))
 brief.update(sceneId=c.get('scene',''),segment=c.get('segment',''),references=[v for v in refs if '=' in v and v.partition('=')[0].strip() and v.partition('=')[0].strip() in text])
 if not x.get('boundary') or brief['kind']!='video':return
 try:a,b=shot_media.slot(s,idx,data)
 except ValueError:return
 for name,fr in [('previous',a-1),('next',b)]:
  try:
   r=next(v for v in data if v[0]=='V1' and direct.frames(v)[0]<=fr<direct.frames(v)[1])
   img=motion.thumb(w,r[6],direct.source_in(w,r)+(fr-direct.frames(r)[0])/fps())
   img.save(relay.task_dir(w,brief['task'])/(name+'.jpg'))
   brief[name]=name+'.jpg'
  except Exception:brief[name]='无可用边界帧'
def card(w,x,h,a,n,jobs):
 import environment,visual_memory as vm
 home=Path(os.environ.get('AICUT_REMOTION_HOME',r'E:\AppData\remotion'))
 node=environment.node(w.tools/'motion')
 check((home/'node_modules/@remotion/renderer').is_dir() and node.is_file(),'未安装 Remotion，取消勾选可使用原引擎')
 check(len(x['copy'])<=160 and len(x.get('sub',''))<=48,'标题或副标题过长')
 key=uuid.uuid4().hex;d=w.d/'motion'/key;d.mkdir(parents=True)
 b=vm.profile(w);colors=dict(accent='#65EAC4',base='#102338',ink='#FFFFFF')
 colors.update(zip(colors,b.get('colors',[])))
 p=dict(width=dims()[0],height=dims()[1],fps=fps(),frames=n,text=x['copy'],sub=x.get('sub',''),font=b.get('font',''),kind='card',motion='rise',tempo=.25,title=False,brandId=vm.key(b['name']) if b else '',visual=dict(recipe='remotion-card',category='opening'),**colors)
 if x.get('studioRecipe'):
  p.update(x['studioRecipe']);p['studioRecipe']=True;p['visual']['recipe']='Studio · '+p['模板']
 recipe=d/'recipe.json';movie=d/'card.mp4';recipe.write_text(json.dumps(p),'utf8')
 tmp=home/'tmp';tmp.mkdir(exist_ok=True)
 env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),npm_config_cache=str(home/'npm-cache'))
 proc=subprocess.run([node,Path(__file__).with_name('remotion-card.cjs').resolve(),recipe.resolve(),movie.resolve()],cwd=home,env=env,capture_output=True,timeout=240,creationflags=subprocess.CREATE_NO_WINDOW)
 check(not proc.returncode and movie.is_file(),'Remotion 渲染失败，可取消勾选切回原引擎。'+proc.stderr.decode('utf8','replace')[:150])
 while len(jobs)>=80:jobs.pop(next(iter(jobs)))
 jobs[key]=(w.target,a,a+n,(h[4],h[8]),movie,x['version'])
 return dict(key=key,url=w.register(movie)['url'],frame=a,sequence=h[2],kind='card',output='Remotion · '+p.get('模板','标题卡')+' · MP4')

def write_srt(w,lines):
 from captions import stamp
 dest=w.d/('linked-'+uuid.uuid4().hex[:12]+'.srt')
 dest.write_text('\n\n'.join(f'{j}\n{stamp(a/fps())} --> {stamp(b/fps())}\n{t}' for j,(a,b,t) in enumerate(lines,1))+'\n','utf-8-sig')
 return dest
def caption(w,x):
 import studio,shot_media,direct
 w.active(x['version']);s=studio.read(w);i=x['index']
 check(s['rev']==x['rev'] and 0<=i<len(s['shots']),'请刷新分镜')
 _,data=direct.current(w);a,b=shot_media.slot(s,i,data)
 c=s['shots'][i];text=c.get('line') or c.get('voice')
 check(text,'此镜没有台词')
 return dict(message='仅更新本镜字幕草稿，原轨未改 · '+str(write_srt(w,[(a,b,text)])))
