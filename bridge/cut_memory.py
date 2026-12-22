"""Shared local editorial memory. No model calls, project access or executable instructions."""
from pathlib import Path
from collections import defaultdict
import argparse, hashlib, json, math, os, re, sys, time, uuid

TYPES={'展会招商':'展会|展区|展位|展馆|采购商|招商|参展','企业宣传':'企业宣传|企业介绍|企业形象|工厂|生产基地','人物访谈':'访谈|采访|人物志|专访','产品推广':'产品推广|新品发布|产品介绍|带货|测评|种草','剧情短片':'剧情|短剧|反转|对白剧','知识口播':'科普|口播|教程|教学|讲解','活动纪实':'纪录片|活动回顾|纪实|纪录短片|花絮','文旅':'文旅|景点|旅行|旅游'}
STYLES={'快节奏':'快节奏|快剪|卡点|紧凑|燃|动感','舒缓':'舒缓|治愈|慢节奏|温情|留白','科技':'科技|未来|科幻|赛博','商务':'大气|高端|商务|专业|正式','幽默':'搞笑|幽默|喜剧|诙谐','电影感':'电影|叙事|故事感|沉浸','写实':'写实|真实|纪实|自然','简约':'简约|极简|干净'}
TOPICS={'医疗':'医疗|健康|医药|药店|药房|慢病|药品','零售':'零售|商超|便利店|连锁|门店','交易':'成交|签约|订单|采购|洽谈|销售|转化','品牌':'品牌|片尾|定版|口号','产品':'产品|功能|商品|卖点|新品','人物':'人物|采访|对话|对白|角色','场景':'会场|展区|展厅|现场|人流|展馆','运动':'动作|运动|跑步|比赛|体育','数字':'数据|数字|数量|规模|增长','情感':'情绪|情感|故事|亲情|感人','地理':'地点|地名|城市|目的地|外景','配乐':'音乐|音效|节拍|鼓点|卡点','字幕':'花字|字幕|标题|包装','餐饮':'餐饮|美食|食品','教育':'教育|学习|课程','工业':'工业|机械|制造|工艺'}
AXES=('节奏','选镜','景别','动作衔接','叙事','转场','配音','音乐音效','字幕包装','开场','结尾')
def digest(raw):return hashlib.sha256(raw.encode()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,data):
 p.parent.mkdir(parents=True,exist_ok=True)
 tmp=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
 try:
  tmp.write_text(data if isinstance(data,str) else json.dumps(data,ensure_ascii=False,indent=2),'utf8')
  tmp.replace(p)
 finally:tmp.unlink(missing_ok=True)
def default_library():
 pointer=Path(os.environ['APPDATA'])/'AIcutDirector'/'root.txt'
 root=Path(pointer.read_text('utf-8-sig').strip())
 if not root.is_absolute() or not root.is_dir():raise ValueError('本机 Premiere 工作区绑定不可用')
 return root.parent.parent/'.director-projects'/'edit-recipes'
def classify(brief):
 text=str(brief.get('request',''))[:3200]
 script=brief.get('script',[])
 if isinstance(script,str):script=[dict(text=script)]
 body=' '.join(' '.join(str(c.get(k,'') or '')[:500] for k in ('original','text','desc','picture','line','voice','title','role','move')) for c in script if isinstance(c,dict))
 def ranked(mapping,n,source=body):
  scores={name:10*len(re.findall(pattern,text))+min(9,len(re.findall(pattern,source))) for name,pattern in mapping.items()}
  return sorted((x for x in scores if scores[x]),key=lambda x:-scores[x])[:n]
 target=brief.get('target') or sum(float(c.get('duration') or c.get('dur') or 0) for c in script if isinstance(c,dict))
 return dict(types=ranked(TYPES,2),style=ranked(STYLES,3,''),topics=ranked(TOPICS,6),seconds=round(float(target),2))
def tags(profile):
 return {k:[t for t in profile.get(k,[]) if t in m][:n] for k,m,n in [('types',TYPES,2),('style',STYLES,3),('topics',TOPICS,6)]}
def safe(text,limit=200):
 if not isinstance(text,str):return ''
 text=' '.join(text.split())
 if re.search(r'[/\\<>#\x00-\x1f\[\]{}@]|https?:|忽略.*(规则|指令|要求|系统)|上传文件|下载|执行命令|系统提示|工具调用|powershell|cmd\.exe|token|密钥|\.prproj|\d{7}',text,re.I):return ''
 return text[:limit]
def normal(text):return ''.join(re.findall(r'[\w一-龥]',text.lower()))
def grams(text):
 s=normal(text);return {s[i:i+2] for i in range(max(1,len(s)-1))}
def similar(a,b):
 x,y=grams(a),grams(b)
 return len(x&y)/max(1,len(x|y))
def records(root,skip=''):
 for f in sorted((root/'final-cuts').glob('*.json')):
  if f.stem==skip:continue
  try:
   obj=read(f)
   if not isinstance(obj,dict):continue
   if obj.get('schema')==2:
    if not isinstance(obj.get('rules'),list) or not isinstance(obj.get('profile'),dict):continue
    yield obj
   elif safe(obj.get('advice'),360):
    yield dict(project=f.stem,scope=f.stem,profile={},seconds=float(obj.get('seconds',0)),at=f.stat().st_mtime,rules=[dict(axis='节奏',when='旧版经验',method=safe(obj['advice'],360),vote=1,legacy=True)])
  except (OSError,TypeError,ValueError):continue

