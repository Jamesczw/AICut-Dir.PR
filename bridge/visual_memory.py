"""Local design metadata only. No network, model, or media scan in director path."""
import hashlib,json,re,os,threading
from pathlib import Path
import edit_recipe as er
from workflow import check
guard=threading.RLock()
def key(v):return hashlib.sha256(str(v).encode()).hexdigest()[:32]
def read(f,default):
 try:
  value=json.loads(f.read_text('utf-8-sig'))
  return value if isinstance(value,type(default)) else default
 except (ValueError,OSError):return default
def root(w):return er.library(w)/'visual-v1'
def project(w):return key(os.path.normcase(str(w.target[0])))
def selected(w):return read(root(w)/'projects'/(project(w)+'.json'),{}).get('brand','')
def profile(w):
 try:
  ident=selected(w)
  if ident and re.fullmatch('[a-f0-9]{32}',ident):
   b=read(root(w)/'profiles'/(ident+'.json'),{})
   if isinstance(b.get('name'),str) and key(b['name'])==ident and all(isinstance(b.get(k,''),str) for k in ['logo','font','guide']) and isinstance(b.get('colors'),list) and all(isinstance(c,str) and re.fullmatch('#[a-fA-F0-9]{6}',c) for c in b['colors']):return b
 except (AttributeError,TypeError,KeyError,OSError):pass
 return {}
def stats(w,b):
 if not b:return {}
 return read(root(w)/'taste'/(key(b['name'])+'.json'),{})
def manage(w,x):
 import contexts
 contexts.verify(w)
 with guard:
  folder=root(w)/'profiles';binding=root(w)/'projects'/(project(w)+'.json')
  if x.get('op')=='save':
   name=str(x.get('name','')).strip()
   if name:
    check(len(name)<=60,'品牌名称最多60字')
    ident=key(name)
    font=x.get('font','').strip()
    check(re.fullmatch(r'[\w .-]{0,55}',font),'请填写本机字体名称')
    colors=re.split(r'[,，\s]+',x.get('colors','').strip()) if x.get('colors','').strip() else []
    check(len(colors)<=3 and all(re.fullmatch('#[a-fA-F0-9]{6}',c) for c in colors),'依次填写强调、背景、文字色，如 #008866 #102338 #FFFFFF')
    path=x.get('logo','').strip().strip('"')
    if path:
     f=Path(path)
     check(re.match(r'^[A-Za-z]:[\\/]',path) and f.suffix.lower() in ['.png','.jpeg','.jpg','.webp'] and f.is_file() and f.stat().st_size<=20*1024*1024,'请选择本机 20 MB 以内的 PNG/JPG/WebP 标志图片')
     from PIL import Image
     with Image.open(f) as im:
      check(im.width*im.height<26000000,'品牌图片过大');im.verify()
    er.save_json(folder/(ident+'.json'),dict(name=name,font=font,colors=colors,logo=path,refs=str(x.get('refs',''))[:1500],guide=str(x.get('guide',''))[:500]))
    er.save_json(binding,dict(brand=ident))
   else:er.save_json(binding,dict(brand=''))
  b=profile(w)
  return dict(current=b,profiles=[v for f in folder.glob('*.json') if (v:=read(f,{})).get('name')],learned=len(stats(w,b)),index=len(INDEX))
def summary(w):
 b=profile(w)
 return {k:b[k] for k in ['colors','font','guide'] if b.get(k)}
INDEX=[v.split('/')[1:3] for v in read(Path(__file__).with_name('shot_index.json'),[]) if v.startswith('demos/') and '_legacy' not in v]
RULES=[
 ('片尾|定版|标志|logo','品牌定版','outro','留出标志安全区，缓停收束'),
 ('数字|增长|占比|数据|万家|%|\\d+万','数据动画','data','数字逐层递进，终值留读，禁止虚构数据'),
 ('人名|姓名|职务|标题|金句|字幕','文字动效','typography','分层排字，避开人物面部'),
 ('界面|屏幕|操作|教程|点击','界面演示','ui-entrance','分步揭示，突出操作焦点'),
 ('转场|穿梭|切换','转场','transition','匹配出入场方向，控制闪烁'),
 ('开场|片头|开篇','片头','opening','先建立主体轮廓再揭示全貌'),
 ('卡点|节拍|鼓点','节拍','rhythm','重音对齐关键动作，轻重交错'),
 ('产品|包装|商品|卖点','产品实拍＋标注','interaction','产品主体保真，局部高亮，不重绘包装'),
 ('科幻|概念|未来|虚拟|幻想','概念图候选','effects','多层景深，逆光勾边，保留文字负空间'),
 ('动画|图解|流程|关系','图形动画','effects','按因果分步展开，主次清楚')]
def classify(text):
 return next((v[1:] for v in RULES if re.search(v[0],text,re.I)),('实拍优先','camera','前中后景分层，沿运动方向留白'))
def route(r,kind):
 if kind=='skip':return '跳过'
 if kind=='dialogue':return '同期声实拍'
 return classify(r['picture']+' '+r.get('title','')+' '+r.get('effect',''))[0]
