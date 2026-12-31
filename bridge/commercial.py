"""Editable campaign drafts. No remote fetch, render or Premiere write."""
import re,uuid,base64,io,zipfile,math
from workflow import check
from project_chat import save
FORMATS={
 'SaaS 演示片':('SaaS|软件演示|界面演示','使用障碍|入口|操作|反馈|效率收益'),
 '展会招商片':('展会|招商|博览会|参展','行业趋势|规模|看点|商机|报名'),
 '年度总结片':('年报|年度|年终|回顾片','回顾|节点|数据|成果|展望'),
 '观点表达片':('观点|评论片','论点|反差|论据|结论'),
 '科技概念片':('科技概念|原理演示|原理解析','概念|机制|应用|未来'),
 '品牌发布片':('品牌发布|品牌焕新|品牌升级','情绪|悬念|揭晓|价值'),
 '企业宣传片':('企业宣传|企业形象|公司介绍','理念|实力|业务|客户价值|愿景'),
 '产品发布片':('产品发布|产品推广|产品演示|新品|商品宣传','痛点|转折|产品揭晓|功能实证|行动号召')}
FORMATS.update({'连续揭晓发布片':('连续揭晓发布片','悬念|产品揭晓|功能实证|成果|行动号召'),'操作实证短片':('操作实证短片','使用障碍|操作|反馈|数据|行动号召'),'工艺品牌短片':('工艺品牌短片','轮廓|入墨|工艺|揭晓|落款')})
import art
MOTION=art.UI+['产品发布演示','UI 操作演示','商业卡片展示','电影化产品运镜','极简科技发布','SVG 原理演绎','数据叙事动画','品牌揭晓','无缝循环动画','三维产品分解']
TYPE=art.TYPE+['极简发布会排版','高张力动态文字','关键词重构','逐字弹簧动画','遮罩文字揭示','数字冲击','情绪化文字演绎']
MOTION+=['形态接力','局部聚焦演示','声音脉冲','墨线入画','标志呼吸']
TYPE+=['逐词重音','行间接力']
def match(text):
 return next((name for name,(pat,_) in FORMATS.items() if re.search(pat,text,re.I)),None)
def recipe(text):
 key=match(text)
 if key:return key+' · '+FORMATS[key][1].replace('|',' → ')+'。优先原脚本、证据与原声，缺阶段可略，不虚构。'
 return ''
def pulse_asset(w,x,seconds):
 """Bounded, local-only energy analysis, never embeds a path or audio."""
 import sound,numpy as np
 opts=x.get('pulse')
 check(isinstance(opts,dict),'先选择一条本工程音频')
 _,bank=sound.get(w)
 i=opts.get('index');start=opts.get('start')
 check(opts.get('rev')==bank['rev'] and type(i) is int and 0<=i<len(bank['items']),'音频候选发生变化，请重新读取')
 check(type(start) in (float,int) and math.isfinite(start) and 0<=start<=86400,'请检查音频起点')
 f=__import__('pathlib').Path(bank['items'][i]['path'])
 check(f.is_file() and sound.EXT.get(f.suffix.lower(),'').startswith('audio/'),'本地音频不可用，请重新选择')
 result=sound.ff(w,'-ss',str(start),'-i',f,'-vn','-t',str(seconds),'-ac',1,'-ar',8000,'-f','f32le','pipe:1')
 check(result.returncode==0 and len(result.stdout)>=160*4,'所选起点没有可用声音')
 y=np.frombuffer(result.stdout,dtype='<f4')
 count=math.ceil(seconds*50)
 y=np.pad(y[:count*160],(0,max(0,count*160-len(y))))
 levels=np.sqrt(np.mean(y.reshape(-1,160)**2,axis=1))
 peak=float(np.percentile(levels,97))
 if peak<1e-6:peak=float(levels.max())
 check(math.isfinite(peak) and peak>1e-6,'选段接近静音，请更换音频或起点')
 return dict(envelope=np.clip(np.sqrt(levels/peak)*255,0,255).astype(int).tolist())