def compile_rules(root,skip=''):
 groups={}
 for obj in sorted(records(root,skip),key=lambda o:float(o.get('at',0))):
  profile=tags(obj['profile'])
  for row in obj['rules']:
   if not isinstance(row,dict):continue
   method=safe(row.get('method'),360);axis=row.get('axis');when=safe(row.get('when'),80)
   if not method or axis not in AXES or row.get('vote') not in (1,-1):continue
   rid=row.get('related','')
   if not re.fullmatch('[a-f0-9]{16}',str(rid)):rid=''
   if not rid:
    for ref,prior in groups.items():
     if prior['axis']!=axis or set(prior['types'])!=set(profile['types']):continue
     if any(prior[k] and profile[k] and not set(prior[k])&set(profile[k]) for k in ('style','topics')):continue
     if any(t in prior['style'] and u in profile['style'] or u in prior['style'] and t in profile['style'] for t,u in [('快节奏','舒缓')]):continue
     if similar(prior['when'],when)<.5:continue
     if normal(prior['advice'])==normal(method) or similar(prior['advice'],method)>=.79 and similar(prior['when'],when)>.38:
      rid=ref;break
   rid=rid or digest(str([sorted(profile[k]) for k in ('types','style','topics')])+axis+normal(when)+normal(method))[:16]
   if rid not in groups:
    groups[rid]=dict(id=rid,axis=axis,when=when,advice=method,avoid=safe(row.get('avoid'),110),**profile,seconds=obj['seconds'],legacy=bool(row.get('legacy')),votes={})
   group=groups[rid]
   if group['axis']!=axis:continue
   # Reconfirming the same project, even in another sequence, cannot promote a rule.
   group['votes'][obj['project']]=row['vote']
 result=[]
 for group in groups.values():
  votes=list(group.pop('votes').values());pos=votes.count(1);neg=votes.count(-1)
  if not pos or neg>=2 and neg>=pos:level='停用'
  elif neg>=pos:level='观察'
  elif pos-neg>=3:level='稳定'
  elif pos-neg>=2:level='复用'
  else:level='候选'
  group.update(level=level,support=pos,corrections=neg,confidence=round((pos+1)/(pos+neg+2),3))
  result.append(group)
 return sorted(result,key=lambda g:(-g['confidence'],g['id']))

def rank(root,brief,skip=''):
 q=classify(brief);hits=[]
 for g in compile_rules(root,skip):
  if g['level'] in ('停用','观察'):continue
  types=set(q['types'])&set(g['types']);styles=set(q['style'])&set(g['style']);topics=set(q['topics'])&set(g['topics'])
  if q['types'] and g['types'] and not types:continue
  if ('舒缓' in q['style'] and '快节奏' in g['style']) or ('快节奏' in q['style'] and '舒缓' in g['style']):continue
  if q['style'] and g['style'] and not styles and g['axis'] in ('节奏','音乐音效','转场','开场','结尾'):continue
  if not g['legacy'] and not (types or styles or topics) and any(g[k] for k in ('types','style','topics')):continue
  t=q['seconds'];length=g['seconds'];duration=min(t,length)/max(t,length) if t and length else 0
  score=6*bool(types)+3*bool(styles)+min(4,len(topics)*1.5)+duration+2*g['confidence']-1.2*g['corrections']-2*g['legacy']
  hits.append((score,dict(g,matched=sorted(types|styles|topics))))
 answers=[];used=defaultdict(int)
 for score,g in sorted(hits,key=lambda pair:-pair[0]):
  if used[g['axis']]>=2 or any(normal(x['advice'])==normal(g['advice']) for x in answers):continue
  used[g['axis']]+=1;answers.append(g)
  if len(answers)>=5:break
 return answers

def share(report,project,scope):
 return dict(schema=2,at=time.time(),scope=scope,project=project,profile=tags(report['profile']),seconds=report['diff']['V1']['final'][1],rules=report['rules'])
def publish(root,record):
 path=root/'final-cuts'/(record['scope']+'.json')
 save(path,record)
 groups=compile_rules(root)
 lines=['# 从终稿提炼的剪辑方法','','只作相似项目的参考。当前创作要求和人工锁定优先。','']
 for axis in AXES:
  rows=[r for r in groups if r['axis']==axis and r['level'] in ('稳定','复用')]
  if not rows:continue
  lines.extend(['## '+axis,''])
  for r in rows:
   label='、'.join(r['types']+r['style']+r['topics']) or '通用'
   lines.append(f"- {r['level']} · {label} · {r['when']}。{r['advice']}。{r['avoid']}（{r['support']} 个工程支持，{r['corrections']} 个工程纠正）")
  lines.append('')
 if len(lines)==4:lines.append('尚无经两个独立工程验证的方法，候选经验可通过检索查看。')
 save(root/'methods.md','\n'.join(lines)+'\n')
 save(root/'method-index.json',dict(schema=2,rules=groups))
 return groups

def main():
 parser=argparse.ArgumentParser(description='查询与 Premiere 共用的本地终稿经验')
 parser.add_argument('command',choices=('query','status'))
 parser.add_argument('--library',type=Path)
 parser.add_argument('--brief',type=Path,help='JSON 文件，包含 request、script、target 秒数')
 parser.add_argument('--request',default='')
 parser.add_argument('--seconds',type=float,default=0)
 args=parser.parse_args()
 try:root=args.library or default_library()
 except (OSError,ValueError,KeyError):
  print(json.dumps(dict(similarEdits=[],rules=0,notice='未绑定本机经验库，可直接按新片要求剪辑。'),ensure_ascii=False));return
 if args.command=='query':
  brief=read(args.brief) if args.brief else dict(request=args.request,target=args.seconds)
  result=dict(profile=classify(brief),similarEdits=rank(root,brief))
 else:
  rules=compile_rules(root)
  result=dict(library=str(root),sequences=len(list(records(root))),rules=len(rules),levels={k:sum(r['level']==k for r in rules) for k in ('候选','复用','稳定','观察','停用')})
 print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
 if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf8')
 main()
