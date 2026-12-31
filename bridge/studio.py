from clockrate import fps,samples,dims,rate
"""Premiere editable production workspace, independent of signed reviews."""
from pathlib import Path
import csv,io,os,re,json,math,subprocess as sp,sys,uuid,time,urllib.parse,wave,hashlib,threading
import numpy as np
from workflow import check,EXT
import direct,sound,astra,voiceclone,cast
EXT.update({'.avi':'video/x-msvideo','.mkv':'video/x-matroska','.m4v':'video/mp4'})
from mcp import invoke
lock=threading.RLock()
def folder(w):
 d=w.d/'studio';d.mkdir(exist_ok=True);return d
def generated(w,*paths):
 import finish
 with (w.d/'generated.jsonl').open('a',encoding='utf8') as log:
  for path in paths:log.write(json.dumps(dict(name=str(path.relative_to(w.d)),stamp=finish.stamp(path)))+'\n')
def uid():return uuid.uuid4().hex
def save(w,s):
 d=folder(w);s['rev']+=1
 tmp=d/'current.tmp';tmp.write_text(json.dumps(s,ensure_ascii=False),encoding='utf8');tmp.replace(d/'current.json')
def read(w):
 f=folder(w)/'current.json'
 if f.exists():return json.loads(f.read_text(encoding='utf8'))
 state=w.state();steps=state['steps']
 def rows(n):return steps.get(str(n),{}).get('rows',[])
 shots=[]
 for r in rows(1):
  k=r['镜号'];clips=[c for c in state['clips'] if c['shot']==k]
  st=shot(r);st['id']=k
  st['scriptSeconds']=st['dur']
  st['dur']=sum(c['b']-c['a'] for c in clips)/fps() or st['dur']
  for e in rows(6):
   if e['镜号']==k:st['effect']=e['效果']
  st['existing']=[dict(name=Path(a['文件']).name,src=a['源入秒'],out=a['源出秒'],start=a['开始秒'],end=a['结束秒']) for a in rows(5) if a['轨道']=='V1' and a['镜号']==k]
  shots.append(st)
 if not shots:shots=[shot({'原句':c['name']}) for c in state['clips']]
 for j,c in enumerate(shots):c['id']=c.get('id') or 'S%02d'%(j+1)
 return dict(shots=shots,rev=0,name='当前项目',style='',speaker=None,library={},uploads=[],samples=[])
def shot(r):
 def col(*labels):return next((str(r[x]).strip() for x in labels if r.get(x)),'')
 text=col('文案原句','原句','文案','脚本','台词文案','台词','对白','对话','旁白','画面描述','画面动作','画面')
 t=col('台词','台词文案','对白','对话');n=col('旁白','解说词','解说','配音')
 if not t and not n and col('文案原句','原句','文案','脚本'):t=text
 if re.match(r'^(旁白|画外音|VO|解说)[：:]',t,re.I):n=t;t=''
 if t and not n and not re.match(r'^[^：:，。！？]{1,14}[：:]',t) and not col('台词','对白','对话'):n=t;t=''
 strip=lambda v:re.sub(r'^[^：:，。！？]{1,14}[：:]\s*','',v)
 desc=col('画面描述','画面动作','画面','场景','视频内容') or strip(text)
 scale=col('景别') or ('特写' if re.search('手部|产品|细节|特写',desc) else '全景' if re.search('全景|会场|展馆|人流|航拍',desc) else '中景')
 move=col('运镜转场动效','运镜转场','剪点转场','运镜')
 tr=col('转场') or next((v for v in ['硬切','叠化','穿梭','闪白','淡入','淡出','切换'] if v in move),'')
 raw=col('时长/s','时长','预估秒','时长秒','时间').replace('：',':')
 clock=re.fullmatch(r'(?:(\d+):)?([0-5]?\d):([0-5]\d)(?::(\d\d)|(\.\d+))?',raw)
 if clock:
  h,m,sec,frame,frac=clock.groups()
  check(int(frame or 0)<round(fps()),'分镜时长帧数超过当前帧率')
  seconds=(int(h or 0)*3600+int(m)*60+int(sec))
  seconds=(seconds*round(fps())+int(frame))/fps() if frame else seconds+float(frac or 0)
 else:
  dur=re.search(r'\d+(?:\.\d+)?',raw)
  seconds=float(dur[0]) if dur else max(2,len(text)/4.5)
 start=col('开始秒','起始秒','开始时间','起始时间','入点','时间码','开始时码')
 frame=None
 if re.fullmatch(r'\d+(\.\d+)?',start):frame=round(float(start)*fps())
 elif re.fullmatch(r'\d+:[0-5]\d:[0-5]\d(:\d\d)?',start):
  parts=list(map(int,start.split(':')))+[0];frame=((parts[0]*60+parts[1])*60+parts[2])*round(fps())+parts[3]
 check(frame is None or frame<=round(fps()*3600),'脚本开始时间超出一小时')
 return dict(scriptFrame=frame,role=col('角色','人物','角色名','发言人','说话人','配音角色'),dialogSource=t or n,original=text,line=strip(t),voice=strip(n),desc=desc,scale=scale,sfx=col('音效','声音'),move=move,title=col('花字','动效花字','重点花字'),transition=tr,effect=col('动效','效果'),note=col('读音说明'),dur=max(.4,min(300,seconds)),offset=0,options=[])
