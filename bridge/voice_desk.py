"""On-demand voice desk. Reusable voices are copied, never linked to project cleanup."""
import os,json,re,shutil,uuid,time,wave
from pathlib import Path
from workflow import check
from clockrate import fps
import voiceclone,voice_pool

def root():
 return Path(os.environ.get('AICUT_VOICES') or (r'E:\AppData\AI-Cut-Director\Voices' if Path('E:/').is_dir() else Path(os.environ['LOCALAPPDATA'])/'AIcutDirector/Voices'))
def write(f,d):
 f.parent.mkdir(parents=True,exist_ok=True)
 tmp=f.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False),'utf8');tmp.replace(f)
def shared():
 p=root()/'lexicon.json'
 return json.loads(p.read_text('utf8')) if p.is_file() else {}
def dictionary(text):
 result={}
 for row in text.splitlines():
  if not row.strip():continue
  k,sep,v=row.partition('=')
  check(sep and 0<len(k.strip())<=64 and 0<len(v.strip())<=100,'词典每行填写 原词=读法')
  result[k.strip()]=v.strip()
 check(len(result)<=300,'请将词条控制在 300 条以内')
 return result
def spoken(text,lex):
 if lex:text=re.sub('|'.join(map(re.escape,sorted(lex,key=len,reverse=True))),lambda m:lex[m[0]],text)
 return re.sub(r'(?<!\d)[12][0-9]{3}(?=年)',lambda m:m[0].translate(str.maketrans('0123456789','零一二三四五六七八九')),text)
def lexicon(s):return {**shared(),**s.get('voiceLex',{})}
def settings(x):
 out={}
 for k,lo,hi,v in [('speed',.7,1.3,1),('gain',-12,6,0),('pitch',-4,4,0),('pause',0,1.5,0)]:
  val=float(x.get(k,v));check(lo<=val<=hi,'参数超出范围');out[k]=val
 out.update(normalize=bool(x.get('normalize',True)),fit=bool(x.get('fit',True)),preset=str(x.get('preset','AI 自动匹配'))[:32])
 out['direction']=str(x.get('direction','')).strip()[:499]
 if x.get('curve') and out['direction']:out['curve']=curve(x['curve'])
 return out

# Relative tempo and pitch in semitones. Neutral keeps the original clone.
STYLES={'商业宣传':(1.05,.45),'大气纪录片':(.90,-1.2),'自然对话':(1.02,.2),
 '活力短视频':(1.13,1.25),'科技未来':(.97,-.55),'温暖治愈':(.91,.45),
 '新闻播报':(1.04,-.35),'悬疑反转':(.88,-1.4),'激情号召':(1.10,1.0)}
def curve(raw):
 import math
 result={}
 for key in ('rate','endRate','tone','endTone'):
  value=float(raw[key]);check(math.isfinite(value),'无效语调')
  result[key]=min(1.2,max(.8,value)) if 'rate' in key.lower() else min(2,max(-2,value))
 return result

def local_curve(cfg):
 rate,tone=STYLES.get(cfg.get('preset'),(1.,0.))
 note=cfg.get('direction','')
 for pattern,pair in [('低沉|严肃|厚重|沉稳',(.91,-1.1)),('温柔|温暖|治愈|亲切',(.92,.5)),('悲伤|难过|伤感',(.86,-.85)),('欢快|兴奋|活泼|热情|激昂',(1.12,1.15)),('平静|自然|平淡',(1.,0.))]:
  if re.search(pattern,note):rate,tone=pair;break
 end=rate
 if re.search('缓慢|舒缓|慢速|慢一点|放慢|慢一些',note):end=rate=.89
 if re.search('快速|快一点|快一些|加快',note):end=1.13
 if not re.search('后半|逐渐|渐快|先慢|最后',note):rate=end
 if re.search('先慢|渐快',note):rate,end=.9,1.12
 if re.search('先快|渐慢',note):rate,end=1.12,.9
 return dict(rate=rate,tone=tone,endRate=end,endTone=tone)

