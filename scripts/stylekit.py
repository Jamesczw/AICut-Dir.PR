"""Reference breakdown and original square cards. Requires imageio-ffmpeg, Pillow and NumPy."""
import argparse, csv, json, subprocess as sp
from pathlib import Path
import imageio_ffmpeg as ff
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
def run(*args):
 return sp.run([ff.get_ffmpeg_exe(),'-v','error','-nostdin',*map(str,args)],stdout=sp.PIPE,stderr=sp.PIPE,check=True).stdout
def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def scan(a):
 out=a.out
 frames=run('-t',a.limit,'-i',a.source,'-vf','fps=25,scale=96:54','-pix_fmt','gray','-f','rawvideo','-')
 x=np.frombuffer(frames,'u1').reshape(-1,54,96)
 n=len(x)
 if not n:raise ValueError('未检测到画面')
 scores=np.zeros(n)
 for j in range(1,n,256):
  scores[j:j+256]=np.abs(np.diff(x[j-1:j+256].astype('i2'),axis=0)).mean((1,2))
 cuts=[0]
 for i in np.flatnonzero(scores>=a.threshold):
  if i-cuts[-1]>=7 and n-i>=6 and scores[i]>=max(scores[max(0,i-4):i+5]):cuts.append(int(i))
 cuts.append(n)
 try:audio=run('-t',a.limit,'-i',a.source,'-map','0:a:0?','-vn','-ac','1','-ar','8000','-f','f32le','-') if a.audio else b''
 except sp.CalledProcessError as e:
  if b"does not contain any stream" not in (e.stderr or b""):raise
  audio=b""
 hits=[]
 if len(audio)>=1280:
  y=np.frombuffer(audio,'<f4');y=y[:len(y)//320*320].reshape(-1,320)
  env=np.log(np.sqrt((y*y).mean(1))+.002);rise=np.diff(env,prepend=env[0])
  for i in np.flatnonzero(rise>max(.46,np.percentile(rise,94))):
   if (not hits or i-hits[-1]>5) and rise[i]>=max(rise[max(0,i-3):i+4]):hits.append(int(i))
 mids=[(i+j)//2 for i,j in zip(cuts,cuts[1:])]
 for offset in range(0,len(mids),20):
  group=mids[offset:offset+20];sel='+'.join('eq(n\\,'+str(m)+')' for m in group)
  raw=run('-t',a.limit,'-i',a.source,'-vf','fps=25,select='+sel+',scale=234:300:force_original_aspect_ratio=decrease,pad=234:300:(ow-iw)/2:(oh-ih)/2','-fps_mode','vfr','-pix_fmt','rgb24','-f','rawvideo','-')
  sheet=Image.new('RGB',(1000,344*((len(group)+3)//4)),'#121922');draw=ImageDraw.Draw(sheet)
  for k,m in enumerate(group):
   z=k+offset;l=k%4*250+8;t=k//4*344+6;size=234*300*3
   sheet.paste(Image.frombytes('RGB',(234,300),raw[k*size:(k+1)*size]),(l,t))
   draw.text((l,t+306),f'R{z+1:03}   {cuts[z]/25:.2f} - {cuts[z+1]/25:.2f}s',fill='#81e6ce',font=ImageFont.truetype(a.font,16))
  sheet.save(out/f'关键帧_{offset//20+1:02}.jpg',quality=92)
 with (out/'拉片.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('参考镜号 入秒 出秒 时长 差分值 近邻声音起点秒 叙事功能 运镜 转场 花字 替换素材 审核'.split())
  for k,(i,j) in enumerate(zip(cuts,cuts[1:])):
   h=min(hits,key=lambda h:abs(h-i),default=-100)
   w.writerow([f'R{k+1:03}',i/25,j/25,(j-i)/25,round(scores[i],2),h/25 if abs(h-i)<=4 else '','','','','','','待核'])
 save(out/'节奏.json',dict(fps=25,frames=n,cutFrames=cuts,weights=[round(float(d/n),7) for d in np.diff(cuts)],medianSeconds=float(np.median(np.diff(cuts))/25),audioOnsets=hits,verified=False))
def adapt(a):
 with a.source.open(encoding='utf-8-sig') as f:r=list(csv.DictReader(f))
 weights=np.array([float(x['出秒'])-float(x['入秒']) for x in r])
 if not len(r) or min(weights)<=0 or a.duration<=0:raise ValueError('检查拉片表和目标时长')
 ticks=np.rint(np.r_[0,np.cumsum(weights)]/sum(weights)*round(a.duration*25)).astype(int)
 with (a.out/'重排草案.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['镜号','起始帧','结束帧','功能','替换素材','建议'])
  for row,i,j in zip(r,ticks,ticks[1:]):w.writerow([row['参考镜号'],i,j,row['叙事功能'],row['替换素材'],'建议合并' if j-i<10 else '按台词复核'])
def card(a):
 c=json.loads(a.source.read_text(encoding='utf-8-sig'));N=round(c.get('seconds',3)*25)
 if not 12<=N<=750:raise ValueError('卡片时长无效')
 ink=c.get('accent','#ffc56b');im=Image.new('RGB',(1080,1080),'#102333')
 d=ImageDraw.Draw(im)
 def label(x,y,t,sz,col,limit=920):
  while sz>=24:
   font=ImageFont.truetype(a.font,sz)
   if d.textlength(t,font=font)<=limit:break
   sz-=2
  else:raise ValueError('文字过长，请分卡')
  d.text((x,y),t,font=font,fill=col,anchor='lm')
 d.rounded_rectangle((68,72,82,122),7,fill=ink)
 label(108,95,c['tag'],35,ink)
 if c.get('image'):
  img=ImageOps.fit(Image.open(a.source.parent/c['image']).convert('RGB'),(940,396))
  im.paste(img,(70,166))
 else:
  for j in range(11):d.arc((420+j*28,160,1020+j*28,570),90,270,fill='#295466',width=5)
 label(68,660,c['title'],97,'white')
 label(68,830,c['focus'],148,ink)
 d.line((70,955,1010,955),fill='#57727d',width=2)
 label(70,1006,c['footer'],32,'#cfdee6')
 im.save(a.out/'方卡.png')
 run('-n','-loop','1','-framerate',25,'-i',a.out/'方卡.png','-vf',f'fade=in:n=6,fade=out:s={N-6}:n=6','-frames:v',N,'-c:v','libx264','-pix_fmt','yuv420p',a.out/'方卡.mp4')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['scan','adapt','card']);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
 p.add_argument('--limit',type=float,default=300);p.add_argument('--threshold',type=float,default=29);p.add_argument('--audio',action='store_true');p.add_argument('--duration',type=float,default=0);p.add_argument('--font',default='C:/Windows/Fonts/msyhbd.ttc')
 a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);globals()[a.mode](a)
