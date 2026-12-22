"""Local reference TTS. JSON via stdin, separate process for native model DLLs."""
import sys,json,wave,re,os
from pathlib import Path
def build_zip(base,ref,prompt):
 sys.path.insert(0,str(base/'engine'))
 import sherpa_onnx as sh
 import numpy as np
 folder='sherpa-onnx-zipvoice-distill-fp32-zh-en-emilia/'
 z=sh.OfflineTtsZipvoiceModelConfig(tokens=folder+'tokens.txt',lexicon=folder+'lexicon.txt',encoder=folder+'encoder.onnx',decoder=folder+'decoder.onnx',vocoder='vocos_24khz.onnx',data_dir='')
 cfg=sh.OfflineTtsConfig(model=sh.OfflineTtsModelConfig(zipvoice=z,num_threads=5,provider='cpu'))
 if not cfg.validate():raise ValueError('ZipVoice 配置不完整')
 tts=sh.OfflineTts(cfg)
 with wave.open(str(ref)) as a:
  sr=a.getframerate()
  samples=np.frombuffer(a.readframes(a.getnframes()),'<i2').astype(np.float32)/32768
 def gen(text,speed):
  g=sh.GenerationConfig();g.reference_audio=samples;g.reference_text=prompt;g.reference_sample_rate=sr;g.speed=speed;g.num_steps=8
  audio=tts.generate(text,g)
  return audio.sample_rate,np.asarray(audio.samples,dtype=np.float32)
 return gen
def build_gpt(base,ref,prompt):
 root=Path.cwd()
 sys.path[:0]=[str(root),str(root/'GPT_SoVITS')]
 os.environ['version']='v2Pro'
 import torch,numpy as np
 from TTS_infer_pack.TTS import TTS,TTS_Config
 if not torch.cuda.is_available():raise ValueError('CUDA 未就绪')
 config=TTS_Config(str(root/'GPT_SoVITS/configs/tts_infer.yaml'))
 config.device='cuda';config.is_half=True;config.version='v2Pro'
 config.t2s_weights_path='GPT_SoVITS/pretrained_models/s1v3.ckpt'
 config.vits_weights_path='GPT_SoVITS/pretrained_models/v2Pro/s2Gv2Pro.pth'
 tts=TTS(config)
 def gen(text,speed):
  sr,buf=next(tts.run(dict(text=text,text_lang='zh',ref_audio_path=str(ref),prompt_text=prompt,prompt_lang='zh',text_split_method='cut5',speed_factor=speed,batch_size=1,return_fragment=False,seed=137)))
  return sr,np.asarray(buf,dtype=np.float32)/32768
 return gen
def main():
 job=json.loads(sys.stdin.buffer.read())
 base=Path(job['base'])
 gen=(build_gpt if job['engine']=='gpt' else build_zip)(base,job['ref'],job['prompt'])
 import numpy as np
 for i,item in enumerate(job['items']):
  if not item:continue
  print('CLONING',i,flush=True)
  parts=[]
  for sentence in re.findall(r'.{1,60}(?:[。！？；\n]|$)|.{1,60}',item['text']):
   if not re.search(r'[\w]',sentence):continue
   rate,y=gen(sentence.strip(),item['speed'])
   if len(y)<rate*.09 or not np.isfinite(y).all() or np.max(np.abs(y))<.001:raise ValueError('无有效声音')
   parts.append(y)
  data=np.concatenate(parts)
  with wave.open(str(Path(job['out'])/(str(i)+'.wav')),'wb') as o:
   o.setparams((1,2,rate,0,'NONE','NONE'));o.writeframes((np.clip(data,-1,1)*31000).astype('<i2').tobytes())
if __name__=='__main__':main()
