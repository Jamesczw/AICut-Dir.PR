from clockrate import fps,samples,dims,rate
from pathlib import Path
from workflow import check,rows
from mcp import root,invoke
import sys,json,os,uuid,csv,subprocess as sp,re,io,difflib
import sound,captions
def current(w,allow_empty=False,timeline=True,inspect=False):
 import mcp,contexts
 check(getattr(w,'target',None) and mcp.target.get()==w.target,'请连接当前 Premiere 序列')
 lines=invoke('timeline-read').splitlines();h=lines[0].split('\t')
 check(len(h)>=12 and h[9]=='TIMELINE2','请关闭并重新打开 Premiere 扩展以加载新版桥接')
 check((h[1],h[5])==w.target,'当前工程或序列已切换')
 import clockrate
 clockrate.configure(h[8],h[4])
 data=[l.split('\t') for l in lines[1:]]
 check(all(len(r)==8 for r in data),'轨道读回不完整，请重试')
 contexts.publish(w,h,data)
 check(allow_empty or any(r[0]=='V1' for r in data),'当前序列 V1 为空，请先完成视频粗剪')
 return h,data
def submit(w,h,before,body):
 import timeline,contexts,urllib.parse
 now,tracks=current(w,allow_empty=True)
 check(timeline.signature(h,before)==timeline.signature(now,tracks),'工程、序列或轨道已变化，未写入，请重新确认')
 key=uuid.uuid4().hex;folder=root()/'jobs';folder.mkdir(exist_ok=True)
 path=folder/(key+'.tsv')
 snapshot=''.join('\n'+'\t'.join(r) for r in tracks)
 payload=['PROJECT\t'+h[1],h[5],h[8]+' '+h[4],'SNAP\t'+urllib.parse.quote(snapshot,safe="-_.!~*'()")]+body
 path.write_bytes(('\r\n'.join(payload)).encode('utf-8-sig' if body[0] in ('NATIVE1','DIALOG1') or body[0].startswith('PATCH1') else 'utf8'))
 try:lines=invoke('timeline-write',sequence_key=key).splitlines()
 finally:path.unlink(missing_ok=True)
 hr=lines[0].split('\t')
 if body[0].startswith('VARIANT1\t'):return hr
 check(len(hr)>=12 and (hr[1],hr[5])==w.target,'写入回读目标不符，请检查当前序列')
 data=[r.split('\t') for r in lines[1:]]
 check(all(len(r)==8 for r in data),'轨道回读不完整')
 contexts.publish(w,hr,data)
 return data
def allocate(h,occupied,kind,a,b,preferred=2):
 # Half-open frame intervals. Respect compositing order and the host's locked tracks.
 check(kind in ('V','A') and 0<=a<b,'轨道区间无效')
 count=int(h[7 if kind=='V' else 6])
 tag='PATCH1:' if kind=='V' else 'ALOCK:'
 locked=next((v[len(tag):].split(',') for v in h if v.startswith(tag)),[])
 top=max([1]+[int(t[1:]) for t,x,y in occupied if t.startswith(kind) and t[1:].isdigit() and x<b and a<y])
 n=max(top+1,min(preferred,count+1))
 while str(n) in locked:n+=1
 return kind+str(n)

def free_lane(h,data,kind,a,b,preferred=2):
 return allocate(h,[(r[0],*frames(r)) for r in data],kind,a,b,preferred)

def frames(r):return round(float(r[1])*fps()),round(float(r[2])*fps())
def source_in(w,r):
 # Some Premiere versions report subclip-relative time. Keep SNAP unchanged.
 path=w.d/'director-native.json'
 if path.is_file():
  links=json.loads(path.read_text('utf8')).get('links',{})
  link=links.get(r[0]+':'+r[7])
  if link and Path(r[6])==Path(link['path']):
   return max(0,link['inTime']+float(r[4])-link['readTime'])
 return float(r[4])
def video_bridge(h):
 check(h[12:13]==['VONLY1'],'当前 Premiere 仍在运行旧桥接脚本。请关闭 AI Cut Director 面板后从「窗口 → 扩展」重新打开；若仍提示，请保存工程并重启 Premiere。')