def free_job(w,src,s,role,text):
 import studio
 cfg=settings(s.get('voiceSettings',{}).get(role,{}))
 plan=cfg.get('curve') or local_curve(cfg)
 parts=[text]
 if plan['rate']!=plan['endRate'] or plan['tone']!=plan['endTone']:
  ends=[m.end() for m in re.finditer(r'[。！？；，、,!?;\n]+',text) if re.search(r'\w',text[:m.end()]) and re.search(r'\w',text[m.end():])]
  if ends:
   mid=min(ends,key=lambda i:abs(len(text)/2-i))
   parts=[text[:mid],text[mid:]]
 rows=[]
 for i,part in enumerate(parts):
  rate,tone=(plan['endRate'],plan['endTone']) if i else (plan['rate'],plan['tone'])
  row=dict(line=part,voice='')
  if rate!=1 or tone:row.update(styleSpeed=rate,stylePitch=tone)
  rows.append(row)
 job=dict(src,actor='自由配音',shots=rows,settings=cfg,lexicon=lexicon(s))
 files=voiceclone.produce(w,job)
 check(len(files)==len(rows) and all(files),'已中止自由配音' if voice_pool.stopped() else '未完成全部配音，未写入序列')
 if len(files)==1:return files[0]
 target=Path(files[0]).with_name(uuid.uuid4().hex+'.wav')
 with wave.open(str(target),'wb') as dst:
  for i,f in enumerate(files):
   with wave.open(str(f),'rb') as audio:
    if not i:dst.setparams(audio.getparams())
    else:dst.writeframes(bytes(round(cfg['pause']*audio.getframerate())*audio.getsampwidth()*audio.getnchannels()))
    dst.writeframes(audio.readframes(audio.getnframes()))
 return target

def catalog(w):
 rows=[]
 for f in root().glob('*/profile.json'):
  if not re.fullmatch('[a-f0-9]{32}',f.parent.name) or f.parent.resolve()!=f.parent:continue
  try:
   r=json.loads(f.read_text('utf8'))
   rows.append(dict(id=f.parent.name,name=r['name'],tags=r['tags'],star=r['star'],used=r['used'],sample=w.register(f.parent/'preview.wav')))
  except (OSError,KeyError,ValueError):continue
 return sorted(rows,key=lambda r:(r['star'],r['used']),reverse=True)
def profile(x):
 k=x.get('id','')
 check(re.fullmatch('[a-f0-9]{32}',k),'音色编号无效')
 p=root()/k
 check(p.resolve()==p and (p/'profile.json').is_file(),'音色已变更')
 return p,json.loads((p/'profile.json').read_text('utf8'))
def meta(x):
 n=x.get('name','').strip()
 check(0<len(n)<=64,'请填写音色名称，最多 64 字')
 return dict(name=n,tags=x.get('tags','')[:128],star=bool(x.get('star')))
def read_range(w,s,x):
 import direct,studio,sound
 h,data=direct.current(w)
 row=next((r for r in data if r[0]=='V1' and r[7]==x['node'] and list(direct.frames(r))==x['range']),None)
 check(row and row[5]=='online' and Path(row[6]).is_file(),'请先在 Premiere 选择在线的 V1 人物视频，再提取样声。')
 start=direct.source_in(w,row);length=min(120,float(row[2])-float(row[1]))
 check(length>=5,'参考声音时长不足，选中视频至少需要 5 秒。')
 src=studio.folder(w)/(studio.uid()+'.wav')
 r=sound.ff(w,'-protocol_whitelist','file,pipe','-ss',start,'-i',row[6],'-t',length,'-vn','-ar',24000,'-ac',1,src)
 check(not r.returncode,'该视频没有可用原声，请单独上传样声。')
 return voiceclone.upload(w,s,src,Path(row[6]).name)
