"""Final approval. Only known generated artifacts, never arbitrary user-supplied paths."""
import json,os,time,secrets,hashlib,re,gzip,csv,ctypes,urllib.parse,html
from pathlib import Path
from workflow import check,rows
from mcp import root,invoke
import studio
pending={}
def inventory(w):
 import contexts
 contexts.verify(w)
 lines=invoke('inventory').splitlines()
 head=lines[0].split('\t')
 check(len(head)==6 and head[0]=='INVENTORY2' and (urllib.parse.unquote(head[5]),head[1])==w.target and lines[-1]=='END','请关闭并重开扩展，加载工程引用检查功能')
 check(int(head[3])>0 and int(head[4])==len(lines)-2>0,'工程引用列表不完整')
 protected={Path(urllib.parse.unquote(s)).name.casefold() for s in lines[1:-1]}
 saved=[]
 active=Path(w.target[0])
 check(active.is_file() and active.suffix.lower()=='.prproj','请先保存当前工程')
 for f in set(w.d.rglob('*.prproj'))|{active}:
  check(f==active or f.resolve().is_relative_to(w.d.resolve()),'工程文件路径异常')
  with f.open('rb') as raw:
   packed=raw.read(2)==b'\x1f\x8b'
  with (gzip.open(f,'rb') if packed else f.open('rb')) as z:
   text=z.read(128*1024*1024+1)
  check(len(text)<=128*1024*1024 and b'PremiereData' in text,'无法验证已保存工程，未清理')
  saved.append(urllib.parse.unquote(html.unescape(text.decode('utf-8','replace'))).casefold())
 check(saved,'找不到已保存工程')
 return head[1],urllib.parse.unquote(head[2]),protected,'\n'.join(saved)
def safe(d,p):
 try:
  if not p.is_file() or p.stat().st_nlink!=1 or not p.resolve().is_relative_to(d.resolve()):return False
  q=p
  while q!=d:
   if q.parent==q or q.stat(follow_symlinks=False).st_file_attributes&1024:return False
   q=q.parent
  return True
 except OSError:return False
def candidates(w):
 d=w.d;studioDir=d/'studio';hex32='[a-f0-9]{32}'
 # A UUID filename alone does not identify generated media. Uploaded media share that format.
 for p in studioDir.glob('*'):
  if re.fullmatch('[0-9a-f]{24}(_[0-9]+)?[.]jpg|[0-9a-f]{24}[.]npz',p.name):yield p
  if re.fullmatch(hex32,p.name) and p.is_dir() and not p.is_symlink() and not p.is_junction():
   for q in p.iterdir():
    if re.fullmatch(r'worker\.log|speech\.json|\d+(_48k|_gap)?\.wav|\d+\.\d+_(clip|mix)\.wav|cast\.wav',q.name):yield q
 for p in (d/'jobs').glob('*.tsv'):
  if re.fullmatch(hex32,p.stem):yield p
 for p in (d/'sound').glob('*'):
  if not re.fullmatch(hex32,p.name) or not safe(d,p/'tracks.json'):continue
  for q in p.iterdir():
   if re.fullmatch(r'\d+_(music|fx)\.wav|cross_\d+\.wav|tracks\.json|timeline\.xml|配音方案\.json',q.name):yield q
 for p in (d/'panel-edits').glob('8/*'):
  if re.fullmatch(r'(花字|识别)_[0-9a-f]{32}\.(mov|json|jsonl|srt)',p.name):yield p
 for bank in (d/'sound').glob('*/bank.json'):
  if not safe(d,bank):continue
  b=json.loads(bank.read_text(encoding='utf8'))
  assigned={c.get('item') for c in b['cues']}
  for j,u in enumerate(b['items']):
   p=Path(u['path'])
   if j not in assigned and not u.get('local') and p.parent==bank.parent and re.fullmatch(hex32+r'\.(wav|mp3)',p.name) and u['name'].startswith(('AI · ','本地合成 · ')):yield p
 for p in (d/'creative').glob('*'):
  if not re.fullmatch(hex32,p.name) or not p.is_dir() or p.is_symlink() or p.is_junction():continue
  for q in p.iterdir():
   if re.fullmatch(r'transition\.mp4|voice\.(wav|json|jsonl|srt)|keep_\d+\.wav',q.name):yield q
 for p in (d/'motion').glob('*'):
  if re.fullmatch(hex32,p.name) and safe(d,p/'recipe.json'):
   for key in ['preview.mp4','recipe.json','overlay.mov','card.mp4','asset.png','plate.bin']:yield p/key
 manifest=d/'generated.jsonl'
 if manifest.exists():
  for row in manifest.read_text(encoding='utf8').splitlines():
   entry=json.loads(row);p=d/entry['name']
   if p.parent==studioDir and re.fullmatch(r'(?:S\d+_)?'+hex32+r'\.(png|mp4|mov|wav)',p.name) and safe(d,p) and stamp(p)==entry['stamp']:yield p