def compatible(w,path):
 import hashlib
 p=Path(path)
 check(p.is_file(),'原素材不可读 '+p.name)
 folder=w.d/'media-links'
 check(p.resolve().drive.lower()==folder.resolve().drive.lower(),'Premiere 无法解析路径，跨卷不能建立兼容硬链接 '+p.name)
 folder.mkdir(exist_ok=True)
 st=p.stat()
 dest=folder/(hashlib.sha256(str((p,st.st_ino,st.st_mtime_ns,st.st_size)).encode()).hexdigest()[:24]+p.suffix)
 try:os.link(p,dest)
 except FileExistsError:pass
 except OSError as e:raise ValueError('无法建立同卷兼容硬链接 '+p.name+' '+str(e)) from e
 check(not dest.is_symlink() and dest.samefile(p),'兼容文件名冲突')
 return dest

def put(w,h,jobs,before,replace_lane=None,replace_exact_audio=False,position=None,code_node=None):
 if code_node is not None:
  check(len(jobs)==1 and len(jobs[0])==7 and re.fullmatch('[0-9]+',code_node),'选中片段标识无效')
  return _put(w,h,jobs,before,code_node=code_node)
 args=(replace_lane,replace_exact_audio,position)
 if len(jobs)!=1 or replace_lane or jobs[0][0] in ('S','V1','A1'):return _put(w,h,jobs,before,*args)
 row=list(jobs[0]);p=Path(row[3])
 try:return _put(w,h,jobs,before,*args)
 except Exception as exc:
  if '素材已移动' not in str(exc):raise ValueError(p.name+' · '+str(exc)) from exc
 row[3]=compatible(w,p)
 try:return _put(w,h,[row],before,*args)+' · 已使用同卷兼容链接'
 except Exception as exc:raise ValueError(p.name+' · 兼容路径写入失败 '+str(exc)) from exc

def audio_batch(w,h,jobs,data,expected=None,failed=None):
 import addon,studio
 items=[]
 for t,a,b,p in jobs:
  import creative
  try:key=studio.media_key(Path(p)) if expected is None or creative.stamp(str(p))==expected.get(str(p)) else ''
  except OSError:key=''
  items.append(dict(lane=t,a=a,b=b,file=str(p),name=Path(p).name,stamp=key))
 return addon.run_batch(w,h,data,'音乐音效',items,initial=failed)[1]

def _put(w,h,jobs,before,replace_lane=None,replace_exact_audio=False,position=None,code_node=None):
 rows=jobs;source=bool(rows and len(rows[0])==6)
 partial=bool(rows and len(rows[0])==7)
 prefix=['DIALOG1'] if len(rows)==1 and rows[0][0]=='A1' and not replace_lane and 'DIALOG1' in h else []
 if partial:
  check(any(field.startswith('PATCH1:') for field in h) and not replace_lane and all(re.fullmatch('V[1-9][0-9]*',t) and 0<=a<b and off>=0 and kind in ('video','still') and (j>0 if t=='V1' else j==0) for t,a,b,p,off,kind,j in rows),'单镜任务无效')
  jobs=[r[:4] for r in rows];prefix=['PATCH1'+('\t'+str(position) if position is not None else '')]
  if code_node is not None:prefix=['PATCH1\tCODE1\t'+code_node]
 if source:
  video_bridge(h)
  check(replace_lane=='V1' and all(t=='V1' and 0<=a<b and off>=0 and kind in ('video','still') for t,a,b,p,off,kind in rows),'原片任务无效')
  jobs=[r[:4] for r in rows]
 check(jobs and all(Path(p).is_file() and not re.search(r'[\t\r\n]',str(p)) for t,a,b,p in jobs),'素材缺失')
 for t,a,b,p in jobs:
  if t.startswith('A') and t!='A1':
   for r in before:
    if r[0]==t and frames(r)[1]>a and frames(r)[0]<b:
     if replace_exact_audio and len(jobs)==1 and frames(r)==(a,b):continue
     check(Path(r[6]).parent.parent==w.d/'sound' and (Path(r[6]).parent/'配音方案.json').is_file() and frames(r)==(a,b),t+' 已有手动片段或落点发生变化，请先移开该片段')
 data=submit(w,h,before,prefix+(['SOURCE'] if source else [])+(['FULL\t'+replace_lane] if replace_lane else [])+['\t'.join(map(str,r)) for r in rows])
 def unaffected(records):
  return sorted((r[0],frames(r),r[4],r[6]) for r in records if r[0]!=replace_lane and not any(t==r[0] and frames(r)[1]>a and frames(r)[0]<b for t,a,b,_ in jobs))
 if replace_lane:check([frames(r) for r in data if r[0]==replace_lane]==[(a,b) for t,a,b,p in jobs],'整轨回读不一致，请检查时间轴')
 check(unaffected(data)==unaffected(before),'相邻轨道发生变化，请撤销并检查声道映射')
 for t,a,b,p in jobs:
  check(t=='S' or any(r[0]==t and frames(r)==(a,b) and r[5]=='online' and Path(r[6])==Path(p) for r in data),f'{t} 第 {a} 帧回读异常，请检查当前序列')
 return '已写入当前序列 '+h[2]+' · '+str(len(jobs))+' 段'
