"""Offline helpers for the currently open production draft."""
import sys, shutil, json, subprocess, os, argparse, math, tempfile
from pathlib import Path
from director import table, require

def encoder():
    exe=os.getenv('AI_CUT_FFMPEG') or shutil.which('ffmpeg')
    if exe: return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()
def run(*args,cwd=None):
    subprocess.run([encoder(),'-hide_banner','-loglevel','error','-nostdin','-n',*map(str,args)],check=True,cwd=cwd)
def stamp(t):
    h,m=divmod(round(float(t)*1000),3600000)
    m,s=divmod(m,60000)
    return f'{h:02}:{m:02}:{s//1000:02},{s%1000:03}'
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path)
    ap.add_argument('job',choices=['frames','rough','srt'])
    ap.add_argument('--source',type=Path)
    ap.add_argument('--times',type=float,nargs='+')
    ap.add_argument('--voice',type=Path)
    ap.add_argument('--vertical',action='store_true')
    a=ap.parse_args()
    root=a.project.resolve()
    s=json.loads((root/'director.json').read_text(encoding='utf8'))
    require(s['state']=='draft' and s['stage']==dict(frames=3,rough=5,srt=8)[a.job],'当前阶段不可执行该任务')
    d=root/s['version']
    if a.job=='frames':
        require(a.source and a.source.is_file() and a.times,'指定本地媒体及秒数')
        import hashlib
        name=a.source.stem+'-'+hashlib.sha256(str(a.source.resolve()).encode()).hexdigest()[:8]
        for t in a.times:
            require(t>=0 and math.isfinite(t),'无效时间')
            dest=d/f'{name}-{t:.3f}.jpg'
            run('-ss',t,'-i',a.source.resolve(),'-frames:v','1','-vf','scale=640:-2',dest)
            require(dest.is_file(),'该时间未取到帧')
            print(dest)
        return
    rows=table(d/'清单.csv')
    if a.job=='rough': rows=[r for r in rows if r['轨道']=='V1']
    require(rows,'没有可用行')
    prev=0
    out=[]
    for i,r in enumerate(rows,1):
        start,end=float(r['开始秒']),float(r['结束秒'])
        require(math.isfinite(end) and prev<=start<end,'时间重叠或无效')
        if a.job=='srt':
            require(r['字幕'].strip() and round(start*1000)<round(end*1000),'空字幕或持续时间太短')
            out.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{r['字幕'].strip()}\n\n")
        else:
            path=Path(r['文件'])
            left,right=float(r['源入秒']),float(r['源出秒'])
            require(path.is_absolute() and path.is_file() and 0<=left<right and abs(start-prev)<.001 and abs(right-left-end+start)<.001,'V1 需要连续、等速的本地视频绝对路径和时间')
            out.append((path,left,right-left))
        prev=end
    if a.job=='srt':
        with (d/'字幕.srt').open('x',encoding='utf-8-sig') as f: f.writelines(out)
        return
    require(a.voice and a.voice.is_file(),'指定已通过的整段旁白')
    w,h=(540,960) if a.vertical else (960,540)
    vf=f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p'
    with tempfile.TemporaryDirectory(dir=d) as tmp:
        base=Path(tmp)
        for i,(path,start,length) in enumerate(out):
            run('-ss',start,'-i',path,'-t',length,'-an','-vf',vf,'-c:v','libx264','-preset','veryfast',base/f'{i}.mp4')
        listing=base/'parts.txt'
        listing.write_text(''.join(f"file '{i}.mp4'\n" for i in range(len(out))),encoding='ascii')
        dest=d/'V1旁白预览.mp4'
        run('-f','concat','-safe','1','-i',listing.name,'-i',a.voice.resolve(),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac',dest,cwd=base)
        run('-xerror','-i',dest,'-f','null','-')
        print(dest)
if __name__=='__main__': main()
