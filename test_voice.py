import sys,tempfile,unittest,wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'bridge'))
import voice_desk,voiceclone,direct,clockrate,director_gate

class VoiceDesk(unittest.TestCase):
 def test_selection(self):
  with self.assertRaisesRegex(ValueError,'参考声音时长不足'):
   voiceclone.sample_window(np.zeros(119999))
  for n in (120000,288000,360000,360001,480000):
   a,b=voiceclone.sample_window(np.full(n,800,dtype=np.int16))
   if n<=360000:self.assertEqual((a,b),(0,n))
   self.assertTrue(0<=a<b<=n and 120000<=b-a<=360000)

 def test_independent_retry(self):
  clockrate.configure('10160640000','320x180')
  with tempfile.TemporaryDirectory() as t:
   root=Path(t)
   w=SimpleNamespace(d=root,scope='test',project=root,target=(str(root/'demo.prproj'),'seq'))
   self.assertEqual(director_gate.mode(w),'first')
   director_gate.allow(w,'/studio','voiceFree')
   f=root/'demo.wav'
   with wave.open(str(f),'wb') as wav:
    wav.setparams((1,2,48000,0,'NONE','NONE'))
    wav.writeframes(bytes(48001*2))
   s=dict(rev=0,preview=str(f),reference=str(f),refText='样声',engine='qwen',shots=[])
   h=['','','','2','','','3','3','10160640000','TIMELINE2','DIALOG1','ALOCK:']
   with patch.object(direct,'current',return_value=(h,[])),patch.object(voiceclone,'produce',return_value=[f]) as synth,patch.object(direct,'put',side_effect=ValueError('切换序列')) as put:
    voice_desk.free_voice(w,s,dict(op='voiceFree',text='自由配音',source='clone',refText='样声'))
    self.assertTrue(s['freeTake']['pending'])
    self.assertEqual(put.call_args.args[2][0][:3],('A1',50,76))
    with wave.open(s['freeTake']['path']) as wv:self.assertEqual(wv.getnframes(),49920)
    h[3]='3'
    h[-1]='ALOCK:1,2'
    put.side_effect=None
    voice_desk.free_voice(w,s,dict(op='voiceFreePlace'))
    self.assertEqual(put.call_args.args[2][0][:3],('A3',75,101))
    self.assertEqual(synth.call_count,1)
    self.assertFalse(s['freeTake']['pending'])