def table(folder,records,note):
 f=folder/'清单.csv';head=f.read_text(encoding='utf-8-sig').splitlines()[0]
 with f.open('w',encoding='utf-8-sig',newline='') as stream:
  out=csv.writer(stream);out.writerow(head.split(','));out.writerows(records)
 (folder/'审核.md').write_text('# '+folder.name+'\n\n'+note+'\n',encoding='utf8')
def audioTable(w,s,folder):
 def shot(t):return next((n.split()[0] for n,a,b,p in w.meta['video'][0] if a<=round(t*fps())<b),'全片')
 records=[[shot(c['a']),'音乐' if c['kind']=='music' else '音效',str(c['a'])+'–'+str(c['b']),s['items'][c['item']]['name'],str(c['gain'])+' dB '+str(c['fade']),'待核对',c['title']] for c in s['cues'] if c['item']!=None]
 check(records,'请先选配音乐和音效')
 table(folder,records,'共 %d 个声音落点。请在当前序列试听并确认音源授权。'%len(records))
 (folder/'选配.json').write_text(json.dumps(s,ensure_ascii=False),encoding='utf8')
def sync(w,h,data):
 d,s=sound.get(w)
 for row in data:
  if not row[0].startswith('A') or row[0]=='A1':continue
  folder=Path(row[6]).parent
  if folder.parent!=w.d/'sound' or not (folder/'配音方案.json').exists():continue
  source=json.loads((folder/'配音方案.json').read_text(encoding='utf8'))
  for c in source['cues']:
   if (round(c['a']*fps()),round(c['b']*fps()))!=frames(row) or c['item']==None:continue
   idx=next((j for j,u in enumerate(s['items']) if u['path']==source['items'][c['item']]['path']),None)
   for dest in s['cues']:
    if idx!=None and all(dest[k]==c[k] for k in ['a','b','kind']):
     dest.clear();dest.update(c,item=idx)
 if s!=sound.get(w)[1]:
  s['rev']+=1;sound.save(d,s)
 return d,s
def caption_status(w):
 path=getattr(w,'captionProgress',None)
 if path:
  try:return json.loads(path.read_text('utf8'))
  except (OSError,ValueError):pass
 return getattr(w,'captionStage',{})

def apply(w,x):
 if x.get('op')!='caption':return _apply(w,x)
 w.captionStage=dict(text='读取 A1 原声')
 try:return _apply(w,x)
 finally:
  p=getattr(w,'captionProgress',None)
  w.captionProgress=None;w.captionStage={}
  if p:
   try:p.unlink(missing_ok=True)
   except OSError:pass

