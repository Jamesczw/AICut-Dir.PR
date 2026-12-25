"""Explicit Premiere variant jobs. No automatic retry after dispatch."""
import re,uuid,urllib.parse,copy
from pathlib import Path
import direct,studio,contexts,director_gate,astra
from workflow import check
from clockrate import fps

def dimensions(text):
 text=text.lower().replace('：',':')
 m=re.search(r'(\d{3,5})\s*[x×*]\s*(\d{3,5})',text)
 ratio=re.search(r'(\d{1,3})\s*:\s*(\d{1,3})',text)
 r=tuple(map(int,ratio.groups())) if ratio else ()
 choices={'竖屏':(9,16),'横屏':(16,9),'方形':(1,1),'方屏':(1,1),'正方形':(1,1)}
 orient=next((v for k,v in choices.items() if k in text),())
 defaults={(9,16):(1080,1920),(16,9):(1920,1080),(1,1):(1080,1080),(4,5):(1080,1350),(4,3):(1440,1080),(3,4):(1080,1440)}
 pair=tuple(map(int,m.groups())) if m else defaults.get(r or orient)
 check(pair,'请写明画幅，如竖屏 9:16 或 1080×1920')
 w,h=pair
 check(all(64<=z<=8192 and z%2==0 for z in pair),'请填写 64–8192 范围内的偶数尺寸')
 check((not r or min(r)>0 and w*r[1]==h*r[0]) and (not orient or (w>h)-(w<h)==(orient[0]>orient[1])-(orient[0]<orient[1])),'画面方向、比例与分辨率冲突')
 return pair

def create(w,x,base):
 import director_flow as df,edit_recipe as er
 req=str(x.get('request','')).strip()[:1200]
 if x.get('op')=='preview':return dict(size='%d × %d'%dimensions(req))
 check(x.get('op')=='create','版本操作无效')
 w.active(x['version'])
 h,rows=direct.current(w)
 check('VARIANT1' in h,'请重开扩展加载新版本桥接，若未生效请重启 Premiere')
 source=studio.read(w)
 label=str(x.get('label',''))[:40];aspect=x.get('style')=='更改画幅比例'
 size=dimensions(req) if aspect else tuple(map(int,h[4].split('x')))
 total=max(direct.frames(r)[1] for r in rows)
 n=int(x.get('frames') or total)
 check(0<n<=total,'新版本支持等长或缩短。加长请先补充镜头。')
 v=[r for r in rows if r[0]=='V1']
 shots=source['shots'];start=0;looks={}
 translated={}
 if x.get('style')=='多语言改编':
  check(req and n==total,'请指定目标语言并保持原时长')
  astra.select('low')
  texts=[dict(i=i,text=c.get('line') or c.get('voice')) for i,c in enumerate(shots) if c.get('line') or c.get('voice')]
  check(texts,'没有可翻译的台词')
  ans=astra.decide('按要求翻译每句台词，保留人名数字，i 对应原句。',[dict(language=req,lines=texts)],dict(lines=df.array(i='integer',text='string')))[0]
  translated={q['i']:q['text'].strip() for q in ans['lines']}
  check(len(v)==len(shots) and all(translated.get(t['i']) for t in texts),'请先对齐原分镜和 V1，或检查译文完整性')
 elif not aspect:
  astra.select('low')
  profile=next((p.get('note','') for p in er.profiles(w) if p['id']==x.get('style')),'')
  brief=[dict(i=i,start=direct.frames(r)[0],end=direct.frames(r)[1],name=r[3],script=astra.brief(shots[i]) if i<len(shots) else '') for i,r in enumerate(v)]
  plan=astra.decide('基于现有剪点为新版本选一个连续精彩区间，start 为起始帧，优先完整语句和动作。用景别变化表现节奏，looks 返回需调整的 V1 镜头零基 i、静态放大倍数 zoom 1-1.35，主体中心 x,y 0-1，不确定居中。不得虚构素材。',[dict(style=label,profile=profile,request=req,total=total,frames=n,fps=fps(),shots=brief)],dict(start='integer',looks=df.array(i='integer',zoom='number',x='number',y='number')))[0]
  start=max(0,min(total-n,int(plan['start'])))
  for l in plan['looks']:
   looks[int(l['i'])]=[max(1,min(1.35,l['zoom'])),max(.15,min(.85,l['x'])),max(.15,min(.85,l['y']))]
  check(any(0<=i<len(v) and z[0]>1.001 for i,z in looks.items()) or n<total,'当前要求未得到可执行的新剪点或景别变化，请明确版本要求')
 name=h[2][:50]+' · '+('%d×%d'%size if aspect else label)+' '+uuid.uuid4().hex[:4]
 body=['\t'.join(map(str,['VARIANT1',*size,urllib.parse.quote(name),start,start+n,total]))]
 body+=['\t'.join(map(str,[i,*values])) for i,values in looks.items() if 0<=i<len(v)]
 offsets=[direct.source_in(w,r) for r in rows]
 result=direct.submit(w,h,rows,body)
 check(len(result)>=3 and result[0]=='VARIANT1' and result[1]!=h[5],'请检查新序列，未自动重试')
 child=contexts.resolve(base,contexts.key(h[1],result[1]))
 header,clips=direct.current(child,allow_empty=True)
 s=studio.read(child)
 for k in ['source','sourceFolder','parsedShots','library','style','speaker','samples','uploads']:
  if k in source:s[k]=copy.deepcopy(source[k])
 s.update(name=name,shots=[],targetFrames=n,variantOf=w.scope)
 links={}
 for row in clips:
  a,b=direct.frames(row)
  idx=next((j for j,r in enumerate(rows) if r[0]==row[0] and r[6]==row[6] and abs(max(0,direct.frames(r)[0]-start)-a)<=1 and direct.frames(r)[1]>start),None)
  if idx is None:continue
  old=rows[idx];off=max(0,offsets[idx]+float(row[4])-float(old[4]))
  links[row[0]+':'+row[7]]=dict(path=row[6],inTime=off,readTime=float(row[4]))
  if row[0]!='V1':continue
  i=v.index(old)
  shot=copy.deepcopy(shots[i]) if i<len(shots) else studio.shot({'画面描述':row[3]})
  if i in translated:shot.pop('turns',None);shot.update(line=translated[i],voice='',dialogSource=translated[i],dialogEdited=True,impact=['重配音','重制字幕'])
  shot.update(start=a,end=b,id='S%03d'%(len(s['shots'])+1),dur=(b-a)/fps(),offset=off,pinned=True,pick=None)
  if Path(row[6]).is_file():
   try:
    key=studio.add(child,s,Path(row[6]));shot.update(pick=key,options=list(dict.fromkeys([key]+shot.get('options',[]))))
   except Exception:pass
  s['shots'].append(shot)
 if translated:
  from continuity import write_srt
  languageFile=write_srt(child,[(c['start'],c['end'],c['line']) for c in s['shots'] if c.get('line')])
 studio.save(child,s)
 er.save_json(child.d/'director-native.json',dict(scope=child.scope,draft='variant-'+result[1],rev=s['rev'],links=links,counts={'V1':len(s['shots'])}))
 warn=' · 请检查构图、关键帧、字幕及锁定轨道' if result[2]!='0' or any(r[0]!='V1' and r[0].startswith('V') for r in clips) and aspect else ''
 if not clips or abs(max(direct.frames(r)[1] for r in clips)-n)>1 or header[4]!='%dx%d'%size:warn+=' · 尺寸或时长未完全符合，请检查新序列'
 return dict(message='已新建 '+name+warn+(' · 原声保留，译文字幕草稿 '+str(languageFile) if translated else ''))
