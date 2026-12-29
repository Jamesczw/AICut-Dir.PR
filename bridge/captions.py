import json,sys,os,re,csv,math,io
from pathlib import Path
from workflow import check
from sound import ff
def stamp(t):
 ms=round(t*1000)
 return '%02d:%02d:%02d,%03d'%(ms//3600000,ms//60000%60,ms//1000%60,ms%1000)
def recognize(w,tracks,out,notify=None,caption_mode=False):
 base=w.project.parent/'.director-tools'/'speech'
 sys.path.insert(0,str(base))
 import vosk
 vosk.SetLogLevel(-1)
 check(Path('vosk-model-cn-0.22/am/final.mdl').is_file(),'缺少 Vosk 中文完整版，请检查语音组件目录')
 model=vosk.Model('vosk-model-cn-0.22')
 lines=[];anchors=[];failed=0
 total=sum(b-a for a,b,_,_ in tracks);done=0
 for ordinal,(a,b,off,path) in enumerate(tracks,1):
  if notify:notify(done,total,ordinal)
  if caption_mode and not Path(path).is_file():failed+=1;done+=b-a;continue
  check(Path(path).is_file(),'A1 源文件不可用')
  p=ff(w,'-ss',off,'-i',path,'-t',b-a,'-vn','-ac',1,'-ar',16000,'-f','s16le','-')
  if caption_mode and p.returncode:failed+=1;done+=b-a;continue
  check(not p.returncode,'A1 解码失败')
  rec=vosk.KaldiRecognizer(model,16000);rec.SetWords(True)
  words=[]
  for i in range(0,len(p.stdout),8000):
   if notify and i%16000==0:notify(done+min(b-a,i/32000),total,ordinal)
   if rec.AcceptWaveform(p.stdout[i:i+8000]):words.extend(json.loads(rec.Result()).get('result',[]))
  done+=b-a
  if notify:notify(done,total,ordinal)
  words.extend(json.loads(rec.FinalResult()).get('result',[]))
  if caption_mode and not words:failed+=1
  anchors.extend([a+t['start'],a+t['end'],t['word']] for t in words)
  buf=''
  for j,r in enumerate(words):
   if not buf:start=a+r['start']
   buf+=r['word'];end=min(b,a+r['end'])
   if j==len(words)-1 or words[j+1]['start']-r['end']>.38 or len(buf)+len(words[j+1]['word'])>(44 if caption_mode else 16) or end-start>(10 if caption_mode else 3.7):
    if end>start:lines.append([round(start,3),round(end,3),buf] if caption_mode else [start,end,buf])
    buf=''
 out.with_suffix('.words.json').write_text(json.dumps(anchors,ensure_ascii=False),encoding='utf8')
 if caption_mode and failed:out.with_suffix('.failed').write_text(str(failed),encoding='utf8')
 check(lines,'未识别到对白，请检查音轨')
 for i,line in enumerate(lines):
  if caption_mode:continue
  line[1]=min(lines[i+1][0] if i+1<len(lines) else tracks[-1][1],line[1]+.12)
 out.write_text('\n\n'.join(f'{i+1}\n{stamp(a)} --> {stamp(b)}\n{t}' for i,(a,b,t) in enumerate(lines))+'\n',encoding='utf-8-sig')
 return lines

if __name__=='__main__':
 from types import SimpleNamespace
 job=Path(sys.argv[1]);obj=json.loads(job.read_text(encoding='utf8'))
 def report(done,total,ordinal):
  try:Path(obj['progress']).write_text(json.dumps(dict(text=f"识别对白 · 第 {ordinal}/{len(obj['tracks'])} 段",percent=min(100,int(done*100/max(.001,total))))),encoding='utf8')
  except OSError:pass
 lines=recognize(SimpleNamespace(project=Path(obj['project'])),obj['tracks'],job.with_suffix('.srt'),report if obj.get('progress') else None,obj.get('captionMode',False))
 job.with_suffix('.jsonl').write_text(json.dumps(lines,ensure_ascii=False),encoding='utf8')
