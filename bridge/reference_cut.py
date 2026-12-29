"""Explicit uploads only. Never called by the director's first-cut pipeline."""
import tempfile,uuid,statistics,threading,urllib.parse,re
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import astra,studio,sound,sound_design,edit_recipe
from workflow import check
from clockrate import fps
gate=threading.Lock()
def beats(w,path,seconds,start=0):
 try:
  raw=sound.ff(w,'-ss',max(0,start),'-i',path,'-t',seconds,'-vn','-ar',8000,'-ac',1,'-f','f32le','-').stdout
  if len(raw)>8000:
   data=sound_design.features(np.frombuffer(raw,'<f4'))
   return [round(float(i),2) for i in (data['beats'] or data['attacks']) if 0<i<seconds]
 except Exception:pass
 return []
def grid(frames,ids):
 sheet=Image.new('RGB',(4*192,((len(ids)+3)//4)*130),'#15191e')
 pen=ImageDraw.Draw(sheet)
 for j,i in enumerate(ids):
  x,y=j%4*192,j//4*130
  sheet.paste(Image.fromarray(frames[i]),(x,y));pen.text((x+4,y+109),'%.1fs'%(i/10),fill='white')
 return sheet
def probe(w,f,level):
 seconds=studio.length(w,f)
 check(0<seconds<=300,'请选用 5 分钟以内的视频片段')
 if level=='auto':level='high' if seconds<=20 else 'medium' if seconds<=120 else 'low'
 threshold,gap,limit={'low':(40,35,8),'medium':(27,9,16),'high':(17,3,32)}[level]
 r=sound.ff(w,'-i',f,'-t',seconds,'-an','-vf','fps=10,scale=192:108:force_original_aspect_ratio=decrease,pad=192:108:(ow-iw)/2:(oh-ih)/2','-pix_fmt','rgb24','-f','rawvideo','-')
 check(r.returncode==0 and r.stdout,'参考视频解码失败')
 frames=np.frombuffer(r.stdout,np.uint8).reshape(-1,108,192,3)
 tiny=frames[:,::4,::4].astype(np.int16)
 diff=np.abs(np.diff(tiny,axis=0)).mean(axis=(1,2,3))
 cuts=[0,len(frames)]
 for i in np.argsort(-diff):
  if diff[i]<threshold:break
  t=int(i)+1
  if min(abs(t-j) for j in cuts)>=gap:cuts.append(t)
 cuts.sort()
 spans=[(i,j) for i,j in zip(cuts,cuts[1:])]
 mids=[(i+j-1)//2 for i,j in spans]
 if len(mids)<4:mids=list(range(len(frames)))
 ids=sorted(set(mids[int(k)] for k in np.linspace(0,len(mids)-1,min(limit,len(mids)))))
 sheets=[grid(frames,ids[i:i+16]) for i in range(0,len(ids),16)]
 around=[v for i in sorted(cuts[1:-1],key=lambda c:diff[c-1],reverse=True)[:{'low':1,'medium':3,'high':5}[level]] for v in (i-1,i,i+1)]
 if around:sheets.append(grid(frames,around))
 # Reuse the sampled frames. Estimates describe visual change, not object tracking.
 pulses=[]
 for a,b in spans[:48]:
  if b-a<4:continue
  energy=diff[a:b-1]
  peak=int(energy.argmax())
  if energy[peak]<2:continue
  curve=[round(float(g.mean()),1) for g in np.array_split(energy,min(len(energy),5))]
  pulses.append(dict(start=a/10,end=min(seconds,b/10),peak=(a+peak+1)/10,change=curve))
 return dict(motionBeats=pulses,level=level,seconds=seconds,cuts=[round(i/10,1) for i in cuts[:-1]]+[seconds],beats=beats(w,f,seconds)),sheets
def handle(w,h,n):
 import hashlib,json
 check(w.target and 0<n<=512*1024**2,'请选择 512 MB 以内的文件')
 name=Path(urllib.parse.unquote(h.headers['X-Name'])).name
 ext=Path(name).suffix.lower()
 asset=h.headers.get('X-Asset')=='1'
 check(ext in studio.MEDIA and (asset or ext not in ('.jpg','.jpeg','.png','.webp')),'请选择支持的视频或替换图片')
 root=w.d/'ref-cache';root.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(dir=root) as tmp:
  f=Path(tmp)/('sample'+ext);digest=hashlib.sha256()
  with f.open('wb') as dst:
   while n:
    chunk=h.rfile.read(min(1048576,n));check(chunk,'上传中断');dst.write(chunk);digest.update(chunk);n-=len(chunk)
  if asset:
   token=digest.hexdigest()+ext
   if not (root/token).exists():f.replace(root/token)
   return dict(key=token)
  req=urllib.parse.unquote(h.headers.get('X-Brief',''))[:350]
  level=h.headers.get('X-Level','auto')
  assets=[z for z in h.headers.get('X-Assets','').split(',') if z]
  check(len(assets)<=6 and all(re.fullmatch(r'[a-f0-9]{64}\.[a-z0-9]+',z) and (root/z).is_file() for z in assets),'请重新选择最多6个替换素材')
  script=[astra.brief(c) for c in studio.read(w)['shots']][:100]
  key=hashlib.sha256(json.dumps(['motion-v2',digest.hexdigest(),req,level,assets,script],ensure_ascii=False).encode()).hexdigest()
  cache=root/(key+'.json')
  if cache.exists():out=json.loads(cache.read_text('utf8'));out['cached']=True
  else:
   import motion,director_flow as df
   meta,sheets=probe(w,f,level)
   paths=[]
   for i,img in enumerate(sheets+[motion.thumb(w,root/z) for z in assets]):
    path=f.with_name(str(i)+'.jpg');img.save(path,quality=90);paths.append(path)
   task='根据时间码联系表分析参考片。motionBeats 是各段帧差峰值秒及分段强弱，光照变化也会造成峰值，不可据此断定动作。末尾 assetCount 张为替换素材。仅参考用户要求的维度。strategy 450字内分列采用、保留、替换、冲突调整。脚本优先，默认保留现有内容、人物、台词顺序和真实音长。仅参考节奏时不迁移内容。shots 写带时间的镜头说明。仅在要求分析动效或运镜时，按起势、加速、转折、落点和停留记录时间、位移方向、相对尺度与缓动，给出可编辑关键帧建议，未观察的不编造。若无脚本，story 按要求重构原创分镜，区分人物动作、台词与无声展示，不虚构商品功效。已有脚本则story为空。'
   plan=astra.decide(task,[dict(meta,request=req,assetCount=len(assets),script=script,beats=meta['beats'][:100])],dict(strategy='string',shots='string',story=df.array(picture='string',line='string',seconds='number')),paths)[0]
   durations=[round(b-a,3) for a,b in zip(meta['cuts'],meta['cuts'][1:])]
   rhythm='仅参考节奏，保留脚本顺序、人物和实际声音。等分阶段镜长中位秒数 '+str([round(float(np.median(g)),2) for g in np.array_split(durations,min(8,len(durations)))])+'。按内容映射，不按比例拉伸。'
   only=bool(re.search(r'(仅|只).{0,6}(节奏|快慢|剪点)',req))
   note=rhythm if only else req+' '+plan['strategy'][:550]
   profile=dict(id=key[:32],name='参考 · '+Path(name).stem[:36],median=statistics.median(durations),long=float(np.percentile(durations,90)),cuts=durations,count=len(durations),note=note)
   story=[dict(studio.shot({'画面描述':v['picture'],'台词':v['line'],'时长':str(v['seconds'])}),id='S%02d'%(j+1)) for j,v in enumerate(plan.get('story',[])[:100])] if not script else []
   out=dict(key=key,profile=profile,shots=plan['shots'][:5500],level=meta['level'],beats=len(meta['beats']),story=story,assets=[] if only else assets,rhythm=rhythm)
   edit_recipe.save_json(cache,out)
  if h.headers.get('X-Save')=='1':edit_recipe.save_json(edit_recipe.library(w)/'profiles'/(key[:32]+'.json'),out['profile'])
  return out
def attach(w,s,x):
 import json
 k=x.get('reference')
 if not k:return
 check(re.fullmatch('[a-f0-9]{64}',k),'参考记录无效')
 data=json.loads((w.d/'ref-cache'/(k+'.json')).read_text('utf8'))
 if not s['shots']:s.update(shots=data['story'],name='参考片重构')
 check(s['shots'],'请补充创意要求后重新分析或上传脚本')
 s['refAssets']=data['assets'] if not x.get('rhythmOnly') else []
def scene_plan(p,x,w,a,n):
 if p['kind'] not in 'compose imitate stick board strip actor teach idea book'.split():return
 styles='stick board strip actor teach idea book'.split()
 allowed=styles+'ui product reveal orbit tiles wave reaction chart badge scan'.split()
 seconds=n/fps()
 markers=[]
 if x.get('sync'):
  for row in sorted((r for r in getattr(w,'clips',[]) if re.fullmatch('A[0-9]+',r[0]) and r[5]=='online' and float(r[1])<=a/fps()<float(r[2])),key=lambda r:int(r[0][1:]),reverse=True)[:3]:
   markers=beats(w,row[6],min(seconds,float(row[2])-a/fps()),float(row[4])+a/fps()-float(row[1]))
   if markers:break
 scenes=[]
 for item in p.get('sequence',[])[:min(6,max(1,n//7))]:
  if p['kind'] in styles:item['visual']=p['kind']
  if item.get('visual') not in allowed:continue
  start=max(0,min(.94,float(item['start'])))
  if not scenes:start=0
  elif markers:
   near=min(markers,key=lambda v:abs(v-start*seconds))
   if abs(near-start*seconds)<.18:start=near/seconds
  if scenes and min(start-scenes[-1]['start'],1-start)*n<5:continue
  label=item.get('label','').strip()
  scenes.append(dict(start=start,visual=item['visual'],label=label if label in x['copy']+x.get('style','') else '',x=max(.27,min(.73,item['x'])),y=max(.27,min(.73,item['y'])),move=item['move'],action=item.get('action','wave'),face=item.get('face','happy')))
 if not scenes:scenes=[dict(start=0,visual=p['kind'] if p['kind'] in styles else 'orbit',label='',x=.5,y=.5,move='zoom')]
 if x['copy'] and ''.join(s['label'] for s in scenes).replace(' ','')!=''.join(x['copy'].split()):
  for i,s in enumerate(scenes):s['label']=x['copy'] if i==0 else ''
 p.update(sequence=scenes,beatCount=len(markers),motion='rise')
