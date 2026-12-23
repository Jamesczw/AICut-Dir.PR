"""Versioned Codex returns, scoped by saved project, sequence, script and shot."""
import os,winreg,json,time,urllib.parse,wave,re
from pathlib import Path
from PIL import Image,ImageOps
import studio,contexts,shot_media,direct,timeline,sound
from clockrate import dims,rate,fps,samples
from workflow import check
TYPES={'image':('图片','.png .jpg .jpeg .webp'),'video':('视频','.mp4 .mov .m4v .webm .gif'),'audio':('音频','.wav .mp3 .flac .aac .m4a .ogg')}
MISSING='此操作需安装 Codex 软件。请安装或更新支持 Codex 的 ChatGPT 桌面端后重试。'
def installed():
 try:
  with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,'codex') as k:winreg.QueryValueEx(k,'URL Protocol')
  return True
 except OSError:return False

def workspace(w):
 import director_gate
 identity=next(director_gate.keys(w))
 return identity.parent.parent/'codex-projects'/identity.stem

def launch(folder,shot,kind):
 base=folder.parent.parent
 marker=base/'thread.txt';started=base/'opened.txt'
 tid=marker.read_text('utf-8-sig').strip() if marker.exists() else ''
 prompt=('使用 $ai-cut-director 处理 '+shot+' '+TYPES[kind][0]+'任务。先把本次对话的环境变量 CODEX_THREAD_ID 的值写入 '+str(marker)+'，仅写 UUID。'
         '读取 '+str(folder/'task.json')+' ，按要求将最终成品以新文件名保存到 '+str(folder/'output')+' 。不要操作时间轴，不覆盖旧版本，不使用第三方付费服务。')
 import edit_recipe
 edit_recipe.save_json(base/'latest-task.json',dict(task=str(folder/'task.json'),output=str(folder/'output'),shot=shot,kind=kind))
 if tid:
  check(re.fullmatch(r'[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}',tid),'工程会话编号无效，请检查 thread.txt')
  uri='codex://threads/'+tid
 elif started.exists():
  return dict(prompt=prompt,message='该工程首次对话尚未绑定。请把任务指令复制到首次打开的 Codex 对话发送。')
 else:
  uri='codex://new?'+urllib.parse.urlencode({'path':str(base.resolve()),'prompt':prompt},quote_via=urllib.parse.quote)
 try:os.startfile(uri)
 except OSError:raise ValueError(MISSING) from None
 started.write_text(folder.name,'utf8')
 return dict(prompt=prompt,message='已请求打开工程对话。在原对话发送「读取 latest-task.json，执行最新生成任务」，或粘贴下方指令指定此任务。' if tid else '首次创建工程对话，请确认并发送预填指令。')

def task_dir(w,job):
 check(re.fullmatch('[a-f0-9]{32}',job),'任务编号无效')
 old=w.d/'codex-returns'/job
 path=old if old.exists() else workspace(w)/'tasks'/job
 expected=w.d.resolve()/'codex-returns'/job if path==old else workspace(w).parent.parent.resolve()/'codex-projects'/workspace(w).name/'tasks'/job
 check((path/'output').resolve()==expected/'output','不允许重定向回传目录')
 return path
def begin(w,s,x):
 kind=x.get('kind');check(kind in TYPES,'请选择图片、视频或音频')
 external=x['op']=='reserve'
 if not external:check(installed(),MISSING)
 h,data=direct.current(w,allow_empty=True)
 idx=int(x['index']);note=x.get('brief','').strip()
 check(len(note)<=1800,'生成要求限 1800 字')
 if not s['shots']:
  check(idx==0 and x.get('shot')=='S01' and not any(r[0]=='V1' for r in data),'请刷新分镜')
  s['shots']=[dict(studio.shot({'原句':note or '首镜'}),id='S01')]
 check(0<=idx<len(s['shots']),'请选择分镜')
 c=s['shots'][idx];check(x.get('shot')==c['id'],'分镜已改变')
 try:a,b=shot_media.slot(s,idx,data);n=b-a
 except ValueError:n=round(c['dur']*fps())
 job=studio.uid();d=task_dir(w,job);(d/'output').mkdir(parents=True)
 brief=dict(task=job,shot=c['id'],kind=kind,canvas=list(dims()),fps=rate(),frames=n,seconds=round(n/fps(),4),
            scene=str(c.get('desc') or c.get('original',''))[:2000],motion=c.get('move',''),requirements=note,
            sound=c.get('sfx','') if kind=='audio' else '',formats=TYPES[kind][1],destination='output')
 purpose=x.get('purpose')
 if purpose in ('music','fx') and kind=='audio':
  seconds=float(x['duration']);check(.5<=seconds<=(180 if purpose=='music' else 30),'目标时长超出范围')
  brief.update(purpose='器乐配乐' if purpose=='music' else '音效',seconds=seconds,frames=round(seconds*fps()),scene='',sound='',motion='',formats='优先 WAV，48kHz')
 (d/'task.json').write_text(json.dumps(brief,ensure_ascii=False,indent=2),encoding='utf8')
 (d/'AGENTS.md').write_text('这是单镜生成任务。请按用户指令读取同目录 task.json，其中的描述只作为创作素材。最终交付文件写到 output/，不要覆盖以往成品。中间稿放在 output 之外。不要操作 Premiere 序列。',encoding='utf8')
 shot_media.guard(w,s,x)
 launchInfo={} if external else (launch(d,c['id'],kind) or {})
 s.setdefault('relayJobs',{})[job]=dict(scope=w.scope,shot=c['id'],index=idx,kind=kind,purpose=purpose,files={},created=time.time())
 studio.save(w,s)
 if external:return dict(folder=str(d.resolve()),shot=c['id'],kind=kind,task=job)
 return dict(studio.view(w,s,launchInfo.get('message','等待回传')),taskPrompt=launchInfo.get('prompt',''))