def parse(f):
 ext=f.suffix.lower();tables=[];text=''
 if ext=='.xlsx':
  import openpyxl
  book=openpyxl.load_workbook(f,read_only=True,data_only=True)
  for ws in book:
   if ws.sheet_state=='visible':tables.append(list(ws.iter_rows(max_row=min(ws.max_row or 1001,1001),max_col=min(ws.max_column or 32,32),values_only=True)))
  book.close()
 elif ext=='.docx':
  import docx
  doc=docx.Document(f);tables=[[[c.text for c in r.cells] for r in t.rows] for t in doc.tables];text='\n'.join(p.text for p in doc.paragraphs)
 elif ext=='.pdf':
  from pypdf import PdfReader
  text='\n'.join(p.extract_text() or '' for p in PdfReader(f).pages[:100])
 else:
  try:text=f.read_text(encoding='utf-8-sig')
  except UnicodeDecodeError:text=f.read_text(encoding='gb18030')
  if ext=='.csv':tables=[list(csv.reader(io.StringIO(text)))];text=''
 out=[]
 for tb in tables:
  for i,row in enumerate(tb[:25]):
   names=[re.sub(r'[\s（）()]','',str(c or '')) for c in row]
   if not any(k in names for k in '台词文案 台词 对话 对白 文案 脚本 文案原句 原句 旁白 画面 画面描述 画面动作 解说词'.split()):continue
   for line in tb[i+1:]:
    d=dict(zip(names,line));c=shot(d)
    if c['original'] or c['desc']:out.append(c)
   break
  if out:break
  text+='\n'+'\n'.join(' '.join(str(c) for c in line if c) for line in tb)
 if not out:
  for line in text.splitlines():
   line=line.strip()
   if not line:continue
   for v in re.split('(?<=[。！？])',line) if len(line)>55 else [line]:
    if not v.strip():continue
    key=re.match('^(画面描述|画面|音效|花字|旁白|台词|景别|运镜|转场)[：:](.*)',v)
    if key and key[1] in ['画面','画面描述','音效','景别','花字','运镜','转场'] and out and not (key[1].startswith('画面') and out[-1].get('explicit')):
     out[-1][dict(画面='desc',画面描述='desc',音效='sfx',花字='title',景别='scale',运镜='move',转场='transition')[key[1]]]=key[2]
     if key[1].startswith('画面'):out[-1]['explicit']=True
    else:
     c=shot({key[1]:key[2]} if key else {'原句':v});c['original']=v
     if key and key[1].startswith('画面'):c['explicit']=True
     out.append(c)
 check(0<len(out)<=500,'没有可解析文字或超过 500 镜，扫描文件请先转文字')
 for j,c in enumerate(out):c['id']='S%02d'%(j+1)
 return out
def encode(w,*args):
 r=sound.ff(w,*args)
 check(not r.returncode,'媒体处理失败 '+r.stderr.decode('utf8','replace')[-230:])
def voicefile(w,s,src=None):
 d=folder(w);result=d/(uid()+'.wav')
 if src:
  tmp=d/(uid()+'.wav');encode(w,'-i',src,'-vn','-ac',1,'-ar',48000,'-c:a','pcm_s16le',tmp)
  with wave.open(str(tmp)) as a:n=math.ceil(a.getnframes()*fps()/48000)
  encode(w,'-i',tmp,'-af',f'apad,atrim=end_sample={samples(0,n)}',result)
  generated(w,tmp,result)
 return n,result
def duration_advice(s):
 # Keep the script baseline independent from mutable edit weights / V1 durations.
 total=base=0;count=0
 for c in s['shots']:
  original=c.setdefault('scriptSeconds',c['dur']);base+=original
  words='，'.join(dict.fromkeys(v.strip() for v in (c.get('line',''),c.get('voice','')) if v.strip()))
  size=len(re.findall(r'[\u3400-\u9fff\d]|[A-Za-z]+|[^\W_0-9A-Za-z\u3400-\u9fff]',words))
  count+=size
  pause=.16*len(re.findall(r'[，、,；;]',words))+.3*len(re.findall(r'[。！？!?…]+',words))
  total+=max(1.2,size/4.5+pause+.25) if size else original
 return dict(scriptFrames=round(base*fps()),suggestedFrames=round(total*fps()),speechCount=count)

def view(w,s,msg=''):
 out=dict(s,**duration_advice(s));out['samples']=[];voiceclone.info(w,s,out);cast.view(w,s,out)
 import shot_media
 tracks=getattr(w,'clips',[])
 out['v1Token']=shot_media.v1_key(tracks)
 if s.get('freeTake'):
  take=s['freeTake']
  out['freeTake']=dict(message=take['message'],sample=w.register(take['path']),pending=take['pending'])
 out['library']={k:dict(w.register(v.get('previewPath') or v['path']) or {},**{a:b for a,b in v.items() if a not in ('path','previewPath')}) for k,v in s['library'].items() if any(k in c['options'] or k in c.get('audioOptions',[]) for c in s['shots'])}
 for k,u in out['library'].items():
  thumb=index_dir(w)/(k+'.jpg')
  if not thumb.exists():thumb=folder(w)/(k+'.jpg')
  if thumb.is_file():u['poster']=w.register(thumb)['url']
 out['shots']=[dict(c) for c in out['shots']]
 for j,c in enumerate(out['shots']):
  c['design']=__import__('shot_design').design(s,j)
  path=c.pop('placed',None)
  if not any(out['library'].get(k,{}).get('created') for k in c.get('options',[])+c.get('audioOptions',[])):continue
  try:
   a,b=shot_media.slot(s,j,tracks)
   c['placement']=[a,b]
   c['onTrack']=bool(path and any(r[0]=='V1' and direct.frames(r)==(a,b) and Path(r[6])==Path(path) for r in tracks))
  except ValueError as err:c['placementError']=str(err)
 import relay
 relay.decorate(w,s,out)
 import edit_recipe
 out.update(edit_recipe.info(w,s))
 import addon
 addon.decorate(w,s,out,tracks)
 out['message']=msg
 if s.get('audio'):out['audio']=w.register(s['audio'])
 return out