def stamp(p):
 t=p.stat();return [t.st_size,t.st_mtime_ns,t.st_ino]
def plan(w):
 seq,name,used,history=inventory(w)
 s=studio.read(w)
 # Protect imported references, original paths, uploaded materials and adopted voices.
 for v in [s,*s.get('bindings',{}).values()]:
  for k in ('source','reference','preview'):
   if v.get(k):used.add(Path(v[k]).name.casefold())
 for u in s['library'].values():
  if not u.get('created') or any(s['library'].get(c.get('pick'))==u for c in s['shots']):used.add(Path(u['path']).name.casefold())
 for bank in (w.d/'sound').glob('*/bank.json'):
  if safe(w.d,bank):
   b=json.loads(bank.read_text(encoding='utf8'))
   for c in b['cues']:
    if c.get('item') is not None:used.add(Path(b['items'][c['item']]['path']).name.casefold())
 files={}
 for p in set(candidates(w)):
  key=p.name.casefold()
  if not safe(w.d,p) or key in used:continue
  rel=str(p.relative_to(w.d))
  # Saved projects can have absolute or relative references.
  if key in history and (len(p.stem)>13 or p.parent.name.casefold() in history):continue
  files[rel]=stamp(p)
 return seq,name,files
def recycle(paths):
 if not paths:return
 class Op(ctypes.Structure):
  _fields_=[('hwnd',ctypes.c_void_p),('func',ctypes.c_uint),('src',ctypes.c_wchar_p),('dst',ctypes.c_wchar_p),('flags',ctypes.c_ushort),('aborted',ctypes.c_int),('map',ctypes.c_void_p),('title',ctypes.c_wchar_p)]
 op=Op(None,3,'\0'.join(str(p) for p in paths)+'\0\0',None,0x40|0x10|0x4,0,None,None)
 rc=ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
 check(rc==0 and not op.aborted,'部分文件未能移至回收站，请关闭占用后重试')