def free_voice(w,s,x):
 import studio,direct,math
 h,data=direct.current(w,allow_empty=True)
 at=round(float(h[3])*fps())
 check(at>=0,'播放头位置无效')
 if x['op']=='voiceFree':
  text=x.get('text','').strip();role=x.get('role','')
  check(text,'请填写自由配音文案')
  src=s if x.get('source')=='clone' else s.get('bindings',{}).get(role,{})
  check(src.get('engine')=='qwen' and src.get('preview') and Path(src['preview']).is_file(),'请先克隆声音或选择已绑定的角色音色')
  if src is s:check(x.get('refText')==s.get('refText'),'样声原文已更改，请重新克隆声音')
  wav=free_job(w,src,s,role,text)
  check(wav,'已中止自由配音' if voice_pool.stopped() else '未生成音频，请检查样声及文案')
  dest=studio.folder(w)/('自由配音_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]+'.wav')
  with wave.open(str(wav),'rb') as source:
   count=source.getnframes();hz=source.getframerate()
   check(count>0,'音频为空')
   length=round(math.ceil(count*fps()/hz)*hz/fps())
   with wave.open(str(dest),'wb') as output:
    output.setparams(source.getparams())
    output.writeframes(source.readframes(count)+bytes((length-count)*source.getnchannels()*source.getsampwidth()))
  take=dict(path=str(dest),text=text,pending=True,message='自由配音已生成，尚未铺排')
  import caption_sources
  caption_sources.remember(w,dest,text)
  s['freeTake']=take
  studio.save(w,s)
  if voice_pool.stopped():return '已中止，音频已保留'
 else:
  take=s.get('freeTake',{})
  check(take.get('pending'),'没有待放置的自由配音')
  dest=Path(take['path'])
 try:
  studio.progress='正在导入自由配音并写入当前序列…'
  with wave.open(str(dest),'rb') as wf:
   frames=round(wf.getnframes()*fps()/wf.getframerate())
  check(frames>0,'音频为空')
  end=at+frames
  lane=direct.free_lane(h,data,'A',at,end)
  if 'DIALOG1' in h and int(h[6]) and '1' not in next((v[6:].split(',') for v in h if v.startswith('ALOCK:')),[]) and not any(r[0]=='A1' and direct.frames(r)[0]<end and direct.frames(r)[1]>at for r in data):
   lane='A1'
  direct.put(w,h,[(lane,at,end,dest)],data)
  take.update(pending=False,message='自由配音已导入项目素材库 · '+lane+' · '+studio.timeline_code(at))
 except Exception as exc:
  take['message']='音频已保留，铺排未确认，请核对序列后再放置 · '+(str(exc) or type(exc).__name__)
 return take['message']

def handle(w,s,x):
 import cast,studio,astra
 op=x['op'];role=x.get('role','')
 cfg=s.setdefault('voiceSettings',{})
 if op in ('voiceFree','voiceFreePlace'):return free_voice(w,s,x)
 if op=='voiceLocate':
  import direct,timeline,mcp
  t=next(t for t in cast.turns(s) if t['key']==x['turn'])
  h,data=direct.current(w)
  ranges,_=timeline.match(s,[r for r in data if r[0]=='V1'])
  for c,(a,b) in zip(s['shots'],ranges):c.update(start=a,end=b)
  try:a=cast.slot(s,t,data)[0]
  except ValueError:a=ranges[t['index']][0]
  mcp.invoke('seek',a/fps())
  return dict(frame=a)
 if op=='voiceRetime':
  r=s['voiceResults'][x['turn']]
  check(r['stamp']==x['stamp'] and r['end']>r['start'],'候选已变化，请刷新')
  old=Path(r['path'])
  check(old.is_file() and studio.media_key(old)==r['stamp'],'原配音已变化')
  dur=(r['end']-r['start'])/fps()
  path=old.with_name(uuid.uuid4().hex+'.wav')
  studio.encode(w,'-i',old,'-af',f"atempo={min(1.15,max(1,r['seconds']/dur*1.006))}",'-ar',48000,'-ac',1,path)
  with wave.open(str(path)) as wav:seconds=wav.getnframes()/48000
  cast.remember(s,x['turn'],r)
  r.pop('lastError',None)
  r.update(path=str(path),stamp=studio.media_key(path),pending=True,status='调整后仍过长，请精简台词' if seconds>dur else '已调整语速 · 待试听',seconds=round(seconds,3))
  cast.remember(s,x['turn'],r)
  return r['status']
 if op=='voiceShelf':return dict(items=catalog(w),shared=shared())
 if op=='voiceSettings':
  check(role in cast.roles(s) or not role and not cast.roles(s),'请先选择有效角色')
  if x.get('reset') is True:
   cfg.pop(role,None);return '当前角色和自由配音已恢复默认，音色保持不变'
  val=settings({k:v for k,v in x['prefs'].items() if k!='curve'})
  previous=cfg.get(role,{})
  msg='已应用到当前角色和自由配音'
  if val['direction']:
   if x.get('interpret') is True:
    studio.progress='Agent 正在解析风格要求…'
    try:
     val['curve']=curve(astra.single('为克隆音色设计朗读韵律。按风格要求优先，预设其次。rate 和 endRate 是前后半段相对速度 0.8 到 1.2，tone 和 endTone 是前后半段相对音高半音 -2 到 2。无变化要求时前后一致。',dict(preset=val['preset'],direction=val['direction']),rate='number',endRate='number',tone='number',endTone='number'))
    except (ValueError,RuntimeError,OSError,KeyError,TypeError,IndexError):msg+=' · Agent 未完成解析，已用本地规则匹配'
   elif all(previous.get(k)==val[k] for k in ('preset','direction')) and previous.get('curve'):val['curve']=previous['curve']
   else:msg+=' · 使用本地风格匹配'
  cfg[role]=val
  return msg
 if op=='voiceLex':
  words=dictionary(x['text'])
  if x.get('shared'):write(root()/'lexicon.json',words)
  else:s['voiceLex']=words
  return '已保存发音词典，字幕原文保持不变'
 if op=='voiceExtract':return read_range(w,s,x)
 if op=='voiceTrim':
  src=Path(s['refSource'])
  check(src.is_file() and src.resolve().parent==studio.folder(w).resolve(),'请重新上传原始样声')
  return voiceclone.upload(w,s,src,s['refName'],x.get('span'))
 if op=='voiceCollect':
  check(s.get('engine')=='qwen' and s.get('preview') and s['refText']==x.get('refText'),'请先用当前样声和原文生成试听')
  r=dict(**meta(x),used=time.time(),text=s['refText'],prefs=cfg.get(role,{}))
  p=root()/uuid.uuid4().hex;p.mkdir(parents=True)
  for key in ('reference','preview'):shutil.copyfile(s[key],p/(key+'.wav'))
  write(p/'profile.json',r)
  return '音色已保存到本地音色库'
 if op in ('voiceUse','voiceRename','voiceRemove'):
  p,r=profile(x)
  if op=='voiceRemove':
   check(x.get('confirm') is True,'请确认删除')
   for name in ('profile.json','reference.wav','preview.wav'):(p/name).unlink(missing_ok=True)
   p.rmdir();return '已删除库中音色，工程中的副本保留'
  if op=='voiceRename':r.update(meta(x))
  else:
   check(role in cast.roles(s),'请先选择角色')
   target=studio.folder(w)/studio.uid();target.mkdir()
   for k in ('reference','preview'):shutil.copyfile(p/(k+'.wav'),target/(k+'.wav'))
   bind=dict(engine='qwen',refName=r['name'],reference=str(target/'reference.wav'),preview=str(target/'preview.wav'),refText=r['text'])
   s.setdefault('bindings',{})[role]=bind;cfg[role]=settings(r.get('prefs',{}));r['used']=time.time()
  write(p/'profile.json',r)
  return '已更新音色' if op=='voiceRename' else role+' 已绑定 '+r['name']
 if op=='voiceSuggest':
  options=catalog(w);check(options,'请先保存音色')
  rows=[dict(role=k,lines=[t['text'][:100] for t in cast.turns(s) if k in t['roles']][:2]) for k in cast.roles(s)]
  answer=astra.decide('按角色台词推荐音色编号，返回零起始的 choice 和简短理由 why。音色：'+json.dumps([[r['name'],r['tags']] for r in options],ensure_ascii=False),rows,dict(choice='integer',why='string'))
  return dict(matches=[dict(role=t['role'],why=a['why'],**options[a['choice']]) for t,a in zip(rows,answer) if 0<=a['choice']<len(options)])
 if op=='voiceExample':
  items=[t for t in cast.turns(s) if role in t['roles'] and t['text'].strip()][:80]
  check(items,'此角色暂无台词')
  reply=astra.single('按声线辨识度和语气变化挑选一句适合试音的代表性原台词，优先 8 到 25 个字，choice 是从零开始的序号。',dict(role=role,lines=[t['text'][:150] for t in items]),choice='integer')
  idx=reply['choice'];check(0<=idx<len(items),'未匹配到台词，请手动输入')
  return dict(text=items[idx]['text'][:150],shot=items[idx]['shot'])
 if op=='voiceDirection':
  t=next(t for t in cast.turns(s) if t['key']==x['turn'])
  return astra.single('给出不改变含义、专名与数字的精简台词 short 和建议的配音情绪、语速、重音 note。只供选择。',dict(line=t['text'],note=t['note'],style=s['style']),short='string',note='string')
 raise ValueError('未知配音操作')