def _apply(w,x):
 state=w.active(x['version']);folder=w.project/x['version'];op=x['op']
 n=7 if op in ['sync','auto','use','render'] else 8 if op in ['caption','title'] else state['stage']
 if state['stage']!=n or state['state']!='draft':
  folder=w.d/'panel-edits'/str(n);folder.mkdir(parents=True,exist_ok=True)
  if n in [7,8] and not (folder/'清单.csv').exists():
   (folder/'清单.csv').write_text(('镜号,音轨,入出点,音源,增益与淡变,授权,试听' if n==7 else '镜号,开始秒,结束秒,字幕')+'\n',encoding='utf-8-sig')
 h,data=current(w)
 if op=='sync':

  sync(w,h,data);return dict(message='已经同步 '+h[2])
 if op in ['auto','use','render']:
  d,s=sound.get(w);check(s['rev']==x['rev'],'音频已更新，请刷新')
  if op!='render':
   result=sound.apply(w,x,commit=False);s=result['plan']
  meta=sound.render(w,d,s,xml=False)
  lanes=meta['audio']
  if len(lanes)==4 and int(h[6])==3 and 'GROW1' not in h:
   check(int(h[6])>=3 and len(lanes)==4,'请在当前序列添加足够音轨')
   clips=sorted(lanes[2]+lanes[3],key=lambda v:v[1]);merged=[]
   for name,a,b,p in clips:
    if merged and merged[-1][2]>a:
     _,l,e,q=merged.pop();dest=Path(p).with_name('cross_'+str(a)+'.wav')
     if sound.ff(w,'-i',q,'-i',p,'-filter_complex',f'[1:a]adelay={round((a-l)*1000/fps())}:all=1[m];[0:a][m]amix=inputs=2:normalize=0',dest).returncode:
      merged.append([name,l,e,q]);meta.setdefault('errors',[]).append(name+' 音乐衔接失败');continue
     merged.append([name,l,max(e,b),str(dest)])
    else:merged.append([name,a,b,p])
   lanes=lanes[:2]+[merged]
  jobs=[('A'+str(i+1),a,b,p) for i,lane in enumerate(lanes) if i for _,a,b,p in lane]
  if op=='use':
   c=s['cues'][int(x['cue'])];target=round(c['a']*fps())
   jobs=[j for j in jobs if j[1]<=target<j[2] and (j[0]=='A2')==(c['kind']=='fx') and (j[1]==target or len(lanes)==3)]
  failed=meta.get('failedAudio',[])
  if op=='use':failed=[r for r in failed if r['a']==target and (r['lane']=='A2')==(c['kind']=='fx')]
  check(jobs or failed or meta.get('errors'),'没有可写入的音频')
  msg=audio_batch(w,h,jobs,data,failed=failed)
  if meta.get('errors'):msg+=' · 跳过 '+ '、'.join(meta['errors'])
  if op!='render':sound.save(d,s)
  audioTable(w,s,folder)
  return dict(message=msg+' · A1 原声保留')
 if op=='replace':
  t=x['target']
  check(any(r[0]=='V1' and r[7]==str(t['id']) and frames(r)==(t['a'],t['b']) for r in data),'请重新选中 V1 片段')
  j=w.prepare(x)
  msg=put(w,h,[('V1',j['a'],j['b'],w.d/'replacements'/(j['key']+'.mp4'))],data)
  w.record(dict(x,kind='采用'));return dict(message=msg)

 key=uuid.uuid4().hex[:10]
 if op=='caption':
  tracks=[(float(r[1]),float(r[2]),source_in(w,r),r[6]) for r in data if r[0]=='A1' and r[5]=='online']
  check(tracks,'请检查 A1 是否有在线原声')
  job=folder/('识别_'+key+'.json');w.captionProgress=job.with_suffix('.progress')
  w.captionStage=dict(text='加载本地语音识别器')
  job.write_text(json.dumps(dict(project=str(w.tools.parent/'project'),tracks=tracks,progress=str(w.captionProgress))),encoding='utf8')
  p=sp.run([sys.executable,'-B',str(Path(captions.__file__).resolve()),str(job)],cwd=w.tools/'speech',capture_output=True,creationflags=sp.CREATE_NO_WINDOW,timeout=480)
  try:w.captionProgress.unlink(missing_ok=True)
  except OSError:pass
  w.captionStage=dict(text='整理字幕时间码')
  check(not p.returncode,'识别失败 '+p.stderr.decode('utf8','replace')[-260:])
  lines=json.loads(job.with_suffix('.jsonl').read_text(encoding='utf8'))
  f=job.with_suffix('.srt');ref=w.video/'字幕.srt'
  if ref.exists() and x.get('proof'):
   w.captionStage=dict(text='参考已有字幕校正专名')
   def secs(v):
    h1,m1,v1=v.replace(',','.').split(':');return int(h1)*3600+int(m1)*60+float(v1)
   other=[[secs(a),secs(b),t] for a,b,t in re.findall(r'([\d:,]+) --> ([\d:,]+)\n([^\n]+)',ref.read_text(encoding='utf-8-sig'))]
   for r in lines:
    t=''.join(t for a,b,t in other if a<r[1] and b>r[0])
    t=re.sub(r'\W','',t);m=difflib.SequenceMatcher(None,r[2],t,autojunk=False).get_matching_blocks()[:-1]
    if m and sum(k.size for k in m)>.65*len(r[2]):
     alt=t[m[0].b:m[-1].b+m[-1].size]
     if abs(len(alt)-len(r[2]))<=1 and len(alt)>=len(r[2]):r[2]=alt
   # Prefer already timed phrases where the local speech transcript corroborates the reference.
   def norm(t):return re.sub(r'\W','',t)
   def nearby(a,b):
    return norm(''.join(txt for l,r,txt in lines if l<b+.15 and r>a-.15))
   def supported(a,b,t):
    u=norm(t);v=nearby(a,b)
    return bool(u and v) and sum(z.size for z in difflib.SequenceMatcher(None,u,v,autojunk=False).get_matching_blocks())>=len(u)*.45
   if other and other[-1][1]<=tracks[-1][1]+.04 and sum(supported(*r) for r in other)>=.8*len(other) and abs(other[-1][1]-lines[-1][1])<2:
    lines=other
   f.write_text('\n\n'.join(f'{i+1}\n{captions.stamp(a)} --> {captions.stamp(b)}\n{t}' for i,(a,b,t) in enumerate(lines))+'\n',encoding='utf-8-sig')
  if x.get('astraProof') is True:
   import astra,studio
   w.captionStage=dict(text='等待 Astra 校对 · '+str(len(lines))+' 条')
   astra.proofread(lines,studio.read(w)['shots'])
   f.write_text('\n\n'.join(f'{i+1}\n{captions.stamp(a)} --> {captions.stamp(b)}\n{t}' for i,(a,b,t) in enumerate(lines))+'\n',encoding='utf-8-sig')
  miss=0
  if x.get('semantic') or x.get('language'):
   import story_tools
   lines,miss=story_tools.subtitles(lines,x.get('language',''),x.get('semantic'),lambda t:setattr(w,'captionStage',dict(text=t)),json.loads(job.with_suffix('.words.json').read_text('utf8')))
   f=f.with_name(f.stem+'-排版.srt')
   f.write_text('\n\n'.join(f'{i+1}\n{captions.stamp(a)} --> {captions.stamp(b)}\n{t}' for i,(a,b,t) in enumerate(lines))+'\n',encoding='utf-8-sig')
  w.captionStage=dict(text='导入 Premiere · '+str(len(lines))+' 条字幕')
  msg=put(w,h,[('S',0,0,f)],data)
  table(folder,[[str(i+1),a,b,t] for i,(a,b,t) in enumerate(lines)],'请校对字幕专名、数字、断句及时间码。文件 '+f.name)
  return dict(message=msg+' · '+str(len(lines))+' 条字幕 · '+str(f)+(f' · {miss} 条处理失败，保留原文' if miss else ''))
 raise ValueError('请使用动画制作或字幕花字的生成预览功能')