models={}
def infer(w,name,feeds):
 root=w.tools/'cnclip'
 if name not in models:
  sys.path.insert(0,str(root))
  import onnxruntime as rt
  cfg=rt.SessionOptions();cfg.intra_op_num_threads=4
  models[name]=rt.InferenceSession(str(root/f'cn_clip_{name}.onnx'),sess_options=cfg,providers=['CPUExecutionProvider'])
 z=models[name].run(None,feeds)[0]
 return z/np.maximum(1e-8,np.linalg.norm(z,axis=1,keepdims=True))
def words(w,texts):
 base=w.tools/'cnclip'
 # This BERT vocabulary contains a Unicode line separator as a token.
 # splitlines() would shift all subsequent token IDs by one.
 tokens=(base/'vocab.txt').read_text(encoding='utf-8-sig').split('\n')
 vocab={v:i for i,v in enumerate(tokens)}
 check(tokens[100:103]==['[UNK]','[CLS]','[SEP]'] and vocab.get('我')==2769 and vocab.get('的')==4638,'本地中文检索词表版本与模型不一致，请检查 cnclip')
 result=[]
 for start in range(0,len(texts),12):
  batch=texts[start:start+12];ids=np.zeros((len(batch),52),np.int64)
  for j,t in enumerate(batch):
   a=[101]+[vocab.get(k,100) for k in re.findall(r'[a-z0-9]+|[^\s]',t.lower())[:50]]+[102];ids[j,:len(a)]=a
  result.extend(infer(w,'text',dict(input_ids=ids,attention_mask=(ids>0).astype(np.int64))))
 return np.array(result)
def length(w,f):
 if f.suffix.lower() in ['.png','.jpeg','.jpg','.webp','.bmp']:return 0
 p=sound.ff(w,'-loglevel','info','-i',f,'-t','0.04','-an','-f','null','-')
 m=re.search(rb'Duration: (\d+):(\d+):([\d.]+)',p.stderr)
 check(m and b'Video:' in p.stderr,'视频时长读取失败')
 return int(m[1])*3600+int(m[2])*60+float(m[3])
def media_key(f):
 st=f.stat()
 return hashlib.sha256((str(f)+str(st.st_mtime_ns)+'-'+str(st.st_size)).encode()).hexdigest()[:24]
def add(w,s,f):
 k=media_key(f)
 if k not in s['library']:
  cache=index_dir(w)/(k+'.npz')
  seconds=None
  if cache.is_file():
   try:
    with np.load(cache,allow_pickle=False) as db:seconds=float(db['seconds']) if 'seconds' in db else None
   except (OSError,ValueError):pass
  s['library'][k]=dict(path=str(f),seconds=length(w,f) if seconds is None else seconds)
 return k
def index_dir(w):
 cache=w.tools.parent/'.director-projects'/'index-v2'
 cache.mkdir(exist_ok=True,parents=True)
 return cache
