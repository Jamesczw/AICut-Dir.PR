"""Scoped shot candidates. Generation never dispatches a Premiere write."""
import hashlib,json,re,shutil,tempfile
from pathlib import Path
from PIL import Image,ImageOps
import astra,studio,sound,motion,contexts,direct,timeline
from clockrate import fps,rate,dims
from workflow import check

# Reserved interface only. No third party transport, key, or automatic fallback.
def professional_video(*,prompt,reference,frames,canvas):
 raise ValueError('专业视频模型接口已预留，尚未接入，不会发送素材。')

def v1_key(data):
 return hashlib.sha256(json.dumps([[*dims()],rate(),[r for r in data if r[0]=='V1']]).encode()).hexdigest()
def slot(s,i,data):
 shots=s['shots'];video=[r for r in data if r[0]=='V1']
 check(0<=i<len(shots),'请刷新分镜')
 if video and len(video)==len(shots):
  return timeline.match(s,video)[0][i]
 # Sparse V1 is safe only when its clip identities are explicit and unique.
 ids={int(c['id'][1:]):j for j,c in enumerate(shots) if re.fullmatch('S[0-9]+',c['id'])}
 cuts={};last=-1
 for r in video:
  m=re.match(r'^(S|AC\s+)(\d+)(?!\d)',r[3],re.I)
  check(m and r[5]=='online','当前 V1 段数和分镜数不同，请检查离线片段或按 S01、S02 标注镜号。')
  j=ids.get(int(m[2]),-1) if m[1].upper()=='S' else int(m[2])-1
  check(last<j<len(shots),'镜号重复、顺序变化或无法唯一定位，未覆盖 V1。')
  cuts[j]=direct.frames(r);last=j
 end=0
 for j,c in enumerate(shots):
  a=c.get('scriptFrame')
  a=end if a is None else int(a)
  a,b=cuts.get(j,(a,a+max(1,round(float(c['dur'])*fps()))))
  if j==i:break
  end=b
 check(0<=a<b and all((k==i or (k<i and v<=a) or (k>i and u>=b)) for k,(u,v) in cuts.items()),'分镜与 V1 已有片段重叠，未覆盖。请核对时长和剪点。')
 return a,b

