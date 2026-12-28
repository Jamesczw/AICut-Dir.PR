"""Private reusable Qwen worker. No network, only accepts jobs on parent stdin."""
import sys,json,wave,re,os,hashlib,traceback
from pathlib import Path
model=None
profiles={}
def render(job,out):
 global model
 import torch,numpy as np
 if model is None:
  from qwen_tts import Qwen3TTSModel
  if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
  model=Qwen3TTSModel.from_pretrained(str(Path.cwd()/'models/qwen'),device_map='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa')
 key=hashlib.sha256(Path(job['ref']).read_bytes()+job['prompt'].encode()).digest()
 with torch.inference_mode():
  if key not in profiles:
   if len(profiles)>=8:profiles.pop(next(iter(profiles)))
   profiles[key]=model.create_voice_clone_prompt(ref_audio=job['ref'],ref_text=job['prompt'],x_vector_only_mode=False)
  (out/'ready').touch()
  for i,item in enumerate(job['items']):
   if not item:continue
   try:
    parts=[]
    for sentence in re.findall(r'[^。！？；\n]{1,60}[。！？；]?',item['text']):
     if not re.search(r'\w',sentence):continue
     waves,rate=model.generate_voice_clone(text=sentence.strip(),language='Auto',voice_clone_prompt=profiles[key],max_new_tokens=min(1536,80+len(sentence)*12))
     y=np.asarray(waves[0],dtype=np.float32).reshape(-1)
     if len(y)<rate*.09 or not np.isfinite(y).all() or np.max(np.abs(y))<.001:raise ValueError('invalid audio')
     if parts and item['pause']:parts.append(np.zeros(round(rate*item['pause'])))
     parts.append(y)
    data=np.concatenate(parts)
    tmp=out/(str(i)+'.part')
    with wave.open(str(tmp),'wb') as o:
     o.setparams((1,2,rate,0,'NONE','NONE'));o.writeframes((np.clip(data,-1,1)*31000).astype('<i2').tobytes())
    tmp.replace(out/(str(i)+'.wav'))
   except torch.cuda.OutOfMemoryError:raise
   except Exception:traceback.print_exc()
if __name__=='__main__':
 import contextlib
 for line in sys.stdin.buffer:
  job=json.loads(line);out=Path(job['out'])
  with (out/'worker.log').open('w',encoding='utf8') as log,contextlib.redirect_stderr(log),contextlib.redirect_stdout(log):
   try:render(job,out)
   except Exception as e:
    traceback.print_exc()
    (out/'error').write_text('Qwen3-TTS · '+('显存不足，已释放模型' if 'out of memory' in str(e).lower() else '合成失败，检查样声、驱动和模型。日志 '+str(out/'worker.log')),encoding='utf8')
   finally:(out/'done').touch()