def native(w,h,data,tracks):
 "One preflighted CEP job, keeping source clips and non-target lanes."
 import studio,edit_recipe as er
 check('NATIVE1' in h,'请关闭再打开 Premiere 扩展加载原片桥接')
 er.plan_check(h,data,tracks)
 check(set(tracks) in ({'V1'},{'V1','A1'}),'无效导演轨道')
 body=['NATIVE1','FULL\tV1']
 if 'A1' in tracks:body.append('WITH_A1')
 sparse='SPARSE1' in h and not any(r[0]=='A1' for r in data)
 for lane in ('V1','A1'):
  if lane not in tracks:continue
  last=0
  for t,a,b,p,off,kind in tracks[lane]:
   check(t==lane and (a>=last if sparse and lane=='A1' else a==last) and b>a and off>=0 and p.is_file() and not re.search(r'[\r\n\t]',str(p)),'剪点非连续或原片不可用')
   body.append('\t'.join(map(str,(lane,a,b,p,off,kind))))
   last=b
  check(last and (last<=tracks['V1'][-1][2] if sparse and lane=='A1' else last==tracks['V1'][-1][2]),'声音与画面长度不一致')
 er.save_json(studio.folder(w)/('before-cut-'+studio.uid()+'.json'),dict(state=studio.read(w),timeline=data,header=h))
 after=submit(w,h,data,body)
 def verify(records):
  for lane,items in tracks.items():
   actual=[r for r in records if r[0]==lane]
   check(len(actual)==len(items),lane+' 段数回读不符，请核对并撤销')
   for r,(_,a,b,p,off,kind) in zip(actual,items):
    check(frames(r)==(a,b) and Path(r[6])==p and r[5]=='online',f'{lane} 第 {a} 帧回读不符，请核对并撤销')
  check([r for r in data if r[0] not in tracks]==[r for r in records if r[0] not in tracks],'非目标轨道发生改变，请核对并撤销')
 verify(after)
 _,records=current(w)
 verify(records)
 return '已写入并回读 '+' · '.join(f'{k} {len(items)} 段' for k,items in tracks.items())+' · '+studio.timeline_code(tracks['V1'][-1][2])
