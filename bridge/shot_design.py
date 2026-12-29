"""Local storyboard enrichment, optional creation briefs and snapshot-only AI suggestions."""
import re,json,tempfile
from pathlib import Path
from workflow import check
from clockrate import fps
import visual_memory as vm

def board(c,prev=None,nxt=None):
 desc=c.get('desc') or c.get('picture') or c.get('original') or c.get('line') or ''
 parts=[i.strip() for i in re.split('随后|接着|然后|最后|转而|[，。；→]',desc) if i.strip()]
 who=c.get('role') or c.get('aiRole') or (parts or ['主体待定'])[0][:32]
 title=c.get('title','')
 mode,_,shape=vm.classify(desc+' '+title)
 light=next((v for pat,v in [('科技|未来','冷调轮廓光'),('展馆|会议|现场','保留真实现场光'),('夜|黄昏','保留暗部层次'),('商品|产品','侧光表现材质')] if re.search(pat,desc)),'承接现场色温')
 cue=c.get('move') or c.get('camera') or ''
 if not cue:
  cue=next((v for k,v in [(r'穿越|进入|进门','沿入口消失点推进，越过遮挡后缓停'),(r'展示|产品|细节','由主体推至细节，读数时停稳'),(r'走|跑|转身','跟随动作，保持画面行进方向'),(r'问|答|对话','保持视线轴，反应处切换景别')] if re.search(k,desc)),'稳定构图，动作落点留读')
 return {'运镜建议':cue,'主体与空间':who+' · '+desc[:88],'构图与光影':' · '.join(filter(None,[c.get('scale'),shape,light])),'起始':parts[0][:64] if parts else '保留动作准备','结束':parts[-1][:64] if len(parts)>1 else '保留动作落点与反应','衔接':(c.get('transition') or c.get('move') or c.get('camera') or '顺动作方向')[:58]+(' → '+(nxt.get('desc') or nxt.get('picture') or '')[:38] if nxt else ' · 片尾留读'),'制作方式':c.get('production') or mode}

def design(s,i):
 shots=s['shots'];c=shots[i];b=board(c,nxt=shots[i+1] if i+1<len(shots) else None)
 if c.get('poseSource')==c.get('desc') and '→' in c.get('pose',''):b['起始'],b['结束']=c['pose'].split('→',1)
 return b
def prompt(s,i,note):
 c=s['shots'][i];b=design(s,i)
 rules=[('故事板|分镜图','按镜号顺序绘制多格故事板，同一角色、空间和光向，标明镜号与运动箭头。'),('三视图|服装组|表情组','同人同尺度正侧背三视图，分组表现服装、表情变化，保持五官。'),('商品|道具|包装','保留原包装和标识，优先真实素材合成，多角度资产展示时统一比例。'),('融合|合成|放入|放在','分别绑定主体、商品、环境与构图，检查透视、遮挡、手部接触与阴影。'),('修复|修改|保持','仅调整点名的问题，锁定无关区域和动作。')]
 target=next((v for pat,v in [('即梦|seedance','按秒列出动作、运镜、首尾状态和参考图编号'),('可灵|kling','明确首尾帧、主体运动幅度和镜头路径'),('runway','简短正向英文动作指令，区分主体与镜头'),('gpt image','明确构图、材质、参照物及需保留区域'),('remotion','分解为逐帧图层、时长和缓动参数')] if re.search(pat,note,re.I)),'按目标媒介组织画面与动作')
 return '\n'.join(filter(None,[note or c.get('desc') or c.get('original'),*['%s · %s'%v for v in b.items()],*[v for pat,v in rules if re.search(pat,note)],target]))
def enrich(w,s,i,x,d,brief):
 import studio
 note=brief['requirements']
 brief.update(board=design(s,i),creativePrompt=prompt(s,i,note),priorCorrections=vm.hints(w,s['shots'][i]))
 if re.search('故事板|分镜图',note):
  brief['panels']=[dict(id=c['id'],board=design(s,j)) for j,c in enumerate(s['shots'][i:i+8],i)]
 repair=x.get('repair')
 if repair:
  c=s['shots'][i];u=s['library'].get(repair,{})
  check(repair in c['options']+c.get('audioOptions',[]) and u.get('relayKind')==brief['kind'] and Path(u['path']).is_file(),'原版本不可用或素材类型不符')
  brief['repair']=dict(source=u['path'],original=u.get('requirements',''),rule='先检查原素材，按修改要求诊断原因，优先局部修复或合成，保留其余内容，另存新版本。')
 refs=x.get('refs') or []
 check(isinstance(refs,list) and len(refs)<=6,'最多六个参考')
 for f in refs:
  p=studio.localpath(f)
  check(p.is_file() and p.suffix.lower() in studio.MEDIA,'参考素材不可用 '+p.name)
 if refs:brief['fusion']=dict(paths=refs,rule='依用户描述分配人物、商品、背景和构图，保持比例、光向与标识')
 if brief['kind']=='audio':
  for field in ['creativePrompt','board','panels','priorCorrections','fusion']:brief.pop(field,None)