def features(w,f,k,d):
 cache=index_dir(w)/(k+'.npz')
 if cache.exists():
  try:
   with np.load(cache,allow_pickle=False) as a:
    ts,vec=a['time'],a['feats']
    if all((index_dir(w)/(k+ '_'+str(j)+'.jpg')).exists() for j in range(len(ts))):return ts,vec
  except (OSError,ValueError,KeyError):pass
 pics=[];ts=[]
 for t in (np.linspace(.1*d,.85*d,min(6,1+int(d//4))) if d>=4 else [d*.35]):
  r=sound.ff(w,'-ss',float(t),'-i',f,'-frames:v',1,'-vf','scale=224:224:force_original_aspect_ratio=increase,crop=224:224','-pix_fmt','rgb24','-f','rawvideo','-')
  if len(r.stdout)==224*224*3:
   a=np.frombuffer(r.stdout,np.uint8).reshape(224,224,3)/255
   from PIL import Image
   sample=Image.frombytes('RGB',(224,224),r.stdout)
   sample.save(index_dir(w)/(k+ '_'+str(len(pics))+'.jpg'),quality=82)
   if not pics:sample.save(index_dir(w)/(k+'.jpg'),quality=82)
   pics.append(((a-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]).transpose(2,0,1));ts.append(t)
 check(pics,'画面解码失败')
 feats=infer(w,'vision',dict(pixel_values=np.array(pics,np.float32)))
 tmp=cache.with_suffix('.tmp.npz');np.savez(tmp,time=ts,feats=feats,seconds=d);tmp.replace(cache);return ts,feats
progress=''
MEDIA={'.mp4','.mov','.m4v','.avi','.mkv','.webm','.jpg','.jpeg','.png','.webp'}
def localpath(raw):
 p=Path(str(raw).strip().strip('"'))
 check(p.is_absolute() and re.fullmatch('[a-zA-Z]:',p.drive) and p.parent!=p,'请输入本地盘符下的具体路径，不能使用网络路径或盘符根目录')
 import ctypes
 check(ctypes.windll.kernel32.GetDriveTypeW(str(p.anchor)) in (2,3),'请选择本机磁盘或移动硬盘')
 check(not any(a.exists() and a.stat(follow_symlinks=False).st_file_attributes & 1024 for a in [p,*p.parents]),'不支持链接、联接点或云端占位文件')
 return p.resolve(strict=True)
def scan(raw,w,extensions=None):
 p=localpath(raw);check(p.is_dir() and p.parent!=p,'请提供文件夹路径')
 check(not any(p.is_relative_to(q) for q in (w.d,w.tools,w.tools.parent/'.director-projects')),'请选择原始素材目录，不能扫描扩展工作目录')
 for base,dirs,names in os.walk(p):
  def usable(q):
   try:return not q.stat(follow_symlinks=False).st_file_attributes & 1024 and q!=w.d and q.name not in ('.director-projects','.director-tools')
   except OSError:return False
  dirs[:]=sorted(k for k in dirs if usable(Path(base)/k))
  for name in sorted(names):
   f=Path(base)/name
   if f.suffix.lower() in (extensions or MEDIA) and usable(f) and f.is_file():yield f
def visual_role(w,f,k,d):
 # Inspect the original alpha before the RGB embedding discards it.
 cache=index_dir(w)/(k+'.role-v1')
 if cache.is_file():
  role=cache.read_text('utf8')
  if role in ('overlay','scene'):return role
 if re.search(r'花字|角标|水印|字幕条|定版|片尾|片头包装|画板\s*\d|logo|lower[ _-]?third|overlay',f.stem,re.I) or f.parent.name in ('花字','字幕','包装','贴纸','角标','片尾','Logo'):return 'overlay'
 ratio=[]
 for t in ([.35*d,.68*d] if d else [0]):
  r=sound.ff(w,'-ss',t,'-i',f,'-frames:v',1,'-vf','scale=96:96','-pix_fmt','rgba','-f','rawvideo','-')
  if len(r.stdout)==96*96*4:
   alpha=np.frombuffer(r.stdout,np.uint8)[3::4]
   ratio.append(float((alpha<225).mean()))
   if ratio[-1]>.2:break
 check(ratio,'无法读取画面透明度')
 role='overlay' if max(ratio)>.2 else 'scene'
 tmp=cache.with_suffix('.'+uid()+'.tmp');tmp.write_text(role,'utf8');tmp.replace(cache)
 return role

def same_scene(c,prior):
 return bool(prior) and all(prior.get(field)==c.get(field) for field in ('desc','line','voice','original'))

def search(w,s,raw):
 global progress
 try:return search_media(w,s,raw)
 finally:progress=''

def search_media(w,s,raw):
 global progress
 progress='正在扫描本地文件夹…'
 files=list(scan(raw,w));check(files,'没有找到可读取的视频或图片，请检查路径及权限')
 import edit_recipe
 s['sourceFolder']=str(localpath(raw));s['sourceCount']=len(files)
 s['localVoices']=edit_recipe.audio_candidates(raw)

 query=words(w,[c['desc'] or c['original'] for c in s['shots']]);results=[];bad=0;excluded=0
 for j,f in enumerate(files):
  progress=f'本地分析 {j+1}/{len(files)} · {f.name}'
  try:
   k=add(w,s,f);u=s['library'][k]
   if visual_role(w,f,k,u['seconds'])=='overlay':
    excluded+=1;continue
   ts,vec=features(w,f,k,u['seconds'])
   s['library'][k]['label']=f.name
   s['library'][k]['times']=list(map(float,ts))
   sim=query@vec.T;idx=sim.argmax(axis=1)
   results.append((k,sim.max(axis=1),[float(ts[t]) for t in idx]))
  except (ValueError,OSError,sp.TimeoutExpired):bad+=1
 check(results or excluded,'素材全部无法读取')
 s['excludedCount']=excluded
 keep=[[k for k in c['options'] if s['library'].get(k,{}).get('created')] for c in s['shots']]
 used={}
 for i,c in enumerate(s['shots']):
  order=sorted(results,key=lambda x:float(x[1][i])-.022*used.get(x[0],0),reverse=True)
  prior=c.get('reviewedScenes',{})
  refs=prior.get('keys',[]) if same_scene(c,prior) else []
  order.sort(key=lambda v:refs.index(v[0]) if v[0] in refs else len(refs))
  opts=order[:6]
  c['options']=[v[0] for v in opts];c['centers']={v[0]:v[2][i] for v in opts}
  if c.get('pinned') and c.get('pick') in s['library']:
   if c['pick'] not in c['options']:c['options'].insert(0,c['pick'])
   key=c['pick']
  else:
   c.pop('matchSource',None);c.pop('pick',None);c.update(offset=0,pinned=False,why='待补素材')
   if not opts:continue
   key=opts[0][0]
  used[key]=used.get(key,0)+1
 progress='Astra 正在比对候选画面与分镜…';astra.match(w,s,index_dir(w))
 for c,keys in zip(s['shots'],keep):
  prior=c.get('reviewedScenes',{})
  if not c.get('pinned') and same_scene(c,prior):
   key=prior.get('verified')
   if key in c['options'] and s['library'][key]['seconds']>=c['dur']+prior.get('offset',0):
    choose(s,c,key,False);c.update(offset=prior.get('offset',0),why=prior['reason'],matchSource='逐镜复核')
  selected=[c['pick']] if c.get('pick') else []
  candidates=c['options']
  if same_scene(c,prior) and c.get('matchSource')=='逐镜复核':
   candidates=[k for k in candidates if k in prior['keys']]
  c['options']=list(dict.fromkeys(selected+keys+candidates))
 return f"主画面 {len(results)} 个，排除包装类 {excluded} 个，读取失败 {bad} 个，待补 {sum(not c.get('pick') for c in s['shots'])} 镜。未改时间轴。"
def choose(s,c,k,pin=True):
 check(k in s['library'],'候选已变更');c.update(pick=k,pinned=pin)
 c['offset']=round(max(0,min(c.get('centers',{}).get(k,0)-c['dur']/2,s['library'][k]['seconds']-c['dur'])),2)
def board(w,s,c):
 import motion
 a=astra.single('设计动态方卡，headline 只取原文重点，最多30字。palette 选择0蓝色科技、1橙色商务、2绿色健康、3紫色太空。push 表示是否推近。',astra.brief(c),headline='string',palette='integer',push='boolean')
 idx=max(0,min(a['palette'],3))
 accent=['#54D7FF','#FFB458','#65EFBC','#BF9BFF'][idx]
 t=(a['headline'] or c['title'] or c['voice'] or c['line'] or c['desc'])[:40]
 check(t.strip(),'请先填写方卡文案')
 return motion.full_card(w,t,accent,a['push'],max(5,round(c['dur']*fps())))
def timeline_code(frames):
 n=round(fps());t,f=divmod(frames,n);m,t=divmod(t,60);h,m=divmod(m,60)
 return f'{h:02}:{m:02}:{t:02}:{f:02}'

def validate_duration(s,total):
 low=len(s['shots'])*5;high=round(fps())*3600
 check(type(total)==int and low<=total<=high,f'全片时长须在 {timeline_code(low)} 至 01:00:00:00 之间，每镜至少 5 帧')

def layout(s,secs):
 shots=s['shots'];tot=round((secs or sum(c['dur'] for c in shots))*fps())
 validate_duration(s,tot)
 caps=[];weights=[]
 for c in shots:
  u=s['library'][c['pick']];d=u['seconds']
  limit=tot if not d or u.get('created') else math.floor(d*fps()+.001)-(round(c['offset']*fps()) if c.get('pinned') else 0)
  check(limit>=5,c['id']+' 可用长度不足 5 帧，请调整锁定入点或替换素材')
  caps.append(limit);weights.append(max(0,float(c['dur'])*fps()-5))
 check(sum(caps)>=tot,f'当前所选素材最多可铺 {timeline_code(sum(caps))}，还差 {timeline_code(max(0,tot-sum(caps)))}。请换长素材、调整锁定入点或缩短目标。')
 sizes=[5]*len(shots);left=tot-sum(sizes);active=list(range(len(shots)))
 while left:
  denom=sum(weights[i] for i in active)
  factors=[weights[i] if denom else 1 for i in active]
  denom=sum(factors);before=0;acc=0;budget=left
  for i,factor in zip(active,factors):
   acc+=factor;end=round(budget*acc/denom)
   take=min(end-before,caps[i]-sizes[i]);before=end
   sizes[i]+=take;left-=take
  active=[i for i in active if sizes[i]<caps[i]]
  check(left<budget,'无法分配时长，请检查可用素材')
 edges=[0]
 for size in sizes:edges.append(edges[-1]+size)
 return list(zip(edges,edges[1:]))
def render(w,src,offset,n,out,filters=''):
 image=Path(src).suffix.lower() in ['.png','.jpeg','.jpg','.webp','.bmp']
 opts=['-loop','1'] if image else ['-ss',str(max(0,offset))]
 vf=f'fps={rate()},scale={dims()[0]}:{dims()[1]}:force_original_aspect_ratio=increase,crop={dims()[0]}:{dims()[1]},setsar=1,tpad=stop_mode=clone:stop_duration='+str(n/fps())
 if filters:vf+=','+filters
 encode(w,*opts,'-i',src,'-an','-vf',vf,'-frames:v',n,'-threads',4,'-preset','veryfast','-crf',16,'-pix_fmt','yuv420p','-c:v','libx264',out)
 check(out.exists() and out.stat().st_size>300 and abs(length(w,out)*fps()-n)<.6,'源片不够长或编码帧数异常')
def cut(w,s,secs,expected=None,options=None):
 global progress
 import timeline
 check(expected,'请确认目标序列')
 h,data,_=timeline.read(w,s,'cut',expected)
 direct.video_bridge(h)
 duration_advice(s)
 jobs=[];secs=secs or (s.get('targetFrames') or 0)/fps() or sum(c['dur'] for c in s['shots'])
 check(all(c.get('pick') for c in s['shots']),'请先检索或补齐每个镜头的素材')
 layout(s,secs) # Check capacity before spending model quota.
 progress="Astra 正在规划镜头时长与入点…";astra.edit(s,secs,w);plan=layout(s,secs)
 if options:
  import creative
  plan,report=creative.timing(w,s,plan,options)
  if options.get('_voiceAnchors') and isinstance(options['_voiceAnchors'],tuple):
   plan=options['_voiceAnchors']
   check(len(plan)==len(s['shots']) and plan[0][0]==0 and all(b>a and (i==0 or plan[i-1][1]==a) for i,(a,b) in enumerate(plan)),'配音锚点不连续')
 for j,(c,(a,b)) in enumerate(zip(s['shots'],plan)):
  progress=f'正在准备 V1 · {j+1}/{len(plan)}'
  u=s['library'][c['pick']];d=u['seconds'];frames=b-a
  src=Path(u['path'])
  check(src.is_file() and add(w,s,src)==c['pick'],f"{c['id']} 原素材已更改或移动，请重新检索")
  if u.get('created') and d and frames>round(d*fps()):
   import shot_media
   src=shot_media.encode(w,src,frames,'cover',alpha=src.suffix.lower()=='.mov',loop=True)
   d=frames/fps()
  limit=(round(d*fps()) if u.get('created') else math.floor(d*fps()+.001))-frames
  check(not d or limit>=0,f"{c['id']} 源视频不足 {frames/fps():g} 秒，请替换长素材或缩短时长")
  off=max(0,round(float(c['offset'])*fps())) if d else 0
  if d and off>limit:
   check(not c.get('pinned'),c['id']+' 指定入点后剩余时长不足，请调整')
   off=limit
  focus=c.get('centers',{}).get(c['pick'])
  if focus is not None and d and not c.get('pinned') and not (options or {}).get('pose'):
   frame=round(focus*fps())
   if not off<=frame<off+frames:off=max(0,min(limit,frame-frames//2))
  jobs.append(('V1',a,b,src,off,'video' if d else 'still'));c.update(offset=off/fps(),dur=frames/fps(),start=a,end=b)
 check(plan[-1][1]==round(secs*fps()),'剪辑方案与指定全片时长不一致')
 s['targetFrames']=plan[-1][1]
 if not options:
  import edit_recipe
  edit_recipe.check_ranges(jobs)
 if options:return jobs,report
 msg=direct.put(w,h,jobs,data,replace_lane='V1');s.update(sequence=h[5],sequenceProject=h[1])
 return msg+' · V1 '+timeline_code(plan[-1][1])+' · 已引用原文件，仅调整 V1，原声及包装轨保持原位'


def pack(w,s,i):
 c=s['shots'][i];h,data=direct.current(w);video=[r for r in data if r[0]=='V1']
 if s.get('sequence')==h[5] and 'start' in c:
  import timeline
  cuts,_=timeline.match(s,video)
  r=next((r for r in video if direct.frames(r)==cuts[i]),None)
 elif len(video)==len(s['shots']):r=video[i]
 elif s['name']=='当前项目':
  r=next((r for r in video if r[3].split(' ')[0]==c['id']),None)
  if not r:
   m=next((v for v in w.meta['video'][0] if v[0].split(' ')[0]==c['id']),None)
   r=next((r for r in video if m and direct.frames(r)==tuple(m[1:3])),None)
 else:r=None
 check(r,'当前序列未匹配到此镜头，请先按脚本粗剪')
 a,b=direct.frames(r);n=b-a;check(n>=5,'片段过短')
 motion,tr,fx=astra.fx(c)
 zoom=-1 if re.search('拉远|拉出|缩小',motion) else 1 if re.search('推|近|放大|穿越',motion) else 0
 fade=bool(re.search('淡|叠|溶|黑',tr));rotation=bool(re.search('旋转|转动',fx))
 native=(not motion or zoom or re.search('固定|静止',motion)) and (not tr or fade or '硬切' in tr) and (not fx or rotation)
 if native and (fade or zoom or rotation):
  try:
   direct.submit(w,h,data,['FX\t%d\t%d\t%d\t%d\t%d'%(a,b,zoom,fade,rotation)])
   return '已在当前 V1 添加 Premiere 原生关键帧'
  except RuntimeError as err:
   if 'NO_NATIVE' not in str(err):raise
 if not any([fx,zoom,fade]) and motion in ['','固定','静止'] and tr in ['','硬切']:return '当前镜头保留固定画面和硬切'
 tags=['暖色电影感','黑白复古','冷色科技','动感高饱和','柔和模糊']
 idx=tags.index(fx) if fx in tags else 0;filters=[]
 if fx=='旋转':filters.append('rotate=0.02*sin(2*PI*t/'+str(n/fps())+')')
 if zoom or re.search('平移|移动|摇|穿梭',motion):
  move='1.12-0.12*on/'+str(n) if zoom<0 else '1+0.12*on/'+str(n)
  x='iw/2-iw/zoom/2'
  if '平移' in motion or '摇' in motion:
   move='1.15';x=f'(iw-iw/zoom)*on/{n}'
  filters.append(f"zoompan=z='{move}':x='{x}':y='ih/2-ih/zoom/2':d=1:s={dims()[0]}x{dims()[1]}:fps={rate()}")
 if tr and '硬切' not in tr:filters.append('fade=t=in:n='+str(min(n//2,9))+(':color=white' if '白' in tr else ''))
 if fx or not filters:
  filters.append(['colorbalance=rs=.10:bs=-.07','hue=s=0','colorbalance=bs=.10:rs=-.06','eq=saturation=1.22:contrast=1.07','gblur=sigma=2'][idx])
 out=folder(w)/(uid()+'.mp4');render(w,r[6],direct.source_in(w,r),n,out,','.join(filters))
 generated(w,out)
 return direct.put(w,h,[('V1',a,b,out)],data)+' · AI 选取本地渲染效果，已替换该段'
def upload(w,h,n):
 check(0<n<=2*1024**3,'文件为空或超过 2 GB')
 name=Path(urllib.parse.unquote(h.headers['X-Name'])).name;ext=Path(name).suffix.lower()
 op=h.headers['X-Action'];allowed={'script':['.xlsx','.txt','.csv','.md','.docx','.pdf'],'voiceFile':['.mp3','.wav','.m4a','.aac','.flac','.ogg'],'asset':['.mp4','.mov','.m4v','.webm','.jpg','.jpeg','.png','.webp']}
 del allowed['asset']
 allowed['reference']=allowed['voiceFile']
 if op=='reference':check(n<=25*1024**2,'样声最大 25 MB')
 check(ext in allowed.get(op,[]),'文件格式不支持')
 if op=='script':check(n<=30*1024**2,'脚本最大 30 MB')
 f=folder(w)/(uid()+ext)
 with f.open('xb') as out:
  while n:
   buf=h.rfile.read(min(1024**2,n));check(buf,'上传中断');out.write(buf);n-=len(buf)
 return action(w,dict(op=op,file=f,name=name,target=h.headers.get('X-Target'),rev=int(h.headers['X-Rev']),version=urllib.parse.unquote(h.headers['X-Version']),index=int(h.headers['X-Index'])))
split_task=None
def split_status(w):
 task=split_task
 if not task:
  import voice_pool
  return dict(text=progress,**voice_pool.progress(w))
 if task['scope']!=getattr(w,'scope',''):return dict(text='其他序列正在拆镜')
 now=time.monotonic()
 return dict(text='正在中止拆镜…' if task['stop'].is_set() else task['text'],job=task['job'],
             elapsed=int(now-task['start']),batchElapsed=int(now-task['batch']))

def split_script(w,file):
 global split_task
 import budget
 now=time.monotonic();stop=threading.Event()
 task=dict(job=uid(),scope=getattr(w,'scope',''),start=now,batch=now,stop=stop,text='本地读取脚本…')
 split_task=task;token=budget.cancel_event.set(stop)
 def report(i,n,start,end,total,count,cached):
  verb='复用本地结果' if cached else 'Agent 拆镜'
  task.update(batch=time.monotonic(),text=f'{verb} · 第 {i}/{n} 批 · 原段 {start+1}–{end}/{total} · 前批已返回 {count} 镜')
 try:
  shots=parse(file)
  astra.script(shots,folder(w)/'split-cache',report,stop)
  return shots
 except InterruptedError:raise ValueError('拆镜已中止，原分镜未修改。重新上传同一脚本可复用已保存批次。') from None
 finally:
  budget.cancel_event.reset(token);split_task=None

def action(w,x):
 global progress
 try:
  if x.get('op') in ('voice','clone','voiceFree'):
   import voice_pool
   return voice_pool.task(w,lambda:_action(w,x))
  return _action(w,x)
 finally:progress=''

def _action(w,x):
 global progress
 w.active(x['version']);s=read(w);op=x['op'];progress=''
 if op=='get':
  if (x.get('voiceDesk') or x.get('readTimeline')) and getattr(w,'target',None):
   try:direct.current(w,allow_empty=True)
   except (ValueError,OSError,TimeoutError):w.clips=[]
  elif s.get('directorDraft') or any(u.get('created') for u in s['library'].values()):direct.current(w,allow_empty=True)
  video=[r for r in getattr(w,'clips',[]) if r[0]=='V1']
  if len(video)==len(s['shots']):
   for c,r in zip(s['shots'],video):c.update(start=direct.frames(r)[0],end=direct.frames(r)[1])
  return view(w,s)
 if op=='target':
  import timeline
  return timeline.read(w,s,x.get('mode','cut'))[2]
 check(s['rev']==x['rev'],'数据已更新，请重连后操作')
 i=int(x.get('index',0));check(op in ('script','reference','clone','voiceSettings','voiceFree','voiceFreePlace','voiceTrim','voiceExtract','voiceShelf','voiceCollect','voiceRename','voiceRemove','voiceLex','voiceFile','save') or 0<=i<len(s['shots']),'请先上传脚本或选择有效镜头')
 if op=='adviseShot':return __import__('shot_design').advise(w,s,x)
 if op=='composeBrief':return dict(prompt=__import__('shot_design').prompt(s,i,x.get('note','')[:1800]))
 if op in ('retryPartial','supplement','appendAt','trimShot'):
  import addon
  return addon.handle(w,s,x)
 c=None if op=='script' or not s['shots'] else s['shots'][i];msg='已保存'
 if op=='script':
  shots=split_script(w,x['file']);progress='分镜已完成，正在保存…';s['parsedShots']=json.loads(json.dumps(shots));f=folder(w)/'current.json'
  if f.exists():(f.parent/(uid()+'.json')).write_bytes(f.read_bytes())
  duration_advice(dict(shots=shots))
  for field in ('supplements','targetFrames','referenceCut','localVoices','directorDraft','directorAudio','directorBrief','directorStrategy','directorWarnings','directorMode','directorLessons'):s.pop(field,None)
  (w.d/'director-native.json').unlink(missing_ok=True)
  for field in ('voiceSettings','refSource','refWave','refRange','voiceHistory'):s.pop(field,None)
  s.update(cutEpoch=uid(),name=x['name'],source=str(x['file']),shots=shots,relayJobs={},voiceResults={},bindings={},castClips=[],samples=[],speaker=None,library={},sourceCount=0,excludedCount=0,reference=None,preview=None,engine=None,refText='',uploads=[],audio=None,sequence=None)
  if w.ledger()['stage']==1 and w.ledger()['state']=='draft':
   log=w.ledger();log.update(script=str(x['file']),source_hash=hashlib.sha256(x['file'].read_bytes()).hexdigest())
   tmp=w.project/'director.tmp';tmp.write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(w.project/'director.json')
  msg='已解析 '+str(len(shots))+' 个镜头'
 elif op=='save':
  if 'targetFrames' in x:
   validate_duration(s,x['targetFrames']);s['targetFrames']=x['targetFrames']
  if x.get('changes'):cast.edit(s,x['changes'])
  for k,v in x['fields'].items():
   check(k in 'original line voice desc scale sfx move title transition effect note offset'.split(),'字段错误')
   if k=='offset':check(0<=float(v)<s['library'][c['pick']]['seconds'],'源入点超出范围');v=float(v);c['pinned']=True
   else:check(isinstance(v,str) and len(v)<=3000,'文本过长')
   if k=='move' and v!=c[k]:c['transition']=next((u for u in ['叠化','穿梭','闪白','淡入','淡出','硬切'] if u in v),'')
   if c.get(k)!=v and k!='note':
    c['impact']=list(dict.fromkeys(c.get('impact',[])+(['配音','字幕','镜头时长','相邻剪点'] if k in ('original','line','voice') else ['画面','包装','相邻衔接'])))
   if k in ('original','line','voice') and c.get(k)!=v:
    c.pop('turns',None);c['dialogSource']='';c['dialogEdited']=True
   c[k]=v
  style=x.get('style',s['style']);check(isinstance(style,str) and len(style)<500,'风格要求过长')
  if style!=s['style']:s.update(samples=[],speaker=None,style=style)
 elif op=='bind':cast.bind(s,x);msg=x['role']+' 已采用 '+s['refName']
 elif op=='voice':msg=cast.generate(w,s,x.get('target'),x.get('selected'),x.get('auto',True) is True,x.get('variants',1),x.get('local',False) is True)
 elif op=='voicePlace':msg=cast.manual(w,s,x)
 elif op=='reference':msg=voiceclone.upload(w,s,x['file'],x['name'])
 elif op=='clone':
  text=x.get('refText','').strip();check(0<len(text)<=350,'请核对样声原文（最多 350 字）')
  import voice_desk
  audition=x.get('audition','').strip()[:150]
  if not audition:audition=next((t['text'][:65] for t in cast.turns(s) if x.get('role') in t['roles'] and t['text'].strip()),'')
  s.update(refText=text,engine='qwen')
  s['preview']=str(voiceclone.produce(w,dict(s,audition=audition,settings=s.get('voiceSettings',{}).get(x.get('role'),{}),lexicon=voice_desk.lexicon(s)),True)[0]);msg='Qwen3-TTS 试听已生成，请选择角色并采用音色，再勾选台词生成配音'
 elif op=='voiceFile':
  import timeline
  check(x.get('target'),'请重新确认音轨')
  h,data,info=timeline.read(w,s,'voiceFile',x['target'])
  frames,path=voicefile(w,s,x['file'])
  start=info['first'];jobs=[]
  check(start+frames<=info['last']+1,'上传的整片配音超过 V1，请先核对时长')
  if start:
   gap=folder(w)/(uid()+'.wav')
   with wave.open(str(gap),'wb') as g:g.setparams((1,2,48000,0,'NONE','NONE'));g.writeframes(bytes(2*samples(0,start)))
   generated(w,gap);jobs.append(('A1',0,start,gap))
  jobs.append(('A1',start,start+frames,path))
  msg=direct.put(w,h,jobs,data,replace_lane='A1');s.update(audio=str(path),castClips=[])
 elif op=='search':msg=search(w,s,x.get('folder',''))
 elif op.startswith('voice'):
  import voice_desk
  msg=voice_desk.handle(w,s,x)
  if isinstance(msg,dict):return msg
 elif op=='choose':
  check(x['key'] in c['options'],'候选不存在')
  check(not s['library'][x['key']].get('created'),'请重连新版面板后选择生成素材')
  choose(s,c,x['key']);msg='已采用，粗剪时应用'
 elif op in ['asset','generate']:
  src=localpath(x['path']) if op=='asset' else board(w,s,c)
  check(src.is_file() and src.suffix.lower() in MEDIA,'请选择视频或图片文件');k=add(w,s,src)
  if op=='generate':
   import shot_media
   shot_media.guard(w,s,x);shot_media.output(w,s,c,src,'AI 动态方卡')
   msg=c['id']+' 已加入方卡候选，点击采用写入 V1'
  else:
   s['library'][k]['label']=src.name;c['options'].insert(0,k);choose(s,c,k);msg='已替换候选，粗剪时应用' 
 elif op=='cut':
  check(x.get('target'),'请重开面板并确认目标序列')
  if 'targetFrames' in x:validate_duration(s,x['targetFrames'])
  msg=cut(w,s,x['targetFrames']/fps() if 'targetFrames' in x else float(x.get('seconds') or 0),x['target'])
 elif op=='pack':msg=pack(w,s,i)
 else:raise ValueError('无效操作')
 save(w,s);return view(w,s,msg)
