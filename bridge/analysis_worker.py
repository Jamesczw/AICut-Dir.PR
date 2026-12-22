"""Run the optional scientific stack in a separate interpreter; no network or model downloads."""
from pathlib import Path
import sys,os,json,math
tools=Path(sys.argv[1])
sys.path.insert(0,str(tools/'analysis'))
os.environ.update(NUMBA_CACHE_DIR=str(tools/'jit'),OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',NUMBA_NUM_THREADS='2',MPLCONFIGDIR=str(tools/'mpl-cache'))
x=json.loads(sys.stdin.buffer.read())
if x['task']=='vision':sys.path.insert(0,str(tools/'pose'))
import numpy as np

def rhythm(x):
 import librosa
 sr=22050;hop=256
 audio=np.fromfile(x['pcm'],dtype='<f4')
 if audio.size<sr*2 or abs(audio).max()<1e-5:raise ValueError('节奏参考至少需要两秒有声音乐')
 onset=librosa.onset.onset_strength(y=audio,sr=sr,hop_length=hop)
 tempo,beats=librosa.beat.beat_track(onset_envelope=onset,sr=sr,hop_length=hop,trim=False)
 if len(beats)<3 or np.max(onset)<.01:raise ValueError('未检出稳定节奏，请选择强拍明显的音乐')
 return dict(bpm=round(float(np.ravel(tempo)[0]),2),times=[round(float(i*hop/sr),5) for i in beats],
             weight=[round(float(onset[max(0,i-2):i+3].max()/onset.max()),3) for i in beats],seconds=len(audio)/sr)

def vision(x):
 import cv2
 cv2.setNumThreads(2)
 detector=None
 if x['pose']:
  import mediapipe as mp
  v=mp.tasks.vision
  opt=v.PoseLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_buffer=(tools/'pose_landmarker_lite.task').read_bytes()),num_poses=1,min_pose_detection_confidence=.48)
  detector=v.PoseLandmarker.create_from_options(opt)
 def sample(cap,t,side):
  # Sample in chronological order, always inside the retained part of the shot.
  cap.set(cv2.CAP_PROP_POS_MSEC,max(0,t-(.16 if side=='out' else 0))*1000)
  step=max(1,round((cap.get(cv2.CAP_PROP_FPS) or 25)*.105))
  frames=[]
  for j in range(step+1):
   ok,f=cap.read()
   if not ok:break
   if j==0 or j==step:frames.append(cv2.resize(f,(192,144)))
  if not frames:return None
  gray=[cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in frames]
  flow=cv2.calcOpticalFlowFarneback(gray[0],gray[-1],None,.5,3,17,3,5,1.2,0)
  mag=np.linalg.norm(flow,axis=2)
  m=flow[mag>=max(.35,float(np.percentile(mag,60)))]
  direction=np.median(m,axis=0) if len(m)>100 else np.zeros(2)
  pic=frames[-1] if side=='out' else frames[0]
  joints=[];delta=[]
  if detector:
   poses=[]
   for frame in frames:
    res=detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)))
    if not res.pose_landmarks:break
    pts=np.array([[p.x,p.y,p.visibility] for p in res.pose_landmarks[0]])[[11,12,13,14,15,16,23,24,25,26,27,28]]
    pts[:,:2]-=pts[:2,:2].mean(0)
    pts[:,:2]/=max(.08,np.linalg.norm(pts[1,:2]-pts[0,:2]))
    poses.append(pts)
   if len(poses)==2:
    joints=poses[-1 if side=='out' else 0];delta=poses[1][:,:2]-poses[0][:,:2]
  return direction,pic.mean((0,1)),joints,delta
 def dist(a,b):
  x,c,p,u=a;y,d,q,v=b
  mag=np.linalg.norm(x)*np.linalg.norm(y)
  cos=float(np.dot(x,y)/mag) if mag>.36 else 0
  mismatch=np.linalg.norm(x-y)/(1+np.linalg.norm(x)+np.linalg.norm(y))
  score=.3*mismatch+.22*(1-cos)+np.abs(c-d).mean()/450
  count=0
  if len(p) and len(q):
   mask=np.minimum(p[:,2],q[:,2])>.55
   if mask.sum()>=4:
    count=int(mask.sum())
    score+=.6*min(1,np.abs(p[mask,:2]-q[mask,:2]).mean())+.4*min(1,np.abs(u[mask]-v[mask]).mean())
  if detector and not count:score+=.75
  z=(x+y)/2
  direction=('右' if z[0]>0 else '左') if abs(z[0])>=abs(z[1]) else ('下' if z[1]>0 else '上')
  return float(score),direction if cos>.5 and np.linalg.norm(z)>.65 else '硬切',count
 def group(row,side):
  cap=cv2.VideoCapture(row['file'])
  try:
   if not cap.isOpened():return []
   ret=[]
   for t in row['points']:
    item=sample(cap,t,side)
    if item is not None:ret.append((t,item))
   return ret
  finally:cap.release()
 result=[]
 try:
  for pair in x['pairs']:
   left=group(pair[0],'out');right=group(pair[1],'in')
   opts=[]
   for t,a in left:
    for k,b in right:
     score,way,num=dist(a,b)
     penalty=abs(t-pair[0]['base'])+abs(k-pair[1]['base'])
     opts.append(dict(out=t,enter=k,cost=round(score+.22*penalty,4),direction=way,joints=num))
   result.append(sorted(opts,key=lambda j:j['cost'])[:4])
 finally:
  if detector:detector.close()
 return result
if __name__=='__main__':
 answer={'beats':rhythm,'vision':vision}[x['task']](x)
 print('AC_RESULT '+json.dumps(answer,ensure_ascii=True,allow_nan=False))