def configure(w,x,p):
 import editable
 name=x['cine']
 check(name in MOTION+TYPE,'无效方案')
 text=str(x.get('text') or '').strip()
 check(len(text)<= (200 if name in TYPE else 160),'请精简文案')
 if name in TYPE:check(text and .1<=p['时长秒']<=5,'花字需填写文案且不超过 5 秒')
 if name in ('数字冲击','数据叙事动画'):check(re.search(r'\d',text),'请输入带数字的原始数据')
 if name=='声音脉冲':
  check(.1<=p['时长秒']<=15,'声音动画最长 15 秒')
  envelope=pulse_asset(w,x,p['时长秒'])
 a=editable.cinema_params(w,dict(x,_commercial=True,text=text[:160]),p)
 if name=='声音脉冲':a=envelope
 if name=='局部聚焦演示' and x.get('focus') is not None:
  xy=x['focus']
  check(isinstance(xy,list) and len(xy)==2 and all(type(v) is int and 5<=v<=95 for v in xy),'聚焦点应在 5% 至 95%')
  p.update(锚点X=xy[0],锚点Y=xy[1])
 text=text or p.get('主文案','')
 if not text and not a:text='主标题'
 if name in art.UI+art.TYPE:check(len(re.split(r'[|｜\n]',text))<=6,'交互场景最多六条信息，请拆分')
 if not text and name in ('SVG 原理演绎','商业卡片展示'):text='产品'
 p.update(镜头=name,主文案=text,透明通道=name in TYPE or not x.get('opaque'),品牌署名='',关键词='',循环=name=='无缝循环动画')
 art.defaults(p,name,w)
 if name=='关键词重构':p['关键词']=re.split(r'[，。！？\s]+',text.strip('，。！？ '))[-1][-5:]
 return a

def sheet(x):
 import csv
 if x.get('excel'):
  raw=base64.b64decode(x['excel'],validate=True)
  check(len(raw)<=1048576,'表格限 1 MB')
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   check(len(z.infolist())<500 and sum(i.file_size for i in z.infolist())<16000000,'请使用仅包含数据的小表格')
  try:import openpyxl
  except ImportError:raise ValueError('本机未配置 Excel 读取模块，请直接粘贴表格')
  book=openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
  try:
   ws=book.worksheets[0]
   check((ws.max_column or 0)<=32 and (ws.max_row or 0)<=101,'最多 100 条数据，32 列')
   def val(c):
    v=c.value
    if v is None:return ''
    if isinstance(v,(float,int)) and '%' in (c.number_format or ''):return format(v*100,'.12g')+'%'
    return str(v).strip()
   rows=[[val(c) for c in row] for row in ws.iter_rows(max_row=102,max_col=32)]
  finally:book.close()
 else:
  rows=list(csv.reader(io.StringIO(str(x.get('table',''))),delimiter='\t'))
 check(rows and len(rows)<=102,'请粘贴表头和数据，最多 100 行数据')
 header=[k.strip() for k in rows[0]]
 check('主文案' in header and len(set(filter(None,header)))==len(list(filter(None,header))),'需要主文案列，表头不可重复')
 check(not any(any(v.strip() for v in r) for r in rows[101:]),'最多 100 条数据')
 return [(i,{k:v.strip() for k,v in zip(header,r) if k and v.strip()}) for i,r in enumerate(rows[1:101],2) if any(v.strip() for v in r)]