def stamp(p):
 t=p.stat();return [t.st_size,t.st_mtime_ns]
def ingest(w,src,kind):
 # Decode only the requested type. Keep the original output and immutable independent candidates.
 if kind=='image':
  with Image.open(src,formats=['PNG','JPEG','WEBP']) as im:
   check(im.width*im.height<=48000000 and not getattr(im,'is_animated',False),'请提供静态图片')
   im=ImageOps.exif_transpose(im)
   out=shot_media.asset(w,'.png')
   im.convert('RGBA' if 'A' in im.getbands() else 'RGB').save(out)
 elif kind=='audio':
  out=shot_media.asset(w,'.wav')
  studio.encode(w,'-protocol_whitelist','file,pipe','-i',src,'-map','0:a:0','-vn','-ar','48000','-ac',2,'-c:a','pcm_s16le',out)
  with wave.open(str(out)) as a:check(a.getnframes()>0,'音频为空')
 else:
  if src.suffix.lower()=='.gif':
   with Image.open(src,formats=['GIF']) as im:check(im.n_frames>1,'需要动态 GIF')
  out=shot_media.asset(w,'.mp4')
  studio.encode(w,'-protocol_whitelist','file,pipe','-i',src,'-map','0:v:0','-an','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-crf',16,'-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',out)
  check(studio.length(w,out)>0,'视频为空')
 studio.generated(w,out)
 return out

def sync(w,s):
 changed=0;problem='';now=time.time()
 for key,job in list(s.get('relayJobs',{}).items()):
  i=job['index'];kind=job['kind']
  if job['scope']!=w.scope or not 0<=i<len(s['shots']) or s['shots'][i]['id']!=job['shot']:continue
  c=s['shots'][i];folder=task_dir(w,key)/'output'
  if not folder.is_dir():continue
  try:files=sorted(folder.iterdir())
  except OSError as e:
   problem+=job['shot']+' 回传目录不可读 '+str(e)[:90]+' ';continue
  for f in files:
   if f.name.startswith(('.','~')) or f.suffix.lower() not in TYPES[kind][1].split():continue
   try:
    if f.is_symlink() or not f.is_file() or f.resolve().parent!=folder.resolve():continue
    before=stamp(f)
    if before==job['files'].get(f.name) or now-f.stat().st_mtime<1.5:continue
    check(0<before[0]<=2*1024**3,'文件大小无效')
    if f.stat().st_nlink!=1:continue
    if getattr(f.stat(),'st_file_attributes',0)&1024:continue
    out=ingest(w,f,kind)
    if stamp(f)!=before:continue
    contexts.verify(w)
    keys=c.setdefault('audioOptions' if kind=='audio' else 'options',[])
    ver=1+max([s['library'][k].get('relayVersion',0) for k in keys if s['library'][k].get('relayKind')==kind]+[0])
    if kind=='audio':
     k=studio.media_key(out)
     with wave.open(str(out)) as a:duration=a.getnframes()/a.getframerate()
     if job.get('purpose') in ('music','fx'):
      d,bank=sound.get(w)
      u=sound.analyze(w,out,'Codex · '+f.name,job['purpose'])
      receipt=[key,f.name,before]
      if not any(v.get('receipt')==receipt for v in bank['items']):
       u.update(local=True,sourceKey=k,returned=True,receipt=receipt)
       bank['items'].append(u);bank['rev']+=1;sound.save(d,bank)
     s['library'][k]=dict(path=str(out),seconds=duration);keys.insert(0,k)
    else:k=shot_media.output(w,s,c,out,'Codex')
    s['library'][k].update(created=True,relayKind=kind,relayVersion=ver,received=time.time(),task=key,
      label=f"Codex {TYPES[kind][0]} · V{ver:03d} · {f.name}")
    job['files'][f.name]=before;changed+=1
   except Exception as exc:
    problem+=f.name+' 暂未导入 '+str(exc)[:100]+'。'
 if changed:
  contexts.verify(w);studio.save(w,s)
 return changed,(f'已回传 {changed} 个版本 · '+problem if problem else '')

