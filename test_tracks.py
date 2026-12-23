import unittest,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent/'bridge'))
import direct,addon,sound,studio,layers,clockrate

class Dynamic(unittest.TestCase):
 def setUp(self):
  clockrate.configure(10160640000)
  self.h=['']*6+['9','9','PATCH1:4','ALOCK:4']
 def test_locked_touching(self):
  self.assertEqual(addon.lane_for(self.h,[('V3',1,10)],9,12),'V5')
  self.assertEqual(addon.lane_for(self.h,[('V3',1,10)],10,12),'V2')
  self.assertEqual(sound.free_audio(self.h,[['A3','0','1']],0,25),'A5')
 def test_large(self):
  for t in 'AV':
   self.assertEqual(direct.allocate(self.h,[(t+'99',0,10)],t,0,1),t+'100')
 def test_batch(self):
  with tempfile.TemporaryDirectory() as folder:
   f=Path(folder)/'test.mov';f.touch()
   w=SimpleNamespace(d=Path(folder),scope='mock',clipHeader=self.h,clips=[['V1','0','2','mock','0','online','file','id']])
   def put(w,h,jobs,before):
    t,a,b,p=jobs[0]
    i=7 if t.startswith('V') else 6
    w.clipHeader=h.copy();w.clipHeader[i]=str(max(int(h[i]),int(t[1:])))
    w.clips=before+[[t,str(a/25),str(b/25),'mock','0','online',str(p),'id']]
   rows=[dict(lane=t,a=0,b=25,file=str(f),stamp=studio.media_key(f)) for t in ['V2']*9+['A2']*9]
   with patch.object(direct,'put',side_effect=put):
    layers.commit(w,w.d,self.h,w.clips,rows,50)
   self.assertEqual([r['lane'] for r in rows],[k+str(i) for k in 'VA' for i in [2,3,5,6,7,8,9,10,11]])
