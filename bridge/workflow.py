from clockrate import fps,samples,dims,rate
import csv,json,sys,hashlib,subprocess,os,re,time,uuid,mimetypes,urllib.parse
from pathlib import Path
BASE=Path(__file__).resolve().parent
DIRECTOR=BASE.parent/'scripts/director.py'
EXT={'.mp4':'video/mp4','.mov':'video/quicktime','.webm':'video/webm','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.wav':'audio/wav','.mp3':'audio/mpeg','.m4a':'audio/mp4'}
def rows(f):
 if not f.is_file():return []
 with f.open(encoding='utf-8-sig',newline='') as src:return list(csv.DictReader(src))
def check(v,msg):
 if not v:raise ValueError(msg)
class Flow:
 def __init__(self,d,meta):
  self.d=d;self.project=d.parent;self.tools=d.parent.parent/'.director-tools';self.meta=meta;self.log=d/'feedback.jsonl';self.files={};self.video=Path(meta['review']);self.thumbs=[]
  file=self.video/'时间轴.html'
  if file.exists():
   self.thumbs=re.findall(r'"img":\s*"(data:image/jpeg;base64,[A-Za-z0-9+/=]+)"',file.read_text(encoding='utf8'))
 def ledger(self):return json.loads((self.project/'director.json').read_text(encoding='utf8'))
 def events(self):return [json.loads(l) for l in self.log.read_text(encoding='utf-8-sig').splitlines() if l] if self.log.exists() else []
 def register(self,path):
  f=Path(path)
  if not f.is_absolute():f=self.project.parent/f
  if f.suffix.lower() not in EXT or not f.is_file():return None
  key=hashlib.sha256(str(f).encode()).hexdigest()[:24];self.files[key]=f
  return dict(key=key,name=f.name,url='/media/'+(self.scope+'/' if hasattr(self,'scope') else '')+key,kind=EXT[f.suffix.lower()].split('/')[0])
 def settings(self):
  p=self.d/'panel-settings.json'
  return json.loads(p.read_text(encoding='utf8')) if p.exists() else dict(quality='high',edits={})
 def update_panel(self,x):
  self.active(x['version']);s=self.settings()
  if 'quality' in x:
   check(x['quality'] in ['high','medium','low'],'无效预设')
   s.update(quality=x['quality'],codec='H.264')
  else:
   n=str(x['phase']);j=str(int(x['row']));values=x['fields']
   fields={'1':['原句','画面动作','景别','素材要求','剪点转场','动效花字','声音'],'2':['台词','读音说明'],'3':['用途','理由与预览'],'4':['选用意见'],'5':['备注'],'6':['效果','参数'],'8':['字幕']}
   check(n in fields and 0<=int(j)<len(self.state()['steps'][n]['rows']),'请重新选择')
   check(values and all(k in fields[n] and isinstance(v,str) and len(v)<=1500 for k,v in values.items()),'内容过长或字段无效')
   s['edits'].setdefault(n,{})[j]=values
  tmp=self.d/'panel-settings.tmp';tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(self.d/'panel-settings.json')
  return dict(ok=True)
 def state(self):
  s=self.ledger();current=s['version'];st=s['stage'];versions={**s['approved'],str(st):current}
  steps={}
  for k,v in versions.items():
   folder=self.project/v
   steps[k]=dict(version=v,rows=rows(folder/'清单.csv'),note=(folder/'审核.md').read_text(encoding='utf-8-sig'),files=[x for f in sorted(folder.iterdir()) if (x:=self.register(f))])
  prefs=self.settings()
  for n,changes in prefs['edits'].items():
   if n in steps:
    for j,fields in changes.items():
     if int(j)<len(steps[n]['rows']):steps[n]['rows'][int(j)].update(fields)
  def stage(k):return steps.get(str(k),{}).get('rows',[])
  scripts={r['镜号']:r['原句'] for r in stage(1)}
  events=self.events();pool=[];clips=[]
  def add(f,label,shot,at=0,name=None):
   item=self.register(f)
   if item:
    item.update(label=label,shot=shot,at=float(at or 0))
    if name:item['name']=name
    pool.append(item)
    return item
  for row in stage(3):
   if row.get('候选路径'):add(row['候选路径'],row['用途'],row['镜号'],row['源入秒'] if re.fullmatch(r'[\d.]+',row['源入秒']) else 0)
  for row in stage(4):add(row['生成文件'],'生成候选',row['镜号'])
  for row in stage(2):add(row['音频'],'旁白试听',row['镜号'])
  for e in events:
   if 'upload' in e:add(self.d/'uploads'/Path(e['upload']).name,'本地补充',e['shot'],0,e['text'])
  native=[]
  if getattr(self,'target',None) and (self.d/'director-native.json').exists() and (self.d/'studio/current.json').is_file():
   import studio
   shared=studio.read(self)
   native=shared.get('shots',[])
  for name,a,b,f in self.meta['video'][0]:
   shot=name.split()[0] if name.split() else ''
   offset=0
   if len(clips)<len(native):
    c=native[len(clips)]
    if (c.get('start'),c.get('end'))==(a,b):
     shot=c['id'];scripts[shot]=c.get('line') or c.get('voice') or c['original'] or c['desc']
     if Path(shared['library'].get(c.get('pick'),{}).get('path',''))==Path(f):offset=c.get('offset',0)
   item=add(f,'当前剪辑',shot,offset)
   clips.append(dict(img=self.thumbs[len(clips)] if len(clips)<len(self.thumbs) else '',name=name,shot=shot,a=a,b=b,script=scripts.get(shot,''),item=item))
  if not clips:
   for i,shot in enumerate(dict.fromkeys(list(scripts)+[a['shot'] for a in pool])):
    clips.append(dict(name=shot,shot=shot,a=i,b=i+1,script=scripts.get(shot,''),item=None))
  return dict(quality=prefs["quality"],sequence=self.meta["name"],project=getattr(self,'label',self.project.name),version=current,phase=st,status=s['state'],approved=s['approved'],steps=steps,clips=clips,pool=pool,events=events,review=self.video.name,history=[{k:v for k,v in e.items() if k!='hashes'} for e in s['history']],hasVideo=not self.meta.get('retimed') and (self.video/'review.mp4').is_file(),fps=self.meta['fps'],size=self.meta.get('size','1080x1920'))
 def active(self,v):
  s=self.ledger();check(v==s['version'],'版本已经变化，请刷新');return s
 def record(self,x,upload=None):
  s=self.active(x['version']);index=int(x['index']);state=self.state()
  check(0<=index<len(state['clips']),'无效镜头');c=state['clips'][index]
  kind=x['kind'];text=x.get('text','').strip();key=x.get('key','')
  check(kind in ['采用','替换','修改','AI生成','上传'],'无效操作')
  if kind in ['采用','替换']:
   item=next((a for a in state['pool'] if a['key']==key and a['at']==float(x.get('at',0))),None)
   check(item,'请先选择候选素材')
   text=item['name']+' · '+str(item['at'])+'s '+text
  if upload:text=upload[1]
  check(kind!='上传' or upload,'请选择文件')
  check(0<len(text)<=2000,'请填写修改意见或生成需求')
  frame=int(x.get('frame',c['a']));check(c['a']<=frame<c['b'],'镜头已变化，请重新定位')
  rec=dict(version=s['version'],id=uuid.uuid4().hex,kind=kind,text=text,clip=c['name'],shot=c['shot'],frame=frame,index=index,at=time.strftime('%Y-%m-%d %H:%M:%S'))
  if x.get('target'):
   target=x['target']
   check(target['a']<=frame<target['b'],'选择与当前版本不符')
   rec.update(premiere=target,clip=target['track']+' · '+target['name']+' / '+c['name'])
  if upload:rec.update(upload=upload[0])
  if kind in ['采用','替换']:rec.update(key=key,source=str(self.files[key]),sourceIn=item['at'])
  with self.log.open('a',encoding='utf8') as f:f.write(json.dumps(rec,ensure_ascii=False)+'\n')
  return rec
 def decide(self,x):
  s=self.active(x['version']);action=x['action'];note=x.get('text','').strip()
  check(action in ['approve','revise'] and s['state'] in ('draft','review'),'只有已提交的当前阶段可审批')
  check(x.get('confirmed')==s['version']+'/'+action,'请再次确认本版操作')
  check(len(note)<=2000 and (note or action=='approve'),'请填写退回原因')
  check(len(self.events())==x.get('revision'),'其他窗口已更新，请刷新再确认')
  args=[sys.executable,'-B',str(DIRECTOR),str(self.project),action,'--version',s['version'],'--note','审片台 · '+(note or '确认通过本阶段')]
  if action=='approve':
   ev=self.events();done={e['ref']:e['done'] for e in ev if e.get('ref')}
   pending=[e for e in ev if e.get('version')==s['version'] and e.get('kind') in ('AI生成','替换','修改') and not done.get(e['id'])]
   check(not pending,'有未结修改、替换或生成需求，请先退回修改或处理记录')
   if s['stage']==3:
    ids=[r['资产号'] for r in rows(self.project/s['version']/'清单.csv') if r['处理']=='生成']
    check(ids==x.get('assets',[]),'请逐项核对生成计划')
    if ids:args+=['--assets',*ids]
  if hasattr(self,'target'):
   import contexts
   contexts.verify(self)
  disposition=x.get('disposition')
  if disposition:
   check(hasattr(self,'target') and action=='approve' and s['stage'] in (7,8) and s['state']=='draft' and disposition in ('manual','skip'),'当前阶段不可跳过')
   args+=['--panel','--disposition',disposition]
   args[args.index('--note')+1]='审片台 · '+('已人工完成' if disposition=='manual' else '跳过本阶段')+' '+note
  if action=='approve' and s['state']=='draft' and not disposition:
   folder=self.project/s['version']
   if s['stage'] in (1,3,5,2) and not rows(folder/'清单.csv') and (self.d/'studio/current.json').is_file():
    import timeline
    records=timeline.review_rows(self,s['stage'])
    if records:
     with (folder/'清单.csv').open('a',encoding='utf8',newline='') as dest:csv.writer(dest).writerows(records)
     with (folder/'审核.md').open('a',encoding='utf8') as note_file:note_file.write('\n已核对 Premiere 工作台记录，共 '+str(len(records))+' 条。\n')
   if s['stage']==8 and not rows(folder/'清单.csv'):
    import direct
    h,tracks=direct.current(self)
    items=[]
    for r in tracks:
     src=Path(r[6])
     if r[0].startswith('V') and src.parent.parent==self.d/'motion' and (src.parent/'recipe.json').is_file():
      info=json.loads((src.parent/'recipe.json').read_text(encoding='utf8'))
      if info.get('title'):items.append([r[3],r[1],r[2],info['text']])
    if items:direct.table(folder,items,'已确认当前序列内的花字。')
   if s['stage']==6 and not rows(folder/'清单.csv'):
    import direct
    h,tracks=direct.current(self)
    direct.table(folder,[[r[3] or '画面',r[1]+'–'+r[2],r[0],'当前序列',h[1],r[6],'Premiere'] for r in tracks if r[0].startswith('V')],'按实际可见轨道确认视觉包装，包括保留原画的镜头。')
   if s['stage']==7:
    import direct,sound
    if hasattr(self,'target'):direct.current(self)
    direct.audioTable(self,sound.get(self)[1],folder)
   check(rows(folder/'清单.csv'),'请先识别字幕或制作花字，也可选择已人工完成或跳过本阶段' if s['stage']==8 else '请先完成本阶段制作')
   sub=subprocess.run([sys.executable,'-B',str(DIRECTOR),str(self.project),'submit','--version',s['version']],capture_output=True,encoding='utf8',env={**os.environ,'PYTHONUTF8':'1'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   check(not sub.returncode,sub.stderr[-320:])
  r=subprocess.run(args,capture_output=True,encoding='utf8',env={**os.environ,'PYTHONUTF8':'1'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  check(not r.returncode,r.stderr[-360:])
  new=self.ledger()['version']
  if action=='revise' and s['stage']==7:
   import shutil
   old=self.d/'sound'/s['version']/'bank.json';dest=self.d/'sound'/new
   if old.exists():
    dest.mkdir(parents=True,exist_ok=True);shutil.copy2(old,dest/'bank.json')
  return {'version':new,'stage':self.ledger()['stage']}
 def prepare(self,x):
  self.active(x['version'])
  target=x['target'];check(target['track']=='V1','自动替换仅适用 V1 主画面')
  name,a,b,_=self.meta['video'][0][int(x['index'])]
  check(a==target['a'] and b==target['b'] and x['kind']=='替换','剪点已更新')
  self.state()
  src=self.files[x['key']];at=float(x.get('at',0))
  check(0<=at<100000 and EXT[src.suffix.lower()].split('/')[0] in ['video','image'],'请选择视频或图片')
  import sound
  key=uuid.uuid4().hex;folder=self.d/'replacements';folder.mkdir(exist_ok=True)
  dest=folder/(key+'.mp4')
  opts=['-loop','1'] if EXT[src.suffix.lower()].startswith('image') else ['-ss',str(at)]
  cmd=[*opts,'-i',str(src),'-an','-vf',f'fps={rate()},scale={dims()[0]}:{dims()[1]}:force_original_aspect_ratio=increase,crop={dims()[0]}:{dims()[1]},setsar=1','-frames:v',str(b-a),'-c:v','libx264','-threads','6','-crf','15','-preset','veryfast','-pix_fmt','yuv420p','-progress','pipe:1',str(dest)]
  result=sound.ff(self,*cmd)
  frames=re.findall(rb'frame=\s*(\d+)',result.stdout)
  check(result.returncode==0 and frames and int(frames[-1])==b-a,'素材不足或无法解码，请换用更长的片段')
  return dict(key=key,a=a,b=b,id=target['id'])
 def upload(self,handler,n):
  v=self.ledger()['version'];check(v.split('_')[-1]==handler.headers['X-Version'],'版本已经变更')
  name=Path(urllib.parse.unquote(handler.headers['X-Name'])).name
  ext=Path(name).suffix.lower();check(ext in EXT and 0<n<=2*1024**3,'仅支持不超过 2 GB 的图片、视频或音频')
  folder=self.d/'uploads';folder.mkdir(exist_ok=True)
  path=folder/(uuid.uuid4().hex+ext)
  with path.open('xb') as f:
   while n:
    part=handler.rfile.read(min(n,1048576));check(part,'上传中断')
    f.write(part);n-=len(part)
  return self.record(dict(version=v,index=handler.headers['X-Clip'],kind='上传'),(path.name,name))

