"""Run with python -B -m unittest test_adaptive. No Adobe, account, or project access."""
import sys, unittest, tempfile, threading, copy, os, wave, json, shutil
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent/'bridge'))
import adaptive as ad, director_flow as df, studio, direct, clockrate, sound, cast, timeline, budget
import numpy as np

def shot(i,kind,seconds=2):
 name=f'S{i:02}'
 item=studio.shot({'画面描述':'开门','台词':'今年的展会有什么看点' if kind=='dialogue' else '', '旁白':'旁白解说' if kind=='voice' else ''})
 item.update(id=name,dur=seconds)
 return item,dict(shot=name,kind=kind,seconds=seconds,mood='希望')

def cut(sid,k,offset=0):
 return dict(shot=sid,src=k,offset=offset,why='模拟',screen='insert',until=2,alternates='')
def take(sid,k,dur=1,conflict=''):
 return dict(shot=sid,src=k,begin=.4,end=.4+dur,conflict=conflict)

class Director(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory()
  self.addCleanup(self.temp.cleanup)
  self.root=Path(self.temp.name)
  tools=Path(os.getenv('AICUT_TEST_TOOLS',self.root/'.director-tools'))
  self.w=SimpleNamespace(project=self.root,d=self.root,tools=tools,label='Test',scope='scope',active=lambda v:None)
  self.d=df.taskdir(self.w,'a'*32);self.d.mkdir(parents=True)
  self.h=['','test.prproj','test','','160x160','1','4','3','10160640000','TIMELINE2','free','free','VONLY1','PCM1','NATIVE1','DOC:test','SPARSE1','CUT2','DIALOG1']
  self.s=dict(rev=1,library={},shots=[])
  self.x=dict(op='directorProposal',original=False,version=1,rev=1,request='',frames=0,graphics=True,score=True,mode='quick',preserve=False)
  self.media={};self.speech={};self.takes=[];self.choices=[];self.tracks=[];self.profiles={};self.seen=[]
  self.cfg=dict(mode='quick',audio='auto',folder=str(self.root),frames=0,score=True,graphics=True,locks={},request='',proposal=dict(scenes=[],estimate=0))
  self.addCleanup(budget.cancel_event.set,None)
  clockrate.configure(10160640000,'160x160')
 def asset(self,k,audio=True,role=None):
  p=self.root/(k+('.wav' if k.startswith('A') else '.mp4'));p.touch()
  self.media[k]=dict(path=str(p),key=studio.media_key(p),secs=6.,still=False,role=role or ('sound' if k.startswith('A') else 'scene'),sound=audio,motion=[])
  return p
 def add(self,kind,k=None,dur=2):
  item,r=shot(len(self.s['shots'])+1,kind,dur);sid=item['id']
  self.s['shots'].append(item);self.cfg['proposal']['scenes'].append(r);self.cfg['proposal']['estimate']+=round(dur*25)
  if k:
   if k not in self.media:self.asset(k,False)
   self.choices.append(cut(sid,k))
  return sid
 def simulate(self,guide=None):
  d=self.d;cfg=self.cfg
  for key,val in dict(meta=dict(config=cfg,native=True,occupied=0,manual=0),before=[],scouted=True,brief=dict(script=df.script(self.s),request='',audioMode=cfg['audio']),speech=self.speech,media=self.media).items():df.save(d,key,val)
  df.save(d,'01全局导演',dict(strategy='test',actions=getattr(self,'actions',[]),music=list(self.profiles),dialogue=[],ending='V9'))
  def ask(d,key,*args):
   self.seen.append(key)
   if key.startswith('02'):return dict(takes=self.takes,tracks=self.tracks)
   if key.startswith('03'):return dict(cuts=self.choices,warnings='')
   raise AssertionError(key)
  with patch.object(ad,'music_features',return_value=self.profiles),patch.object(ad,'guide',side_effect=guide or ValueError('无语音包')),patch.object(df,'ask',side_effect=ask):
   df.background(self.w,self.s,d,cfg,threading.Event())
  status=df.heartbeat(d)
  self.assertEqual(status['state'],'ready',status)
  self.assertTrue(df.describe(self.w,d)['adaptive'])
  self.cuts=df.load(d,'final')['cuts']
  self.audio=df.load(d,'audio')
  self.extra=df.load(d,'layers')
  self.jobs=df.prepare_write(self.w,self.s,d,cfg,self.cuts)
  self.assertEqual(self.cuts[-1]['b'],self.audio['total'])
  self.native()
 def native(self):
  after=[[lane,str(a/clockrate.fps()),str(b/clockrate.fps()),'test','0','online',str(p),'ref'] for lane,items in self.jobs.items() for _,a,b,p,off,kind in items]
  with patch.object(direct,'submit',return_value=after) as submit,patch.object(direct,'current',return_value=(self.h,after)),patch.object(studio,'read',return_value=self.s):
   direct.native(self.w,self.h,[],self.jobs)
   self.assertEqual(submit.call_count,1)
 def ffmpeg(self):
  if not shutil.which('ffmpeg') and not list((self.w.tools/'imageio_ffmpeg/binaries').glob('ffmpeg*.exe')):self.skipTest('FFmpeg unavailable')
 def test_proposal_revision_and_confirmation(self):
  self.add('music','V1')
  def predict(*args):
   self.assertNotIn('media',args[1][0])
   return [dict(category='活动',lead='音乐',rhythm='快',sound='配乐',seconds=2,scenes=copy.deepcopy(self.cfg['proposal']['scenes']))]
  with patch.object(df.contexts,'verify'),patch.object(studio,'read',return_value=self.s),patch.object(direct,'current',return_value=(self.h,[])),patch.object(ad.astra,'decide',side_effect=predict),patch.object(df,'launch_job',return_value={'key':'ok'}) as launch,patch.object(df.er,'profiles',return_value=[]),patch.object(df,'scan') as scan:
   v1=df.dispatch(self.w,self.x)
   self.x.update(revision='快一点')
   v2=df.dispatch(self.w,self.x)
   self.x.update(op='directorStart',target=v2['sig'],folder=str(self.root),proposal=v2['token'])
   with self.assertRaises(ValueError):df.dispatch(self.w,self.x)
   self.x.update(confirmed=True,proposal=v1['token'])
   with self.assertRaises(ValueError):df.dispatch(self.w,self.x)
   self.x.update(proposal=v2['token'])
   self.x['frames']=99
   with self.assertRaises(ValueError):df.dispatch(self.w,self.x)
   self.x['frames']=0
   launch.assert_not_called();scan.assert_not_called()
   self.assertEqual(df.dispatch(self.w,self.x)['key'],'ok')
   self.assertIn('快一点',launch.call_args.args[3]['request'])
 def test_silent(self):
  self.add('music','V1');self.add('pause','V2');self.simulate()
  self.assertNotIn('A1',self.jobs);self.assertEqual(self.seen,['03分镜决策0'])
  self.assertEqual(cast.turns(self.s),[])
 def test_native_first(self):
  sid=self.add('dialogue','V2');self.asset('V1');self.asset('A1')
  self.speech={'V1':[[.4,1.4,'今年展会有哪些看点']],'A1':[[.4,1.4,'今年的展会有什么看点']]}
  self.takes=[take(sid,'A1'),take(sid,'V1')]
  self.simulate()
  self.assertEqual(self.cuts[0]['src'],'V1')
  self.assertEqual(self.jobs['A1'][0][3],self.jobs['V1'][0][3])
  self.assertEqual(self.jobs['V1'][0][4],10)
  self.assertEqual(self.jobs['A1'][0][4],101606400000)
 def test_partial_missing_and_key_conflict(self):
  self.asset('V1');self.asset('A1')
  a=self.add('dialogue','V1');b=self.add('voice','V2')
  self.speech={'V1':[[.4,1,'展会']],'A1':[[.4,1,'展会']]}
  self.takes=[take(a,'V1',conflict='年份'),take(a,'A1')]
  self.simulate()
  self.assertEqual([v['src'] for v in self.audio['clips']],['A1'])
  self.assertIn(b+' 缺录',self.audio['notes'])
  self.assertIn('年份',self.audio['notes'])
 def test_guide_only_for_missing(self):
  a=self.add('dialogue','V1');b=self.add('voice','V2');self.asset('A1');self.asset('A2')
  self.speech={'A1':[[.5,1,'展会']]};self.takes=[take(a,'A1')]
  def guide(w,d,jobs,*args):
   self.assertEqual([j[0] for j in jobs],[b])
   return {b:dict(src='A2',begin=0,end=2,cue='临时',temporary=True)}
  self.simulate(guide)
  self.assertEqual(self.audio['total'],75)
  self.assertEqual(self.audio['clips'][-1]['src'],'A2')
 def test_no_tts(self):
  self.add('voice','V1');self.simulate()
  self.assertNotIn('A1',self.jobs);self.assertIn('缺录',self.audio['notes'])
 def test_action_ending_gaps(self):
  self.asset('V2');self.asset('V9',True,'ending')
  for kind,k in [('pause','V1'),('action','V2'),('music','V3'),('ending','V9')]:self.add(kind,k)
  self.simulate()
  self.assertEqual([(r[1],r[2]) for r in self.jobs['A1']],[(50,100),(150,300)])
  self.h.remove('SPARSE1')
  with self.assertRaises(ValueError):self.native()
  ad.pad_gaps(self.w,self.d,self.jobs);self.native()
  self.assertEqual(len(self.jobs['A1']),4)
 def test_cover_and_independent(self):
  self.ffmpeg();self.asset('V1')
  p=self.asset('V2',False)
  studio.encode(self.w,'-y','-f','lavfi','-i','testsrc2=s=160x160:r=25:d=3','-c:v','libx264',p)
  self.media['V2']['key']=studio.media_key(p)
  a=self.add('dialogue','V1');self.add('cover','V2',1);self.add('music','V3')
  self.speech={'V1':[[.4,2,'今年展会有哪些看点']]};self.takes=[take(a,'V1',2)]
  self.simulate()
  self.assertEqual(self.audio['total'],100)
  self.assertEqual([(r['lane'],r['a'],r['b']) for r in self.extra],[('V2',25,50)])
 def test_multimusic_duck_beats(self):
  self.ffmpeg()
  for k in ('A1','A2'):
   p=self.asset(k)
   studio.encode(self.w,'-y','-f','lavfi','-i','sine=frequency=441:duration=6','-ar',48000,p)
   self.media[k]['key']=studio.media_key(p)
  self.profiles=ad.music_features(self.w,self.d,self.media,dict(music=['A1','A2']),print)
  self.assertIn('energy',self.profiles['A1'])
  self.profiles['A1']['beats']=[.2,.7,1.2,1.7,2.2]
  a=self.add('music','V1',1.6);b=self.add('music','V2',1.4);c=self.add('dialogue','V3');self.asset('V3')
  self.speech={'V3':[[.4,1.4,'展会']]};self.takes=[take(c,'V3',1)]
  self.tracks=[dict(src='A1',first=a,last=b,offset=0,mood='引入'),dict(src='A2',first=c,last=c,offset=0,mood='高潮')]
  self.simulate()
  self.assertEqual(self.cuts[0]['b'],42)
  self.assertEqual([r['lane'] for r in self.extra],['A3','A3'])
  for item in self.extra:
   with wave.open(item['file']) as wav:self.assertEqual(wav.getnframes(),(item['b']-item['a'])*1920)
 def test_black(self):
  self.ffmpeg();self.add('action');self.simulate()
  self.assertTrue(self.cuts[0]['src'].startswith('BLACK'))
  self.assertTrue(df.describe(self.w,self.d)['issues'])
 def test_short_target(self):
  self.cfg['frames']=20
  self.asset('V1');a=self.add('dialogue','V1');self.add('music','V2')
  self.speech={'V1':[[.4,2,'展会']]};self.takes=[take(a,'V1',2)]
  self.simulate()
  self.assertEqual(self.cuts[0]['b'],50);self.assertEqual(self.cuts[1]['b'],55)
 def test_existing_audio(self):
  self.cfg.update(audio='keep',preserve=True,score=False)
  self.asset('V1');self.add('action','V1');self.simulate()
  self.assertNotIn('A1',self.jobs)
 def test_missing_speech_model(self):
  self.add('dialogue','V1');self.asset('V1')
  with patch.object(df,'local_job',side_effect=OSError('missing')):
   ad.listen(self.w,self.d,self.media,dict(dialogue=['V1']),self.cfg,print)
  self.assertEqual(df.load(self.d,'speech'),{})
 def test_cut_replacement(self):
  self.ffmpeg()
  f=self.root/'voice.wav'
  studio.encode(self.w,'-f','lavfi','-i','sine=duration=1.08','-ar',48000,f)
  r=dict(path=str(f),stamp=studio.media_key(f))
  with patch.object(direct,'put') as put:
   cast.place(self.w,self.h,[],r,0,25)
   put.assert_called_once()
   with self.assertRaises(ValueError):cast.place(self.w,self.h,[],r,0,10)
   self.assertEqual(put.call_count,1)

 def test_action_length(self):
  self.add('action','V1',5);self.asset('V1')
  self.actions=[dict(shot='S01',src='V1',begin=.4,end=2.6,sound=False)]
  self.simulate()
  self.assertEqual(self.cuts[0]['off'],10)
  self.assertEqual(self.audio['total'],55)
  self.assertNotIn('A1',self.jobs)
 def test_short_guide_multicut(self):
  self.add('voice','V1',4)
  self.asset('V2',False);self.choices.append(cut('S01','V2'));self.choices[0]['until']=.36
  self.simulate()
  self.assertEqual(len(self.cuts),2)
  self.assertEqual(cast.slot(self.s,cast.turns(self.s)[0],[]),(0,self.audio['total']))
 def test_polish_unsafe_or_duplicate(self):
  self.add('music','V1')
  self.simulate();d=self.d
  df.save(d,'after',dict(sig='stale',rev=1,version=1));df.save(d,'polish',dict(state='ready',rows=[{}]))
  df.write_status(d,'applied','ok')
  with patch.object(df.contexts,'verify'),patch.object(direct,'current',return_value=(self.h,[])),patch.object(studio,'read',return_value=self.s),patch('layers.commit') as put:
   self.assertIn('变化',ad.finish_polish(self.w,d,self.x,{})['message'])
   put.assert_not_called()
   df.save(d,'after',dict(sig=timeline.signature(self.h,[]),rev=1,version=1));df.save(d,'polish',dict(state='ready',rows=[{}]))
   self.w.clipHeader=self.h;self.w.clips=[]
   put.return_value='ok'
   ad.finish_polish(self.w,d,self.x,{})
   ad.finish_polish(self.w,d,self.x,{})
   put.assert_called_once()
 def test_cancel(self):
  with self.assertRaises(InterruptedError):
   ad.safe(self.d,'取消',lambda:(_ for _ in ()).throw(InterruptedError()),None)
 def test_end_to_end(self):
  self.ffmpeg()
  if os.name!='nt':self.skipTest('Windows scan')
  source=self.root/'raw';source.mkdir();self.w.d=self.root/'work';self.w.d.mkdir()
  self.d=df.taskdir(self.w,'e'*32);self.d.mkdir(parents=True)
  self.cfg['folder']=str(source)
  studio.encode(self.w,'-f','lavfi','-i','testsrc2=s=160x160:r=25:d=3','-c:v','libx264',source/'shot.mp4')
  studio.encode(self.w,'-f','lavfi','-i','sine=frequency=880:duration=4',source/'music.wav')
  self.add('music')
  self.cfg['proposal'].update(category='展示',lead='音乐',rhythm='快',sound='配乐')
  df.save(self.d,'meta',dict(config=self.cfg,manual=0,occupied=0,native=True))
  df.save(self.d,'before',[])
  def decide(prompt,payload,fields,images):
   if 'strategy' in fields:
    self.assertTrue(images)
    return [dict(strategy='test',actions=[],music=['A2'],ending='',dialogue=[],listen=[],inspect=[])]
   if 'takes' in fields:
    return [dict(takes=[],tracks=[dict(src='A2',first='S01',last='S01',offset=0,mood='安静')])]
   self.assertIn('cuts',fields)
   return [dict(cuts=[cut('S01','V1')],warnings='')]
  with patch.object(ad.astra,'decide',side_effect=decide),patch('cut_learning.examples',return_value=[]),patch.object(studio,'index_dir',return_value=self.d):
   df.background(self.w,self.s,self.d,self.cfg,threading.Event())
  status=df.heartbeat(self.d)
  self.assertEqual(status['state'],'ready',status)
  self.assertEqual(df.load(self.d,'layers')[0]['lane'],'A3')
  self.jobs=df.prepare_write(self.w,self.s,self.d,self.cfg,df.load(self.d,'final')['cuts'])
  self.assertEqual(self.jobs['V1'][0][3],source/'shot.mp4')
  self.native()

 def test_music_only_declines_asr(self):
  self.add('music','V1')
  self.asset('V1')
  with patch.object(df,'local_job') as run:
   ad.listen(self.w,self.d,self.media,dict(dialogue=['V1']),self.cfg,print)
   run.assert_not_called()
 def test_fractional_fps(self):
  self.h[8]='8475667200'
  clockrate.configure(self.h[8],'160x160')
  self.assertEqual(round(clockrate.fps(),2),29.97)
  self.add('pause','V2',1)
  self.asset('V1')
  a=self.add('dialogue','V1')
  self.speech={'V1':[[.4,1.4,'展会']]};self.takes=[take(a,'V1')]
  self.simulate()
  self.assertEqual(self.cuts[-1]['b'],60)
  self.assertEqual(self.jobs['A1'][0][1:3],(30,60))
 def test_long_nominal_script(self):
  rows=[['S'+str(n),'角色','a'*120,'b'*120,'画面'*50,2] for n in range(250)]
  small=ad.limit_request(dict(script=rows))
  self.assertEqual(len(small['script']),250)
  self.assertLess(len(json.dumps(small,ensure_ascii=False)),84000)
 def test_defer_does_not_block_preview(self):
  self.add('music','V1');self.simulate()
  df.save(self.d,'overlays',{'G1':{}})
  flag=threading.Event()
  started=threading.Event()
  def run(*args):
   started.set();flag.wait(3);return []
  with patch('layers.plan',side_effect=run):
   self.assertTrue(ad.defer(self.w,self.d,self.cfg))
   self.assertTrue(started.wait(2))
   self.assertEqual(df.load(self.d,'polish')['state'],'working')
   flag.set()
   for _ in range(60):
    if df.load(self.d,'polish')['state']=='ready':break
    df.time.sleep(.02)
   self.assertEqual(df.load(self.d,'polish')['state'],'ready')
 def test_partial_guide_return(self):
  self.add('voice','V1');self.add('voice','V2')
  self.asset('A1')
  self.simulate(lambda *args:dict(S01=dict(src='A1',begin=0,end=1,cue='临时',temporary=True)))
  self.assertEqual(len(self.audio['clips']),1)
  self.assertIn('S02 缺录',self.audio['notes'])

if __name__=='__main__':unittest.main()
