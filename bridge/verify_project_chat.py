"""Offline. Real local app-server protocol using a disposable logged-out CODEX_HOME.
No model turns, account access, user conversations, app launches or project writes.
"""
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import contextlib,threading,tempfile,os,uuid,shutil,json,time
import project_chat as pc, mcp, relay, astra, director_gate

def reject(f):
 try:f()
 except ValueError:return
 raise AssertionError('expected refusal')

def run(root):
 home=root/'isolated';home.mkdir()
 exe=shutil.which('codex')
 assert exe
 env=astra.chat_env();env['CODEX_HOME']=str(home)
 owner=['first'];seen=[]
 @contextlib.contextmanager
 def session():
  server=pc.Server(exe,env,home)
  try:
   server.initialize()
   send=server.call
   def call(method,**params):
    seen.append(method)
    assert not method.startswith('turn/')
    return send(method,**params)
   server.call=call
   yield server,owner[0]
  finally:server.close()
 pc.connection=session
 def seq(folder,num='01'):
  path=root/folder/'测试.prproj';path.parent.mkdir(exist_ok=True)
  path.touch()
  project=root/'.director-projects'/str(uuid.uuid4())
  d=project/'work';d.mkdir(parents=True)
  return NS(target=(str(path),num),scope=uuid.uuid4().hex,d=d,project=project)
 a,b,c=seq('A'),seq('A','02'),seq('B')
 mcp.root=lambda:root/'starter'/'work'
 active=[a.target]
 mcp.active=lambda:active[0]
 def wait(w):
  end=time.time()+25
  while pc.status(w)=='connecting' and time.time()<end:time.sleep(.05)
  assert pc.status(w)=='ready',pc.status(w)
 with patch.object(os,'startfile') as launch,patch.object(relay,'installed',return_value=True):
  reject(lambda:pc.open_for(a))
  assert not seen
  pc.prepare(a);pc.prepare(b);wait(a)
  base=pc.workspace(a);r=pc.record(base)
  assert r['source']=='premiere' and r['ready'] and pc.workspace(b)==base
  assert base==next(director_gate.keys(a)).parent.parent/'codex-projects'/base.name
  assert seen.count('thread/start')==seen.count('project/create')==1 and not launch.called
  with session() as (s,_):
   t=s.call('thread/resume',threadId=r['thread'])['thread']
   assert t['projectId']==r['project'] and t['id']==r['thread']
   assert s.call('project/read',projectId=r['project'])['project']['name']=='剪辑 · 测试'
  print('PASS real isolated project, durable conversation and app-server restart')
  pc.prepare(a);wait(a)
  for w in (a,b):
   active[0]=w.target
   pc.open_for(w)
   launch.assert_called_with('codex://threads/'+r['thread'])
   assert json.loads((base/'project-context.json').read_text('utf8'))['scope']==w.scope
  reject(lambda:pc.open_for(a))
  owner[0]='other'
  reject(lambda:pc.open_for(b))
  assert launch.call_count==2
  owner[0]='first'
  print('PASS duplicate starts, cross-sequence reuse, stale target and account switch')
  with session() as (s,_):
   original=s.call('thread/start',cwd=str(root.resolve()),ephemeral=False)['thread']['id']
   s.call('thread/name/set',threadId=original,name='Existing conversation')
  before=seen.count('thread/start')
  pc.bind(c.target[0],original)
  pc.prepare(c);wait(c)
  active[0]=c.target
  pc.open_for(c)
  launch.assert_called_with('codex://threads/'+original)
  assert pc.record(pc.workspace(c))['source']=='codex'
  reject(lambda:director_gate.allow(c,'/relay','open'))
  c.clips=[['V1']]
  director_gate.allow(c,'/relay','open')
  reject(lambda:director_gate.allow(c,'/studio','cut'))
  reject(lambda:director_gate.allow(c,'/relay','audioScan'))
  print('PASS external cut opens single-shot returns only after V1 exists')
  reject(lambda:pc.bind(c.target[0],r['thread']))
  assert seen.count('thread/start')==before and seen.count('project/create')==1
  print('PASS return to Codex origin, separate same-named projects, reject silent rebinding')
  active[0]=[*c.target,'10160640000','Test']
  with patch.dict(os.environ,CODEX_THREAD_ID=original):
   assert pc.current()['project']==c.target[0]
   active[0]=[*a.target,'10160640000','Other']
   reject(pc.current)
  print('PASS task lookup refuses wrong active project')
  work=root/'copy'/'desk';work.mkdir(parents=True)
  (work/'timeline.xml').touch()
  with patch.dict(os.environ,CODEX_THREAD_ID=original):pc.mark_origin(work)
  path=work/'Director.prproj';path.touch()
  assert pc.record(pc.bind(path,original))['thread']==original
  d=seq('D');p=pc.workspace(d);p.mkdir(parents=True)
  (p/'opened.txt').touch()
  reject(lambda:pc.ensure(p,d.target[0]))
  (p/'thread.txt').write_text('broken')
  reject(lambda:pc.ensure(p,d.target[0]))
  (p/'thread.txt').write_text(original)
  assert pc.bind(d.target[0],original)==p
  print('PASS pre-registration, incomplete legacy, invalid ID and legacy adoption')
  e=seq('E');p=pc.workspace(e);p.mkdir(parents=True)
  pc.save(p/'conversation.json',dict(key=p.name,source='premiere',owner=owner[0],starting=True,project=r['project']))
  reject(lambda:pc.ensure(p,e.target[0]))
  assert seen.count('thread/start')==before and seen.count('project/create')==1
  print('PASS ambiguous start never replays, no generation or launch')
if __name__=='__main__':
 with tempfile.TemporaryDirectory() as t:run(Path(t))
