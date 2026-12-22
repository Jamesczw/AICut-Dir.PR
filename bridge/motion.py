from clockrate import fps,samples,dims,rate
"""Local reference sheets and transparent HyperFrames overlays."""
import json,os,io,uuid,subprocess as sp,re,urllib.parse,tempfile,time,threading
from pathlib import Path
from PIL import Image
import astra,direct,sound,studio
from workflow import check
lock=threading.Lock()
refs={};jobs={}
def thumb(w,f,second=0):
 r=sound.ff(w,'-ss',second,'-i',f,'-frames:v',1,'-vf','scale=400:400:force_original_aspect_ratio=decrease','-c:v','png','-f','image2pipe','-')
 check(r.returncode==0 and r.stdout,'读取参考效果失败，请换用 JPG、PNG 或 MP4')
 return Image.open(io.BytesIO(r.stdout)).convert('RGB')
def upload(w,h,n):
 check(0<n<=512*1024**2,'参考文件限制 512 MB，请先截取短片')
 ext=Path(urllib.parse.unquote(h.headers.get('X-Name',''))).suffix.lower()
 check(ext in studio.MEDIA,'请选择图片或视频')
 with tempfile.TemporaryDirectory() as tmp:
  f=Path(tmp)/('ref'+ext)
  with f.open('xb') as out:
   while n:
    data=h.rfile.read(min(n,1024**2));check(data,'上传中断');out.write(data);n-=len(data)
  d=studio.length(w,f)
  if not d:sheet=thumb(w,f)
  else:
   sheet=Image.new('RGB',(800,800),'#20232a')
   for i,t in enumerate([.08,.33,.6,.86]):
    img=thumb(w,f,d*t);sheet.paste(img,((i%2)*400+(400-img.width)//2,(i//2)*400+(400-img.height)//2))
  key=uuid.uuid4().hex
  while len(refs)>=12:refs.pop(next(iter(refs)))
  refs[key]=(w.target,sheet)
  return dict(key=key)
def design(w,x,row,a,n,ref=None):
 text=x['copy'].strip();style=x.get('style','').strip();sub=x.get('sub','').strip()
 check((text or x['kind']=='warp') and len(text)<=48 and len(sub)<=32 and len(style)<=600,'主文案 1–48 字，副标题最多 32 字，风格最多 600 字')
 task='为目标视频设计中文透明叠加动画。'+('图为参考效果，视频按左上、右上、左下、右下顺序采样。分析配色、画面位置和运动趋势。' if ref else '图为目标镜头，避开主体并保证与背景对比。')
 task+='按用户要求选 kind=kinetic逐字、counter数字增长、card章节卡、lower人物条、title重点标题、gather粒子聚字、disperse粒子消散、warp星空穿梭；motion=pop/slide/rise/static；accent与ink为醒目强调色和文字色，格式#RRGGBB；y为中心距顶部比例0.17至0.82；tempo为入场时长占比0.1到0.35；sparks是否需要装饰粒子。不要增加文案。'
 with tempfile.TemporaryDirectory() as tmp:
  img=Path(tmp)/'style.jpg'
  target=thumb(w,row[6],direct.source_in(w,row)+(a-direct.frames(row)[0])/fps())
  target.save(img,quality=90)
  images=[img]
  if ref:
   ref_img=Path(tmp)/'reference.jpg';ref.save(ref_img,quality=90);images.append(ref_img)
   task+='第一张是目标画面，第二张才是风格参考。以目标画面主体避让和对比度为先。'
  script=studio.read(w)
  shot=next((astra.brief(c) for c in script['shots'] if c.get('start',-1)<=a<c.get('end',-1)),{})
  p=astra.decide(task,[dict(canvas=dims(),text=text,sub=sub,style=style,type=x['kind'],seconds=n/fps(),shot=shot)],dict(kind='string',motion='string',accent='string',ink='string',y='number',tempo='number',sparks='boolean'),images)[0]
 kind=x['kind'] if x['kind']!='auto' else p['kind']
 check(kind in ('kinetic','counter','card','lower','title','gather','disperse','warp') and p['motion'] in ('pop','slide','rise','static'),'模型返回的动画类型不支持，请重试')
 if kind in ('gather','disperse'):check(len(text)<=20 and not sub,'粒子文字最多20字，不带副标题')
 if kind=='counter':check(re.search('[0-9]',text),'数字增长请在主文案中输入数字')
 for k in ['accent','ink']:check(re.fullmatch('#[0-9a-fA-F]{6}',p[k]),'配色格式错误，请重试')
 p.update(title=bool(x.get('title')),fps=fps(),width=dims()[0],height=dims()[1],kind=kind,text=text,sub=sub,frames=n,y=min(.82,max(.17,p['y'])),tempo=min(.35,max(.1,p['tempo'])))
 return p
def full_card(w,text,accent,push,n):
 d=w.d/'motion'/uuid.uuid4().hex;d.mkdir(parents=True)
 p=dict(kind='card',text=text,accent=accent,ink='#ffffff',sub='',motion='static',tempo=.2,sparks=False,y=.5,frames=n,opaque=True,push=push,width=dims()[0],height=dims()[1],fps=fps())
 return render(w,d,p)[0]
def render(w,d,p):
 base=w.tools/'motion'
 node=Path((base/'node-path.txt').read_text(encoding='utf-8-sig').strip())
 if not node.is_file():node=Path(os.sys.executable).parents[1]/'node/bin/node.exe'
 edge=next((Path(os.environ[k])/'Microsoft/Edge/Application/msedge.exe' for k in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA') if k in os.environ and (Path(os.environ[k])/'Microsoft/Edge/Application/msedge.exe').is_file()),None)
 check(edge and node.is_file() and node.name=='node.exe','未找到 Edge 或 Node 运行环境')
 opaque=p.get('opaque',False)
 ff=sound.executable(w);movie=d/('card.mp4' if opaque else 'overlay.mov');preview=d/'preview.mp4'
 codec=['-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p'] if opaque else ['-c:v','prores_ks','-profile:v','4','-pix_fmt','yuva444p10le']
 recipe=d/'recipe.json';recipe.write_text(json.dumps(dict(p,edge=str(edge)),ensure_ascii=False),encoding='utf8')
 with tempfile.TemporaryFile() as log:
  with sp.Popen([node,Path(__file__).with_name('motion.cjs').resolve(),recipe],cwd=base,stdout=sp.PIPE,stderr=log,creationflags=sp.CREATE_NO_WINDOW) as proc:
   try:
    r=sp.run([ff,'-nostdin','-loglevel','error','-f','image2pipe','-framerate',rate(),'-vcodec','png','-i','pipe:0','-an',*codec,'-threads','4',movie],stdin=proc.stdout,capture_output=True,timeout=300,creationflags=sp.CREATE_NO_WINDOW)
    proc.stdout.close();proc.wait(timeout=12)
   finally:
    if proc.poll() is None:proc.kill()
   log.seek(0);error=log.read().decode('utf8','replace')
   check(not proc.returncode and not r.returncode,'动画渲染失败 '+(error or r.stderr.decode('utf8','replace'))[-280:])
 check(abs(studio.length(w,movie)*fps()-p['frames'])<.6,'动画帧数异常')
 if opaque:return movie,movie
 mask=sound.ff(w,'-ss',p['frames']//2/fps(),'-i',movie,'-vf','alphaextract,scale=320:-2','-frames:v',1,'-pix_fmt','gray','-f','rawvideo','-').stdout
 check(mask and min(mask)<35 and max(mask)>(15 if p['kind'] in ('warp','gather','disperse') else 150),'透明通道或文字检查未通过')
 studio.encode(w,'-i',movie,'-filter_complex',f'color=c=0x222934:s={dims()[0]}x{dims()[1]}:r={rate()}[bg];[bg][0:v]overlay=shortest=1,scale=432:-2','-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-movflags','+faststart',preview)
 return movie,preview
def execute(w,x):
 w.active(x['version']);h,data=direct.current(w)
 if x.get('op')=='apply':
  k=x['key'];job=jobs.get(k);check(job,'预览已失效或已应用，请重新生成')
  seq,a,b,src,file,version=job
  check(seq==w.target and version==x['version'],'序列或版本已改变，请重新预览')
  check(any(r[0]=='V1' and r[1:7]==src for r in data),'原镜头发生变化，请重新预览')
  if any(r[0].startswith('V') and direct.frames(r)==(a,b) and r[5]=='online' and Path(r[6])==Path(file) for r in data):
   jobs.pop(k,None);return dict(message='该预览已在目标位置，已跳过重复写入')
  lane=next(('V'+str(i) for i in range(2,min(9,int(h[7]))+1) if not any(r[0]=='V'+str(i) and direct.frames(r)[0]<b and direct.frames(r)[1]>a for r in data)),None)
  check(lane,'没有空闲的视频轨，请在上方添加空轨')
  msg=direct.put(w,h,[(lane,a,b,file)],data);jobs.pop(k,None)
  return dict(message=msg+' · '+lane+' · 透明 MOV')
 check(x.get('op')=='render','无效操作')
 a=round(float(h[3])*fps());row=next((r for r in data if r[0]=='V1' and direct.frames(r)[0]<=a<direct.frames(r)[1]),None)
 check(row,'请把播放头放在 V1 的目标镜头上')
 n=int(x['frames']);check(5<=n<=(int(fps()*(5 if x.get('title') else 15))),'动画 5 帧到 15 秒，花字最长 5 秒')
 check(a+n<=max(direct.frames(r)[1] for r in data if r[0]=='V1'),'超出全片末尾，请提前播放头或缩短时长')
 owner,ref=refs.get(x.get('ref'),(None,None));check(not x.get('ref') or (owner==w.target and ref),'参考效果已失效，请重新选择')
 p=design(w,x,row,a,n,ref);key=uuid.uuid4().hex
 d=w.d/'motion'/key;d.mkdir(parents=True)
 movie,clip=render(w,d,p)
 jobs[key]=(w.target,a,a+n,row[1:7],movie,x['version'])
 return dict(key=key,url=w.register(clip)['url'],frame=a,sequence=h[2],kind=p['kind'],color=p['accent'])