def handle(w,x):
 state=w.active(x['version'])
 check(state['stage']==9,'请先完成字幕审核再确定终稿')
 check(x.get('revision')==len(w.events()),'审批记录已变化，请刷新')
 seq,name,files=plan(w)
 learn=x.get('learn') is True
 mode=x.get('learnMode','stats') if learn else 'none'
 check(mode in (('stats','deep-v2') if learn else ('none',)),'无效复盘模式')
 note=x.get('note','') if mode=='deep-v2' else ''
 check(isinstance(note,str) and len(note)<=400,'复盘说明最多 400 字')
 report=None;fingerprint=None
 if learn:
  import cut_learning,budget
  budget.check_open()
  s=studio.read(w)
  fingerprint,base,final=cut_learning.pack(w,s)
 stampPlan=hashlib.sha256(json.dumps([w.target,x['version'],seq,files,learn,mode,note,fingerprint],sort_keys=True).encode()).hexdigest()
 if x['op']=='preview':
  token=secrets.token_hex(24);pending.clear();pending[token]=(stampPlan,time.monotonic()+180)
  return dict(token=token,sequence=name,count=len(files),mb=round(sum(t[0] for t in files.values())/1048576,2))
 check(x['op']=='confirm','请先核对终稿')
 digest,expires=pending.pop(x.get('token',''),('',0))
 check(digest==stampPlan and time.monotonic()<expires,'序列或待清理内容已变化，请重新确认')
 if learn:
  if mode=='deep-v2':check(x.get('shareEvidence') is True,'请确认将改动样帧与台词交给 Agent 分析')
  report=cut_learning.learn(w,s,base,final,mode,note)
  seq2,_,current=plan(w)
  check(seq2==seq and current==files and fingerprint==cut_learning.pack(w,studio.read(w))[0],'学习期间工程或序列已变化，请重新确认，未清理')
  check(len(w.events())==x['revision'],'当前版本已变化，未清理')
 if state['state']!='done':
  d=w.project/x['version']
  if state['state']=='draft':
   if not rows(d/'清单.csv'):
    with (d/'清单.csv').open('a',encoding='utf8',newline='') as f:csv.writer(f).writerow(['Premiere 终稿',w.target[0],x['version'],'已核对工程引用：'+name,'未执行成片导出'])
   with (d/'审核.md').open('a',encoding='utf8') as f:f.write('\n已通过 Premiere 面板确定终稿，序列 '+name+'。\n')
  w.decide(dict(version=x['version'],action='approve',confirmed=x['version']+'/approve',revision=x['revision'],text='确定终稿 · '+name))
 check(w.ledger()['state']=='done','终稿确认未完成，未清理')
 seq2,_,current=plan(w)
 check(seq==seq2 and files==current,'已确认终稿，但引用已变化，未执行清理，请重新核对')
 if learn:check(fingerprint==cut_learning.pack(w,studio.read(w))[0],'学习后序列有变动，未清理')
 if learn:
  studio.progress='正在保存本机复盘和共享剪辑方法…'
  cut_learning.store(w,report)
  try:
   import visual_memory
   report['designCount']=visual_memory.learn(w,w.clips)
   import art
   report['refinedCount']=art.learn(w,w.clips)
  except Exception:report['designCount']=-1
  seq3,_,current=plan(w)
  check(seq3==seq and current==files and fingerprint==cut_learning.pack(w,studio.read(w))[0],'写入经验时工程已改变，保留未清理文件')
 paths=[w.d/k for k in files]
 for p in paths:check(safe(w.d,p) and stamp(p)==files[str(p.relative_to(w.d))],'文件已变化，停止清理')
 for i in range(0,len(paths),50):
  import contexts
  contexts.verify(w);recycle(paths[i:i+50])
 removed={p for p in paths if not p.exists()}
 for bank in (w.d/'sound').glob('*/bank.json'):
  if not safe(w.d,bank):continue
  b=json.loads(bank.read_text(encoding='utf8'))
  keep={j:entry for j,entry in enumerate(b['items']) if Path(entry['path']) not in removed}
  if len(keep)!=len(b['items']):
   import sound
   remap={old:new for new,old in enumerate(keep)}
   for cue in b['cues']:
    if cue['item'] is not None:cue['item']=remap[cue['item']]
   b['items']=list(keep.values());b['rev']+=1;sound.save(bank.parent,b)
 count=len(removed)
 (w.d/'final-report.json').write_text(json.dumps(dict(sequence=name,version=x['version'],removed=count,files=list(files),learned=learn),ensure_ascii=False),encoding='utf8')
 suffix=''
 if report:
  suffix='\nAI 学习已保存'+('（按旧版剪辑表恢复初剪）' if report['legacy'] else '')+'\n观察 · '+report['evidence']+'\n推测 · '+report['hypothesis']+'\n经验 · '+(report['advice'] or '没有可复用的变化，不加入后续建议')
  if report.get('designCount'):suffix+=('\n品牌审美记录 · '+str(report['designCount'])+' 条' if report['designCount']>0 else '\n审美记录未写入')
  if report.get('schema')==2:
   suffix+=f"\n{report['project']['status']} · {len(report['caseIndex'])} 个改动样例 · {report['visualCount']} 组画面 · {len(report['rules'])} 条经验记录"
   if report.get('memory'):suffix+=' · 当前可用方法 '+str(report['memory']['active'])+' 条'
   else:suffix+=' · 未改变共享经验库'
 return dict(message=f'终稿已确认 · 已清理 {count} 个未引用文件，保留 {len(paths)-count} 个占用文件'+suffix)