def advise(w,s,x):
 import addon,direct,astra,director_flow as df,timeline,budget
 budget.check_open()
 h,data=addon.active(w,s,x);i=x['index'];c=s['shots'][i]
 check(c['id']==x['shot'] and h[11]=='free','镜号变化或 V1 已锁定')
 live=addon.actual(w,s,i,data);a,b=live['a'],live['b'];n=b-a
 tracks=[r for r in data if r[0]=='V1']
 selected=[r for r in tracks if direct.frames(r)[0]<b and direct.frames(r)[1]>a]
 check(len(selected)==1 and direct.frames(selected[0])==(a,b) and selected[0][5]=='online','无法唯一定位 V1 单段，请刷新或手动选择')
 row=selected[0];pos=tracks.index(row)
 check(live['key'] and Path(row[6])==Path(s['library'][live['key']]['path']),'当前片段与候选源不一致，请先刷新或人工核对')
 offset=round(direct.source_in(w,row)*fps())
 check(offset==live['offset'] or not s['library'][live['key']]['seconds'],'实际入点已变化，请刷新')
 choices=[];sheets=[]
 for k in list(dict.fromkeys([live['key'],*c.get('options',[])]))[:5]:
  try:
   p,u=addon.media(s,k)
   if u.get('role')=='overlay':continue
   end=round(u['seconds']*fps())-n if u['seconds'] else 0
   if end<0:continue
   center=offset if k==live['key'] else max(0,round(c.get('centers',{}).get(k,0)*fps())-n//2)
   taps=[max(0,min(end+n-1,center+z)) if u['seconds'] else 0 for z in [-n//2,0,n//2,n-1,n+n//2]]
   pics=[df.frame(w,p,t/fps()) for t in taps]
   if not all(pics):continue
   sheets.append(('V'+str(len(choices)),pics));choices.append(dict(key=k,maxIn=end,samples=taps,original=k==live['key']))
  except (KeyError,OSError,ValueError):continue
 check(choices and choices[0]['original'],'原片无法采样或可用时长不足，未写入')
 for j,label in [(pos-1,'prev'),(pos+1,'next')]:
  if 0<=j<len(tracks):
   r=tracks[j];st,en=direct.frames(r)
   try:
    if (j<pos and en!=a) or (j>pos and st!=b):continue
    span=min(en-st-1,max(1,round(.32*fps())))
    lo=en-st-1-span if j<pos else 0
    pts=[lo+round(span*k/4) for k in range(5)]
    series={k:df.frame(w,r[6],direct.source_in(w,r)+k/fps()) for k in set(pts)}
    if all(series.values()):sheets.append((label,[series[k] for k in pts]))
   except (OSError,ValueError):pass
 with tempfile.TemporaryDirectory() as tmp:
  files=df.sheet(Path(tmp),'trim',sheets,1)
  ans=astra.decide('只建议当前V1镜头，严格保留邻镜及原有时长。优先相同运动矢量、动作相位或主体轮廓衔接，无证据不强加转场。图中V0为原片，prev末段、next开头各约0.32秒的五帧序列按时间排列供衔接。samples为源帧。优先在原片微调，必要才换候选。返回零基index和整数源入帧offset，不超过maxIn。无可靠方案返回index=-1。仅有静帧不能断言口型准确。reason简述证据与局限。',[dict(requirement=x.get('note','')[:600],board=design(s,i),line=c.get('line'),priorCorrections=vm.hints(w,c),fps=fps(),start=a,end=b,sourceIn=offset,choices=[{k:v for k,v in o.items() if k!='key'} for o in choices])],dict(index='integer',offset='integer',reason='string'),files)[0]
 hh,dd=direct.current(w)
 check(timeline.signature(h,data)==timeline.signature(hh,dd),'分析期间序列已修改，建议已丢弃，请刷新')
 idx=ans['index'];off=ans['offset']
 check(0<=idx<len(choices) and 0<=off<=choices[idx]['maxIn'],ans['reason']+' · 建议补充素材或手动选择，未写入')
 return dict(key=choices[idx]['key'],offset=off,reason=ans['reason'],a=a,b=b,signature=timeline.signature(h,data))
