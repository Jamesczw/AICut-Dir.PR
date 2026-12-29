"""Match generated speech to live media, never by timeline position alone."""
import json,re,wave,os,math,difflib
from pathlib import Path
from clockrate import fps

def key(p):return os.path.normcase(os.path.abspath(p))

def remember(w,path,text):
 import studio
 try:
  if not text.strip():return
  row=dict(file=str(path),stamp=studio.media_key(Path(path)),text=text)
  with (w.d/'caption-voices.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
 except (OSError,AttributeError):pass

def records(w,s):
 out={}
 def add(path,text,stamp=''):
  if path and text:out[key(path)]=(text,stamp)
 item=s.get('freeTake',{})
 add(item.get('path'),item.get('text'))
 for r in [*s.get('voiceResults',{}).values(),*(v for vs in s.get('voiceHistory',{}).values() for v in vs)]:
  if r.get('stamp'):
   add(r.get('path'),r.get('text'),r['stamp'])
   if r.get('applied')==r['stamp']:add(r.get('placed'),r.get('text'))
 try:
  with (w.d/'caption-voices.jsonl').open(encoding='utf8') as f:
   for line in f:
    try:
     r=json.loads(line);add(r['file'],r['text'],r['stamp'])
    except (KeyError,TypeError,ValueError):continue
 except OSError:pass
 return out

def divide(a,b,text):
 text=' '.join(text.split()).replace('-->','→')
 parts=[]
 while len(text)>20:
  j=next((j for j in range(20,7,-1) if text[j-1] in '，。；！？、,!?; '),18)
  parts.append(text[:j]);text=text[j:]
 if text:parts.append(text)
 size=sum(map(len,parts));offset=0;rows=[]
 for p in parts:
  start=a+(b-a)*offset/size;offset+=len(p)
  if p.strip():rows.append([start,a+(b-a)*offset/size,p.strip()])
 return rows

def plan(w,s,data):
 import direct,studio
 lookup=records(w,s);tracks=[];fixed=[];lanes=set();used=0;trim=0
 for r in data:
  lane=r[0];path=r[6]
  if not re.fullmatch('A[1-9][0-9]*',lane) or r[5]!='online' or not path:continue
  text,stamp=lookup.get(key(path),('',''))
  if lane!='A1' and not text:continue
  a,b=map(float,r[1:3]);off=direct.source_in(w,r)
  if b<=a:continue
  lanes.add(lane)
  if text:
   try:
    with wave.open(path,'rb') as f:duration=f.getnframes()/f.getframerate()
    if abs(off)<.5/fps() and abs(duration-(b-a))<=.55/fps() and (not stamp or studio.media_key(Path(path))==stamp):
     fixed.extend(divide(a,b,text));used+=1;continue
   except (OSError,wave.Error,EOFError):pass
   trim+=1
  tracks.append((a,b,off,path,lane))
 merged=[]
 for a,b,off,path,lane in sorted(tracks,key=lambda t:(t[4],t[0])):
  if merged:
   u,v,k,p,l=merged[-1]
   if lane==l and path==p and abs(a-v)<.001 and abs(k+v-u-off)<.001:
    merged[-1]=(u,b,k,p,l);continue
  merged.append((a,b,off,path,lane))
 return sorted(t[:4] for t in merged),fixed,sorted(lanes,key=lambda t:int(t[1:])),used,trim

def combine(raw,fixed):
 # Split simultaneous speakers into non-overlapping SRT cues.
 events={}
 for i,(a,b,t) in enumerate(raw+fixed):
  a,b=round(a,3),round(b,3)
  if b>a:
   events.setdefault(a,[]).append((i,t));events.setdefault(b,[]).append((i,None))
 active={};out=[];prev=None
 for point,changes in sorted(events.items()):
  if active:
   text='\n'.join(dict.fromkeys(active.values()))
   if out and out[-1][1]==prev and out[-1][2]==text:out[-1][1]=point
   else:out.append([prev,point,text])
  for i,t in changes:
   if t is None:active.pop(i,None)
   else:active[i]=t
  prev=point
 return out

def norm(t):return re.sub(r'[\W_]','',t).lower()
def refs(lines,shots,lex,brand):
 hints=[];terms=set()
 for c in shots:
  t=' '.join(dict.fromkeys(str(c.get(k) or '') for k in ('line','voice'))).strip()
  if not t:t=str(c.get('original') or '')[:180]
  hints.append((t[:440],c.get('start'),c.get('end')))
  terms.update(re.findall(r'[A-Za-z][A-Za-z0-9.+-]{1,18}|[\u4e00-\u9fff]{2,14}(?:有限公司|集团|药业|制药|医院|大会|展会|连锁)',t))
 if brand:terms.add(brand[:48])
 rows=[]
 for i,(a,b,t) in enumerate(lines):
  u=norm(t);context=lines[i-1][2] if i and a-lines[i-1][1]<3 else ''
  following=lines[i+1][2] if i+1<len(lines) and lines[i+1][0]-b<3 else ''
  def score(h):
   text,start,end=h
   timed=isinstance(start,(int,float)) and isinstance(end,(int,float)) and start/fps()<b and end/fps()>a
   v=norm(text)
   if not v:return 0
   same=sum(m.size for m in difflib.SequenceMatcher(None,u,v,autojunk=False).get_matching_blocks())
   return same/max(len(u),1)+(.35 if timed else 0)
  matches=sorted(((score(h),j) for j,h in enumerate(hints)),reverse=True)
  timed=[t for t,start,end in hints if t and isinstance(start,(int,float)) and isinstance(end,(int,float)) and start/fps()<b+.12 and end/fps()>a-.12]
  ref=list(dict.fromkeys(timed[:12]+[hints[j][0] for val,j in matches[:3] if val>=.32]))
  if len(timed)>1:ref.insert(0,''.join(timed)[:180])
  ref=[t[:180] for t in ref[:14] if t] if sum(map(len,ref))<800 else [t[:160] for t in ref[:5]]
  joined=' '.join([*ref,context,t,following])
  words=[k for k,v in lex.items() if k in joined or (norm(v) and norm(v) in norm(joined))]
  words+=sorted(k for k in terms if k in joined or (len(k)>=3 and len(set(k)&set(t))>=2))
  rows.append(dict(spoken=t,previous=context,following=following,reference=ref,terms=words[:24]))
 return rows

def valid(row,text):
 old=row['spoken']
 if not text or any(x in text for x in ('\n','\r','-->')):return False
 def protected(t):
  t=re.sub(r'[零〇一二三四五六七八九]{4}(?=年)',lambda m:m[0].translate(str.maketrans('零〇一二三四五六七八九','00123456789')),t)
  return re.findall(r'\d+(?:[.点]\d+)?[%％]?|[零〇一二三四五六七八九十百千万亿两]+|不|没|无|未|非|否|禁止',t)
 if protected(text)!=protected(old):return False
 u,v=norm(old),norm(text)
 if not u or not v:return False
 evidence=row['reference']+row['terms']
 if v==u:return len(text)<=len(old)*2+2
 ratio=difflib.SequenceMatcher(None,u,v,autojunk=False).ratio()
 if ratio>=.50 and any(v in norm(z) for z in evidence) and abs(len(v)-len(u))<=max(2,len(u)//3):return True
 if ratio<.65 or abs(len(v)-len(u))>max(2,len(u)//5):return False
 for tag,a,b,c,d in difflib.SequenceMatcher(None,u,v,autojunk=False).get_opcodes():
  if tag=='equal':continue
  if tag=='replace' and max(b-a,d-c)==1:continue
  if max(b-a,d-c)>6 or not any(v[max(0,c-1):d+1] in norm(z) for z in evidence):return False
 return True

def reflow(lines,words,tracks=()):
 # Map edits back to local word boundaries; never move the outside anchors.
 out=[];runs=[]
 edges={round(t,3) for track in tracks for t in track[:2]}
 for a,b,text in lines:
  if runs and abs(a-runs[-1][1])<.003 and round(a,3) not in edges and len(runs[-1][2])<240:
   runs[-1][1]=b;runs[-1][2]+=text
  else:runs.append([a,b,text])
 for a,b,text in runs:
  seq=[(l,r,t) for l,r,t in words if a-0.001<=l and r<=b+.001]
  if len(text)<=18 or len(seq)<2 or b-a<1.3:
   out.append([a,b,text]);continue
  raw=''.join(t for l,r,t in seq)
  # Find stable boundaries using punctuation and surviving characters.
  edits=difflib.SequenceMatcher(None,raw.lower(),text.lower(),autojunk=False).get_opcodes()
  cut=[];pos=0
  for i,(l,r,t) in enumerate(seq[:-1]):
   pos+=len(t)
   j=next((u+pos-p for tag,p,q,u,v in edits if tag=='equal' and p<=pos<=q),None)
   if j is None:continue
   while j<len(text) and text[j] in '，。！？、：；,.!?; ”」':j+=1
   mid=round((r+seq[i+1][0])/2,3)
   if j<=0 or j>=len(text) or not a<mid<b:continue
   if re.search('[A-Za-z0-9]',text[j-1]) and re.match('[A-Za-z0-9]',text[j]):continue
   if cut and j<=cut[-1][0]:continue
   cut.append((j,mid,max(0,seq[i+1][0]-r)))
  points=[(0,a,0),*cut,(len(text),b,0)]
  best={0:(0,[])}
  for k,(j,t,pause) in enumerate(points[1:],1):
   opts=[]
   for q in range(k-1,-1,-1):
    head,start,_=points[q]
    length=j-head
    if length>26 and q<k-1:break
    if q not in best or t<=start:continue
    cost,prior=best[q]
    mark=text[j-1]
    penalty=0 if j==len(text) or mark in '。？！；!?' else 3 if mark in '，、：,' else 16
    penalty+=sum(9 for m in '。！？' if m in text[head:j-1])
    cost+=penalty+(length-13)**2*.11+max(0,length-19)**2*4+max(0,.85-(t-start))*22+max(0,t-start-4)*6-min(4,pause*14)
    opts.append((cost,prior+[[start,t,text[head:j]]]))
   if opts:best[k]=min(opts,key=lambda z:z[0])
  out.extend(best.get(len(points)-1,(0,[[a,b,text]]))[1])
 return out

def finish_cues(lines):
 # Only trim display text after segmentation. Keep paired closing marks and units.
 out=[]
 for a,b,text in lines:
  parts=[]
  for row in text.splitlines():
   t=re.sub(r"""[，。！？、；：…,.!?;:．｡､‥—\s]+(?=[”’」』）》】〉〕"')\]}]*$)""",'',row.rstrip())
   if t.strip():parts.append(t)
  if parts:out.append([a,b,'\n'.join(parts)])
 return out