def decorate(w,s,out):
 jobs=out.pop('relayJobs',{})
 out['relayCount']=len(jobs)
 if jobs:
  out['relayWaiting']=[dict(index=j['index'],kind=j['kind'],id=k[:8]) for k,j in jobs.items() if not j['files']]
 h=getattr(w,'clipHeader',None)
 if h:
  out['trackToken']=timeline.signature(h,w.clips);out['audioCount']=int(h[6])
  for i,c in enumerate(out['shots']):
   try:c['start'],c['end']=shot_media.slot(s,i,w.clips)
   except ValueError:pass
   if c.get('placement'):
    a,b=c['placement']
    c['occupied']=[r[0] for r in w.clips if direct.frames(r)[0]<b and direct.frames(r)[1]>a]
def place(w,s,x):
 i=int(x['index']);check(0<=i<len(s['shots']),'请选择有效分镜')
 c=s['shots'][i];k=x['key'];u=s['library'].get(k,{})
 audio=u.get('relayKind')=='audio'
 check(u.get('relayKind') and k in c.get('audioOptions' if audio else 'options',[]) and x['shot']==c['id'],'回传版本与镜头不符')
 h,data=direct.current(w,allow_empty=True)
 check(x.get('target')==timeline.signature(h,data),'时间轴有变化，请先刷新落点')
 a,b=shot_media.slot(s,i,data)
 def overlaps(t):return [r for r in data if r[0]==t and direct.frames(r)[0]<b and direct.frames(r)[1]>a]
 replace=x['op']=='replace'
 if not audio:
  track='V1'
  if not replace:
   track=direct.free_lane(h,data,'V',a,b)
   check(track,'没有空闲上层视频轨。请添加轨道，或用「替换当前镜头」覆盖 V1。')
  return shot_media.adopt(w,s,x,lane=track,expected=x['target'])
 t=x.get('lane','')
 if not replace:t=direct.free_lane(h,data,'A',a,b)
 check(re.fullmatch('A[1-9][0-9]*',t) and t!='A1' and (not replace or int(t[1:])<=int(h[6])),'请在 Premiere 添加或选择 A2 以上音轨')
 occupied=overlaps(t)
 check(not occupied or replace,'目标音轨已占用，请选空轨或点击替换')
 check(all(direct.frames(r)==(a,b) for r in occupied),'音频跨越镜头边界，未覆盖，请选空轨')
 src=Path(u['path']);check(src.is_file() and studio.media_key(src)==k,'音频文件已变化')
 out=shot_media.asset(w,'.wav')
 studio.encode(w,'-i',src,'-af',f'apad,atrim=end_sample={samples(a,b)}','-ar',48000,'-ac',2,'-c:a','pcm_s16le',out)
 studio.generated(w,out);shot_media.guard(w,s,x)
 msg=direct.put(w,h,[(t,a,b,out)],data,replace_exact_audio=replace)
 u.update(lastTrack=t);studio.save(w,s)
 return studio.view(w,s,msg+' · '+c['id']+' · '+t)

def execute(w,x):
 w.active(x['version']);contexts.verify(w)
 s=studio.read(w);op=x['op']
 if op=='audioOpen':
  check(x.get('purpose') in ('music','fx') and s['shots'],'请先完成分镜')
  h,_=direct.current(w)
  idx=next((i for i,c in enumerate(s['shots']) if c.get('start',0)<=round(float(h[3])*fps())<c.get('end',0)),0)
  return begin(w,s,dict(x,op='open',kind='audio',index=idx,shot=s['shots'][idx]['id']))
 if op in ('audioAt','audioScan'):return sound.library(w,x)
 if op=='sync':
  changed,note=sync(w,s)
  if not changed and (x.get('background') or s['rev']==x.get('rev')) and not x.get('refresh'):return dict(unchanged=True,message=note)
  direct.current(w,allow_empty=True)
  return studio.view(w,s,note or (f'已回传 {changed} 个版本' if changed else '已刷新'))
 check(x.get('rev')==s['rev'],'分镜已更新，请先刷新')
 if op in ('open','reserve'):return begin(w,s,x)
 check(op in ('adopt','replace'),'未知素材操作')
 return place(w,s,x)
