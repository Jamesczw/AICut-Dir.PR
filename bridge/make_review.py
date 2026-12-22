"""Produce a compatible local review timeline from 25 fps tracks. Accept a project-local ffmpeg executable."""
import sys,base64,json,subprocess,html,re
from pathlib import Path
d=Path(sys.argv[1])
m=json.loads((d/'tracks.json').read_text(encoding='utf-8-sig'))
r=Path(m['review']);v=r/'review.mp4'
if m['fps']!=25 or not v.is_file():raise ValueError('25 fps review.mp4 required')
if (r/'时间轴.html').exists():raise FileExistsError('Choose a fresh draft review directory')
def group(g):
 return [dict(id=name.split()[0],start=a/25,end=b/25,file=Path(f).name,path=f,left=0,right=(b-a)/25,name=name) for name,a,b,f in g]
clips=group(m['video'][0])
for c in clips:
 raw=subprocess.check_output([sys.argv[2],'-loglevel','error','-ss',str((c['start']+c['end'])/2),'-i',str(v),'-frames:v','1','-vf','scale=140:-2','-f','image2pipe','-vcodec','mjpeg','-'])
 c['img']='data:image/jpeg;base64,'+base64.b64encode(raw).decode()
a=m['audio']+[[],[],[]]
subs=[]
if (d/'字幕.srt').exists():
 def sec(t):
  h,m,s=map(float,t.replace(',','.').split(':'));return h*3600+m*60+s
 for part in re.split(r'\n\s*\n',(d/'字幕.srt').read_text(encoding='utf-8-sig').strip()):
  _,times,*text=part.splitlines();start,end=map(sec,times.split(' --> '))
  subs.append(dict(name=' '.join(text),file='字幕.srt',start=start,end=end))
data=dict(clips=clips,effects=group(sum(m['video'][1:],[])),audio=group(a[0]),sfx=group(a[1]),music=group(a[2]),wave=[],subs=subs,lines={})
n=m['frames']
h=Path(__file__).with_name('template.html').read_text(encoding='utf8').replace('@@D@@',str(n/25)).replace('@@TOTAL@@','%02d:%02d:%02d'%(n//1500,n//25%60,n%25)).replace('@@TITLE@@',html.escape(m['name'])).replace('@@DATA@@',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
(r/'时间轴.html').write_text(h,encoding='utf8')