def design(w,text,title):
 try:return suggest(w,text,title)
 except (ValueError,AttributeError,KeyError,IndexError,TypeError,OSError):
  return dict(category='custom',recipe='自由设计',avoid=[],preferences=[])
def suggest(w,text,title):
 b=profile(w);lane='title' if title else 'art'
 method,cat,rule=classify(text)
 if title and cat!='data':cat='typography';rule='文字对比清晰，按语义分组，预留安全边距'
 recent=read(w.d/'visual-use.json',[])[-8:]
 used=[v['recipe'] for v in recent]
 choices=list(dict.fromkeys(n for c,n in INDEX if c==cat))
 prior=[a for group in stats(w,b).values() for a in group if a.get('lane')==lane and a.get('category')==cat]
 favored=[a['recipe'] for a in prior if a['kept']]
 removed=[a['recipe'] for a in prior if not a['kept']]
 hints=[word for pattern,word in [('标志|logo','logo'),('图表|趋势|增长','chart'),('时间|历程','timeline'),('对比|前后','before-after'),('聚光|灯光','spotlight'),('推近|冲击','zoom'),('光标|鼠标','cursor'),('扫描','scan'),('数字|仪表','gauge'),('卡片','card'),('模糊','blur'),('文字','type')] if re.search(pattern,text,re.I)]
 choices.sort(key=lambda n:(n in used,-sum(t in n for t in hints),removed.count(n)-favored.count(n),used.count(n)))
 guide='自然肤色，控制高光，构图有明确视觉中心'
 for pattern,g in [('国风|东方|敦煌','朱砂与孔雀青冷暖对照，金色逆光，构图留白'),('商业|品牌|高级','克制配色，软侧光突出材质，主体与文案分区'),('科技|未来','冷色深底，轮廓光与透视线引导焦点'),('温暖|情感','暖色漫射光，保留自然肤色，低对比背景')]:
  if re.search(pattern,text+' '+b.get('guide','')):guide=g;break
 recipe=next(iter(choices),cat)
 motion=next((m for pattern,m in [('slide|scroll|sweep|fly|travel|wipe','slide'),('zoom|impact|slam|snap|pop|punch','pop'),('rise|reveal|bloom|float','rise')] if re.search(pattern,recipe)),'rise')
 return dict(category=cat,recipe=recipe,entry=motion,rule=rule,light=guide,brand=summary(w),avoid=[v['kind'] for v in recent[-3:]],preferences=[{k:v[k] for k in ('kind','motion','accent','tempo')} for v in prior if v['kept']][-3:])
def record(w,file):
 try:
  p=read(file.parent/'recipe.json',{})
  if 'visual' not in p:return ''
  f=w.d/'visual-use.json'
  entry={k:p[k] for k in ('kind','motion','accent','tempo')}
  entry.update(recipe=p['visual']['recipe'],category=p['visual']['category'],brand=p.get('brandId',''),lane='title' if p['title'] else 'art',file=key(os.path.normcase(str(file))))
  er.save_json(f,([v for v in read(f,[]) if v['file']!=entry['file']]+[entry])[-256:])
  return ''
 except Exception:return ' · 动效已采用，使用记录未保存'
def correction(w,rows):
 import studio
 source=studio.read(w)
 retained={Path(r[6]) for r in rows if r[0].startswith('V') and r[6]}
 lessons=[]
 for c in source['shots']:
  u=source['library'].get(c.get('appliedKey') or c.get('pick'),{})
  if not u:continue
  if not any(Path(p) in retained for p in [u.get('path'),c.get('placed')] if p):continue
  method=c.get('revisionMethod')
  if u.get('repairOf'):
   note=u.get('requirements','').split('仅修改：')[-1]
   method=next((hint for token,hint in [('包装','保留商品原图与标识'),('人物','沿用该角色参考'),('动作','分解动作并保持方向'),('背景','保持场景布局'),('转场','优先自然衔接')] if token in note),'局部修复保留未改区域')
  if method:lessons.append([classify(c.get('desc',''))[0],method])
 if lessons:
  from edit_recipe import save_json
  f=root(w)/'corrections'/(selected(w) or project(w))
  old=read(f,{})
  old[w.scope]=lessons[-40:];save_json(f,dict(list(old.items())[-30:]))
def hints(w,c):
 try:
  data=read(root(w)/'corrections'/(selected(w) or project(w)),{})
  return list(dict.fromkeys(v for group in data.values() for label,v in group if label==classify(c.get('desc',''))[0]))[-4:]
 except Exception:return []
def learn(w,rows):
 try:correction(w,rows)
 except Exception:pass
 b=profile(w)
 if not b:return 0
 ident=key(b['name'])
 live={key(os.path.normcase(r[6])) for r in rows if r[0].startswith('V')}
 items=[dict(v,kept=v['file'] in live) for v in read(w.d/'visual-use.json',[]) if v['brand']==ident]
 if items:
  with guard:
   history=stats(w,b);history.pop(w.scope,None);history[w.scope]=items[-48:]
   er.save_json(root(w)/'taste'/(ident+'.json'),dict(list(history.items())[-30:]))
 return len(items)
