"""Local transparent overlays and optional music/effects for a validated Premiere cut."""
from pathlib import Path
import re,uuid,math
from PIL import Image,ImageDraw
import sound,studio,direct,edit_recipe as er
from clockrate import dims,rate,fps,samples
from workflow import check

def sample(w,f,sec,size=(144,220)):
 x,y=size
 vf=f'format=rgba,scale={x}:{y}:force_original_aspect_ratio=decrease,pad={x}:{y}:(ow-iw)/2:(oh-ih)/2:color=black@0,format=rgba'
 r=sound.ff(w,'-ss',max(0,sec),'-i',f,'-frames:v',1,'-vf',vf,'-f','rawvideo','-')
 if len(r.stdout)!=x*y*4:return None
 return Image.frombytes('RGBA',size,r.stdout)

def render(w,d,row):
 a,b=row['a'],row['b'];n=b-a;lane=row['lane'];f=Path(row['path'])
 check(n>0 and studio.media_key(f)==row['key'],'源文件变化或时间无效 '+f.name)
 audio=lane.startswith('A')
 check(lane in ('V2','V3','A2','A3'),'禁止写入主轨')
 dest=d/(lane+'_'+str(a)+'_'+re.sub(r'[^\w+一-龥-]','_',f.stem)[:36]+'_'+uuid.uuid4().hex[:7]+('.wav' if audio else '.mov'))
 if audio:
  count=samples(a,b)
  gain=-29 if lane=='A3' else -19
  studio.encode(w,'-i',f,'-vn','-af',f'atrim=duration={n/fps()},loudnorm=I={gain}:TP=-3:LRA=8,aresample=48000,apad,atrim=end_sample={count},afade=t=in:d=0.025,afade=t=out:st={max(0,n/fps()-.18)}:d=0.18','-ac',2,'-c:a','pcm_s16le',dest)
 else:
  X,Y=dims();scale=float(row['width']);cy=float(row['y'])
  check(.1<=scale<=1 and 0<=cy<=1,'无效包装位置')
  size=max(2,int(X*scale)//2*2);height=Y if scale==1 else int(Y*.85)//2*2
  vf=f'fps={rate()},format=rgba,scale={size}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={X}:{Y}:(ow-iw)/2:max(0\\,min(oh-ih\\,{cy}*oh-ih/2)):color=black@0,format=rgba'
  if row.get('dy'):
   shift=int(row['dy']*Y)
   vf+=f',pad={X}:{Y+abs(shift)}:0:{max(0,shift)}:color=black@0,crop={X}:{Y}:0:{max(0,-shift)}'
  fade=min(4,n//4)
  vf+=f',tpad=stop_mode=clone:stop={n},fade=t=in:s=0:n={fade}:alpha=1,fade=t=out:s={n-fade}:n={fade}:alpha=1,format=yuva444p10le'
  args=['-loop','1','-framerate',rate()] if row['still'] else []
  studio.encode(w,*args,'-i',f,'-an','-vf',vf,'-frames:v',n,'-threads',4,'-c:v','prores_ks','-profile:v',4,'-pix_fmt','yuva444p10le',dest)
  img=sample(w,dest,n/fps()*.55)
  check(img is not None and img.getchannel('A').getextrema()[1]>10 and img.getchannel('A').getextrema()[0]<20,'包装画面为空或不透明 '+f.name)
 row.update(file=str(dest.resolve()),stamp=studio.media_key(dest.resolve()))
 return row

def preflight(h,before,rows,end):
 jobs=[]
 for r in rows:
  lane,a,b,f=r['lane'],r['a'],r['b'],Path(r['file'])
  check(re.fullmatch('[VA][1-9][0-9]*',lane) and 2<=int(lane[1:])<=int(h[7 if lane[0]=='V' else 6])+1,'缺少目标轨道 '+lane)
  check(0<=a<b<=end and studio.media_key(f)==r['stamp'],'成片区间或文件已变化')
  for t,x,y,_ in jobs:
   check(t!=lane or x>=b or y<=a,lane+' 计划片段重叠')
  for item in before:
   if item[0]==lane:
    x,y=direct.frames(item)
    check(x>=b or y<=a,lane+' 已有素材，保留人工剪辑')
  jobs.append((lane,a,b,f))
 return jobs

def commit(w,d,h,before,rows,end):
 import addon
 if not rows:return ''
 er.save_json(d/'layers-before.json',dict(header=h,records=before))
 tasks=sorted(rows,key=lambda r:(r['lane'][0],int(r['lane'][1:])))
 for item in tasks:item['name']=Path(item.get('path') or item['file']).name
 _,msg=addon.run_batch(w,h,before,'导演分轨',tasks)
 er.save_json(d/'layers-after.json',w.clips)
 return msg

def candidates(d,cfg):
 import director_flow as df
 pool={}
 if cfg.get('graphics') and (d/'overlays.json').exists():pool.update(df.load(d,'overlays'))
 if cfg.get('score') and cfg.get('audio')!='keep':
  used={r['src'] for r in df.load(d,'audio')['clips']}
  for key,item in df.load(d,'media').items():
   f=Path(item['path'])
   if cfg.get('proposal') and not re.search('音效|SFX|whoosh|impact|转场|提示音',str(f),re.I):continue
   if key in used or item['role']!='sound' or not key.startswith('A'):continue
   if re.search('配音|旁白|对白|台词|人声|voice|narrat',f.stem,re.I):continue
   if re.search('音效|音乐|配乐|BGM|SFX|music|whoosh|impact|转场|提示音|背景乐|鼓点',str(f),re.I):
    pool[key]=item
 return pool

def plan(w,d,cfg,notify):
 import director_flow as df
 pool=candidates(d,cfg)
 if not pool:return []
 ctx=df.visual_context(d,cfg);cuts=df.load(d,'final')['cuts'];end=cuts[-1]['b']
 rows=[];items={};result=[];skipped=[]
 for key,m in pool.items():
  f=df.srcfile(pool,key);items[key]=[f.name,round(m['secs'],3),m['still']]
  if not key.startswith('G'):continue
  notify('包装素材抽帧 · '+f.name)
  pics=[]
  for t in ((0,) if m['still'] else (.2,.55,.85)):
   img=sample(w,f,t*m['secs'])
   if img:
    bg=Image.new('RGB',img.size,'#32364a');bg.paste(img,(0,0),img);pics.append(bg)
  if pics:rows.append((key,(pics+[pics[-1]]*2)[:3]))
  else:items.pop(key);skipped.append(f.name+' 无有效画面')
 if not items:return []
 pics=df.sheet(d,'pack',rows,3) if rows else []
 payload=dict(request=ctx['request'],assets=items,seconds=end/fps(),fps=fps(),words=ctx['spokenTimeline'],
   cues=[[r['a']/fps(),r['cue']] for r in ctx['audio']['clips']],
   cuts=[[r['shot'],r['a']/fps(),r['b']/fps()] for r in cuts],
   titles=[[r.get('id'),r.get('title',''),r.get('sfx','')] for r in df.load(d,'storyboard')])
 if (d/'layerChoice.json').exists():ans=df.load(d,'layerChoice')
 else:
  ans=df.ask(d,'layerChoice','为已剪画面做独立包装和配乐。assets 为文件名、秒、是否静图。G开头看包装图和成片抽帧，读出真实文字，结合关键词时间、脚本、主体避让，V2 花字与数字、V3 logo/角标/辅助图。A开头为本地音频，仅根据文件名和时长选择明确匹配的A2音效、A3音乐，禁止对白。每个素材至多一次。不合适或重复的留空。start/end用成片秒，轨号仅表达层级，可同时叠加，系统会自动分轨，视频和音频不超源长。width为占屏宽度0.1到1，y为中心占屏高度0到1，竖屏透明动画优先1和0.5，海报最多0.48。音频这两项填1和0.5。cue写匹配依据。',payload,dict(placements=df.array(src='string',lane='string',start='number',end='number',width='number',y='number',cue='string')),pics+(sorted(d.glob('audit*.jpg')) or sorted(d.glob('sources*.jpg'))),notify)
 used=set()
 for v in sorted(ans['placements'],key=lambda v:v['start']):
  key=v['src'];m=pool.get(key);l=v['lane']
  if cfg.get('proposal') and l=='A3':continue
  if key not in items or key in used or l not in (('V2','V3') if key.startswith('G') else ('A2','A3')):continue
  a=max(0,round(v['start']*fps()));b=min(end,round(v['end']*fps()))
  if not m['still']:b=min(b,a+round(m['secs']*fps()))
  if a+5>b:continue
  width=max(.1,min(1.,v['width']));y=max(0,min(1,v['y']))
  if m['still']:width=min(width,.48 if re.search('画板|海报|poster',items[key][0],re.I) else .86)
  r=dict(path=m['path'],key=m['key'],still=m['still'],lane=l,a=a,b=b,width=width,y=y,cue=v['cue'])
  notify('渲染分轨 · '+l+' '+items[key][0])
  name='render-'+key
  try:
   if (d/(name+'.json')).exists():
    old=df.load(d,name)
    if all(old.get(k)==v for k,v in r.items()) and Path(old['file']).is_file() and studio.media_key(Path(old['file']))==old['stamp']:r=old
   if not r.get('file'):
    render(w,d,r);df.save(d,name,r);studio.generated(w,Path(r['file']))
   result.append(r);used.add(key)
  except (ValueError,OSError) as e:skipped.append(items[key][0]+' '+str(e)[:120])
 df.save(d,'layerSkipped',skipped+[items[k][0]+' 未选用或落点冲突' for k in items if k not in used])
 return result