def campaign(w,x):
 import editable as e,visual_memory
 rows=sheet(x) if x.get('excel') or x.get('table') else [(1,dict(主文案=x.get('text',''),副标题=x.get('sub',''),内容=x.get('body',''),时长秒=x.get('seconds',20)))]
 check(rows,'没有可用数据行')
 brand=visual_memory.summary(w)
 images={}
 if x.get('images'):
  import motion
  check(len(rows)==1 and len(x['images'])<=5,'每幕最多一张图片，批量创建不传图')
  for i,key in enumerate(x['images']):
   if not key:continue
   pixels=motion.fetch(w,key,True)[1]
   images[str(i+1)]='data:image/png;base64,'+base64.b64encode(pixels).decode()
 out=[];errors=[]
 for i,row in rows:
  try:
   name=row.get('类型') or x.get('format')
   check(name in FORMATS,'请选择现有商业片结构')
   title=row.get('主文案','').strip();check(0<len(title)<=100,'请填写 1–100 字主文案')
   seconds=float(row.get('时长秒',x.get('seconds',20)))
   check(math.isfinite(seconds) and 1<=seconds<=3600,'时长须为 1–3600 秒')
   p=dict(镜头=name,主文案=title,副标题=row.get('副标题',''),时长秒=seconds,透明通道=False,品牌署名=row.get('品牌',''),循环=False)
   stages=FORMATS[name][1].split('|')
   body=[z.strip() for z in re.split(r'[\n|｜]',row.get('内容',''))]
   timing=row.get('分幕权重') or x.get('weights','')
   weights=[float(z) for z in re.split(r'[,，|｜\s]+',timing.strip())] if timing.strip() else [1]*len(stages)
   check(len(weights)==len(stages) and all(math.isfinite(v) and .01<=v<=3600 for v in weights),'请按幕数输入正数权重')
   check(len(body)<=len(stages),'内容段数超过结构，请合并或改用对应列')
   for j,label in enumerate(stages):
    v=row.get(label) or (body[j] if j<len(body) else '')
    check(len(v)<=120,'每幕最多 120 字')
    p[str(j+1)+'·'+label]=v
    p['权重'+str(j+1)]=weights[j]
   if brand.get('font'):p['字体']=brand['font']
   for j,k in enumerate(('强调色','背景色','文字色')):
    colors=brand.get('colors') or []
    v=row.get(k) or (colors[j] if j<len(colors) else '')
    if v:
     check(re.fullmatch('#[0-9A-Fa-f]{6}',v),'颜色格式应为 #112233')
     p[k]=v
   art.defaults(p,name,w)
   path=e.create(w.scope,p,*e.dims(),e.fps(),images)
   save(path/'source-row.json',dict(row=i,fields={k:v for k,v in row.items() if k in [*stages,'主文案','内容','副标题','时长秒','分幕权重','类型','品牌','强调色','文字色','背景色']}))
   out.append(path)
  except (ValueError,TypeError,OSError) as exc:errors.append(f'第 {i} 行：'+('请检查时长与分幕权重的数字格式' if 'convert string to float' in str(exc) else str(exc)))
 check(out,'；'.join(errors[:5]) or '无有效内容')
 return out,errors

def library(w,x):
 import editable as e
 root=e.HOME/'campaign-templates'
 check(root.resolve()==root,'模板库路径异常')
 op=x['op'];ident=x.get('template','')
 if op=='templates':
  items=[]
  for f in sorted(root.glob('*.json'),key=lambda f:f.stat().st_mtime,reverse=True):
   if f.is_symlink() or not re.fullmatch('[0-9a-f]{32}',f.stem):continue
   try:
    v=e.read(f)
    if bool(v.get('archived'))==bool(x.get('archived')):items.append(dict(id=f.stem,name=v['name'],kind=v['kind']))
   except (ValueError,KeyError,OSError):continue
  return dict(items=items)
 if op=='storeTemplate':
  p=e.folder(w.scope,x.get('key',''));e.sync(p)
  name=str(x.get('name','')).strip()
  check(0<len(name)<=60,'请输入模板名称')
  check((p/'commercial.json').exists(),'请选择由新版商业片或新增动效方案创建的源工程')
  meta=e.read(p/'commercial.json')
  root.mkdir(exist_ok=True)
  ident=uuid.uuid4().hex
  save(root/(ident+'.json'),dict(meta,name=name,params=e.read(p/'params.json')))
  return dict(id=ident)
 check(re.fullmatch('[0-9a-f]{32}',ident),'请选择模板')
 f=root/(ident+'.json')
 check(f.resolve()==f and f.is_file(),'模板不存在')
 v=e.read(f)
 if op=='restoreTemplate':
  v['archived']=False;save(f,v);return dict(ok=True)
 check(not v.get('archived'),'模板已归档')
 if op=='archiveTemplate':
  v['archived']=True;save(f,v);return dict(ok=True)
 check(op=='reuseTemplate' and v['kind'] in [*FORMATS,*MOTION,*TYPE],'模板不兼容')
 return e.create(w.scope,dict(v['params'],镜头=v['kind']),*e.dims(),e.fps(),v['asset'])