def input_picture(s,c,x,tmp):
 key=x.get('source','')
 if key=='path':path=studio.localpath(x.get('path',''))
 else:
  check(key in c.get('options',[]) and key in s['library'],'参考图不属于这个镜头，请重新选择')
  path=Path(s['library'][key]['path'])
 check(path.is_file() and path.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.bmp') and path.stat().st_size<=64*1024**2,'请使用 64 MB 以内的本地静态图片')
 if key!='path':
  check(studio.media_key(path)==key,'参考图已更新，请重新检索')
 return prepare_image(path,tmp)
def prepare_image(path,tmp):
 res=tmp/'subject.png'
 with Image.open(path,formats=['JPEG','PNG','WEBP','BMP']) as im:
  check(im.width*im.height<=40000000 and not getattr(im,'is_animated',False),'请使用不超过 4000 万像素的静态参考图')
  im=ImageOps.exif_transpose(im)
  im.thumbnail((2560,2560),Image.Resampling.LANCZOS)
  im=im.convert('RGBA');im.info.clear();im.save(res)
 return res

def output(w,s,c,path,label,**meta):
 k=studio.add(w,s,path)
 s['library'][k].update(created=True,label=label+' · '+c['id'],**meta)
 c['options']=[k]+[v for v in c.get('options',[]) if v!=k]
 return k
def asset(w,ext):
 return studio.folder(w)/(studio.uid()+ext)
def verify_clip(w,p,n):
 # Count encoded frames, including fractional-rate sequences. Reject audio before a V1-only overwrite.
 r=sound.ff(w,'-loglevel','info','-i',p,'-map','0:v:0','-c','copy','-f','null','-')
 frames=re.findall(rb'frame=\s*(\d+)',r.stderr)
 check(not r.returncode and frames and int(frames[-1])==n and b'Audio:' not in r.stderr and abs(studio.length(w,p)*fps()-n)<.61,'画面帧数或音轨不符合当前序列，未写入')
def encode(w,src,n,mode='fit',alpha=False,still=False,loop=False):
 W,H=dims()
 check(W%2==0 and H%2==0 and W*H<=4096*4096 and 0<n<=fps()*300+1,'请使用偶数宽高、4K 以内画幅，单镜不超过 300 秒')
 movie=asset(w,'.mov' if alpha else '.mp4')
 base=f'setsar=1,fps={rate()}'
 cover=f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1'
 fit=f'scale={W}:{H}:force_original_aspect_ratio=decrease,setsar=1'
 if alpha:
  chain=f'{base},format=rgba,{fit},pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black@0,format=yuva444p10le'
 elif mode=='fit':
  chain=f'{base},split=2[back][front];[back]{cover},gblur=sigma={max(6,min(W,H)//28)},eq=brightness=-0.09[bg];[front]{fit}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,setsar=1'
 else:chain=f'{base},{cover}'
 opts=['-loop','1','-framerate',rate()] if still else []
 if not still and (loop or Path(src).suffix.lower()=='.gif'):opts=['-stream_loop','-1']
 if Path(src).suffix.lower()=='.gif':opts+=['-ignore_loop','1']
 codec=['-c:v','prores_ks','-profile:v','4','-pix_fmt','yuva444p10le'] if alpha else ['-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart']
 studio.encode(w,*opts,'-i',src,'-an','-filter_complex',chain,'-frames:v',n,*codec,'-threads','4',movie)
 verify_clip(w,movie,n);studio.generated(w,movie)
 return movie

def gif_video(w,path,n,mode):
 with Image.open(path,formats=['GIF']) as im:
  check(2<=im.n_frames<=240 and im.width*im.height*im.n_frames<=160000000,'本次没有收到合适的多帧 GIF，未自动重试')
  changes=set();transparent=False;cycle=0
  for j in range(im.n_frames):
   im.seek(j);frame=im.convert('RGBA')
   transparent|=frame.getchannel('A').getextrema()[0]==0
   changes.add(frame.resize((48,48)).tobytes())
   cycle+=im.info.get('duration',100)
  check(len(changes)>1 and cycle>0,'GIF 没有可见运动，未导入')
  stats=dict(sourceSize=f'{im.width}×{im.height}',cycle=round(cycle/1000,3),sourceFrames=im.n_frames)
 alpha=mode=='alpha' and transparent
 if mode=='alpha' and not alpha:
  mode='fit';stats['warning']='原 GIF 无透明通道，已保留为 MP4 候选。'
 movie=encode(w,path,n,mode,alpha)
 if alpha:
  mask=sound.ff(w,'-i',movie,'-vf','alphaextract,scale=160:-2','-frames:v',min(30,n),'-pix_fmt','gray','-f','rawvideo','-').stdout
  check(mask and min(mask)<120 and max(mask)>128,'透明通道检查失败，未导入')
  stats['previewPath']=str(encode(w,path,n,'fit'))
 return movie,stats


def scene(w,src,n,style,accent,speed):
 W,H=dims()
 check(style in ('gallery','portal','drift') and re.fullmatch(r'#[0-9a-fA-F]{6}',accent),'三维设计参数无效')
 p=dict(kind='photo3d',text='',sub='',motion='camera',tempo=.2,opaque=True,style=style,speed=speed,
        accent=accent,frames=n,width=W,height=H,fps=fps(),texture=str(src))
 with tempfile.TemporaryDirectory(prefix='aicut-3d-') as tmp:
  movie=motion.render(w,Path(tmp),p)[0]
  f=asset(w,'.mp4');shutil.copyfile(movie,f)
 verify_clip(w,f,n);studio.generated(w,f)
 return f

def guard(w,s,x):
 contexts.verify(w);w.active(x['version'])
 check(studio.read(w)['rev']==s['rev'],'分镜有更新，请重新加载。未写入时间轴。')
def create(w,s,x):
 check(x.get('confirm') is True and x.get('account')=='chatgpt','请先核对本次生成内容')
 i=int(x['index']);check(0<=i<len(s['shots']),'分镜不存在')
 c=s['shots'][i]
 check(x.get('shot')==c['id'],'目标分镜已切换')
 kind=x.get('kind');source=x.get('source','')
 if kind=='pro':return professional_video(prompt=x.get('prompt',''),reference=source,frames=None,canvas=dims())
 check(kind in ('gif','scene'),'请选择制作方式')
 prompt=x.get('prompt','').strip();check(0<len(prompt)<=2400,'请填写不超过 2400 字的创作要求')
 h,data=direct.current(w,allow_empty=True)
 W,H=dims()
 check(W%2==0 and H%2==0 and W*H<=4096*4096,'请使用宽高为偶数的 4K 以内画幅')
 mode=x.get('fit','fit')
 check(mode in ('fit','cover','alpha'),'画幅模式无效')
 if x.get('seconds') is None:
  try:a,b=slot(s,i,data);n=b-a
  except ValueError:n=round(c['dur']*fps())
 else:n=round(float(x['seconds'])*fps())
 check(2<=n<=fps()*30+1,'动画一次最多生成 30 秒，请调整候选时长')
 check(source or kind=='gif' or x.get('newStill') is True,'请先选择参考图或明确授权生成底图')
 check(not source or kind!='gif' or x.get('share') is True,'请确认将这张参考图发送给 GPT Image')
 with tempfile.TemporaryDirectory(prefix='aicut-subject-') as tmp:
  ref=input_picture(s,c,x,Path(tmp)) if source else None
  if kind=='gif':
   studio.progress='GPT Image 正在制作循环动画…'
   gif=astra.generate_gif(prompt+('，透明背景，主体外全部透明，不使用棋盘格。' if mode=='alpha' else ''),W,H,ref)
   guard(w,s,x);studio.progress='正在按当前帧率转换 GIF…'
   path,stats=gif_video(w,gif,n,mode)
   title='GIF 动画 · '+('透明 MOV' if path.suffix=='.mov' else 'MP4')
  else:
   style=x.get('style','auto')
   check(style in ('auto','gallery','portal','drift'),'不支持此三维样式')
   studio.progress='Astra 正在设计运镜、光色和速度…'
   a=astra.single('为图片设计一段三维运镜。style 只能选 gallery（画廊展台）、portal（穿越光环入画）、drift（全屏景深微距）。accent 用六位十六进制色号，带 #。speed 取 0.5 到 1.5。still 为一张静态商业摄影底图的中文提示词，保留用户主体与要求，不要擅自增加文字。',dict(brief=prompt,style=style,width=W,height=H),style='string',accent='string',speed='number',still='string')
   if style=='auto':style=a['style'] if a['style'] in ('gallery','portal','drift') else 'gallery'
   accent=a['accent'] if re.fullmatch('#[0-9A-Fa-f]{6}',a['accent']) else '#5be6cd'
   speed=max(.5,min(1.5,float(a['speed'])))
   guard(w,s,x)
   if ref is None:
    studio.progress='GPT Image 正在生成一张底图…'
    ref=prepare_image(astra.generate_image(prompt+'\n静帧构图建议：'+a['still'][:750],W,H),Path(tmp))
    guard(w,s,x)
    still=asset(w,'.png');shutil.copyfile(ref,still);studio.generated(w,still)
    output(w,s,c,still,'GPT Image 底图');studio.save(w,s)
   studio.progress='本机 Three.js 正在逐帧渲染…'
   path=scene(w,ref,n,style,accent,speed)
   stats=dict(style=style,accent=accent,speed=speed)
   title={'gallery':'三维展台','portal':'穿越光环','drift':'景深运镜'}[style]
  guard(w,s,x)
  output(w,s,c,path,title,frames=n,canvas=[W,H],rate=rate(),**stats)
  studio.save(w,s)
  return studio.view(w,s,stats.get('warning','')+c['id']+' 已加入动画候选。点击「采用」才会写入当前序列 V1。')

def adopt(w,s,x,lane='V1',expected=None):
 i=int(x['index']);check(0<=i<len(s['shots']),'请重新选择镜头')
 c=s['shots'][i];k=x['key']
 check(c['id']==x.get('shot') and k in c.get('options',[]),'候选与镜头不匹配')
 u=s['library'][k];src=Path(u['path'])
 check(u.get('created') and src.is_file() and studio.media_key(src)==k,'生成素材已移动或发生变化，请刷新')
 h,data=direct.current(w,allow_empty=True)
 if expected is not None:check(expected==timeline.signature(h,data),'序列已改变，请刷新')
 check(x.get('snapshot')==v1_key(data),'V1 或画幅已变化，请刷新候选后重新采用')
 check(int(h[7]) and (lane!='V1' or h[11]=='free'),'请先添加并解锁 V1')
 a,b=slot(s,i,data);n=b-a
 check(0<=a<b and n<=fps()*300+1,'镜头时间范围无效或超过五分钟')
 # Unique silent file keeps project-item in/out edits from spilling into adjacent cuts.
 studio.progress='正在检查 V1 落点和素材帧数…'
 if u.get('frames')==n and u.get('canvas')==list(dims()) and u.get('rate')==rate():
  clip=src
 else:
  alpha=src.suffix.lower()=='.mov'
  clip=encode(w,src,n,'cover',alpha,still=not u['seconds'],loop=bool(u['seconds']))
 label=c['id'] if re.fullmatch(r'S\d+',c['id']) else 'S%02d'%(i+1)
 placed=studio.folder(w)/(label+'_'+studio.uid()+clip.suffix)
 if clip==src:shutil.copyfile(clip,placed)
 else:clip.replace(placed)
 verify_clip(w,placed,n);studio.generated(w,placed)
 guard(w,s,x)
 msg=direct.put(w,h,[(lane,a,b,placed)],data)
 if lane!='V1':
  u['lastTrack']=lane;studio.save(w,s)
  return studio.view(w,s,msg+' · '+c['id']+' · '+lane+'，已保留 V1')
 studio.choose(s,c,k);c.update(start=a,end=b,dur=n/fps(),offset=0,appliedKey=k,placed=str(placed))
 s.update(sequence=h[5],sequenceProject=h[1])
 studio.save(w,s)
 return studio.view(w,s,msg+f' · {c["id"]} · V1 第 {a}–{b-1} 帧，已回读核对')

