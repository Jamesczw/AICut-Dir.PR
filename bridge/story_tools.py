"""Local editorial helpers. No third-party project source or model downloads."""
import re
from pathlib import Path
import astra,studio,direct,sound,shot_media
from clockrate import fps
from workflow import check

def strategy(text):
 from commercial import recipe
 rule=recipe(text)
 if rule:return [rule]
 rules=[('纪录|纪实','以现场声和人物行动串起地点、过程、结果，保留证据镜头，避免跨事件拼接。'),
        ('访谈|采访|播客','以问答及反应为主，删口误后用相关细节覆盖跳切。'),
        ('情绪|音乐|蒙太奇','围绕视觉母题按乐句组镜，按构图和动作方向呼应，高潮后留出收束。'),
        ('科普|知识|讲解','先问题再机制和证据，图解处保留阅读时间。'),
        ('广告|产品|商业','场景需求、产品特写、使用结果和独立定版依次呈现。'),
        ('教程|操作','按先后顺序保留操作、反馈和结果。')]
 return [v for k,v in rules if re.search(k,text)] or ['依据确认方案组织叙事与节奏，镜头衔接优先动作与视线。']

def numbers(text):
 return re.findall(r'\d+(?:[.,]\d+)*%?',text)

def polish(row):
 source={k:row.get(k,'') for k in ('line','voice')}
 check(any(source.values()),'本镜没有台词或旁白')
 answer=astra.decide('仅润色中文台词与旁白。删空话和模板腔，保留角色、口语停顿、事实、品牌、数字、否定和确定程度。不新增内容，不交换字段。空字段保持为空。',[source],dict(line='string',voice='string'))[0]
 for k,v in source.items():
  check(bool(v.strip())==bool(answer[k].strip()) and numbers(v)==numbers(answer[k]) and len(answer[k])<=2500,'润色改变数字或字段，请保留原句')
 return dict(original=source,suggestion={k:answer[k] for k in source})

def extract(w,s,i,snapshot):
 _,data=direct.current(w)
 check(shot_media.v1_key(data)==snapshot,"当前画面已经更改，请刷新")
 a,b=shot_media.slot(s,i,data)
 rows=[r for r in data if r[0]=='V1' and direct.frames(r)==(a,b) and r[5]=='online']
 check(len(rows)==1,'请选取单一在线 V1 原片')
 r=rows[0];src=Path(r[6]);off=direct.source_in(w,r)
 check(src.is_file() and src.suffix.lower() in ('.mov','.mp4','.mkv','.avi','.m4v','.webm','.mts','.mxf'),'需要在线原视频')
 folder=w.project/'无损截取';folder.mkdir(exist_ok=True)
 dest=folder/(studio.uid()+src.suffix)
 result=sound.ff(w,'-n','-ss',off,'-i',src,'-t',(b-a)/fps(),'-map','0:v:0','-map','0:a?','-c','copy','-avoid_negative_ts','make_zero',dest)
 check(not result.returncode and dest.exists() and dest.stat().st_size>0,'该封装不支持直接复制，请检查原片编码')
 return dict(message='已另存原片及其自带音频，边界受关键帧影响 · '+str(dest))

def subtitles(lines,language,semantic,notify,words=()):
 check(language in ('','英语','日语','韩语','西班牙语','法语'),'不支持的目标语言')
 out=[];miss=0
 for start in range(0,len(lines),36):
  batch=lines[start:start+36]
  notify('字幕分句与翻译 · '+str(start+1)+' / '+str(len(lines)))
  inputs=[dict(source=t,previous=lines[i-1][2] if i else '',following=lines[i+1][2] if i+1<len(lines) else '') for i,(_,_,t) in enumerate(batch,start)]
  try:
   answers=astra.decide('按上下文逐条处理 source。不要跨条搬移文字。'+('按语义将原句分为最多两行，在自然停顿处插入 |，其余字词标点不变。' if semantic else '保留原句。')+('译文也在相同语义处用 | 分隔。另将本条译为'+language+'，保留阿拉伯数字、专名与否定。' if language else '译文留空。'),inputs,dict(source='string',translation='string'))
  except InterruptedError:raise
  except ValueError:
   import budget
   budget.check_open();answers=[{} for _ in batch];miss+=len(batch)
  for (a,b,t),v in zip(batch,answers):
   text=v.get('source','')
   if not semantic or text.replace('|','')!=t or text.count('|')>1:text=t
   tr=' '.join(v.get('translation','').split())
   if language and (not tr or numbers(tr)!=numbers(t) or '-->' in tr):
    if v:miss+=1
    tr=''
   parts=text.split('|');translations=tr.split('|') if tr else ['','']
   if len(parts)==2 and all(parts) and len(translations)==2:
    seq=[v for v in words if a<=(v[0]+v[1])/2<b]
    if ''.join(v[2] for v in seq)==t:
     boundary=next((r for j,(_,r,_) in enumerate(seq) if ''.join(v[2] for v in seq[:j+1])==parts[0]),None)
     if boundary and a+.55<=boundary<=b-.55:
      out.extend([[l,r,part+('\n'+sub if sub else '')] for l,r,part,sub in zip((a,boundary),(boundary,b),parts,translations)])
      continue
   tr=tr.replace('|',' ')
   out.append([a,b,text.replace('|','\n')+('\n'+tr if language and tr else '')])
 check(len(out)>=len(lines) and all(a<b for a,b,t in out),'字幕时码有误，已保留原文件')
 return out,miss
