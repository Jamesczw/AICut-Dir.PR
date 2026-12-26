"""Offline multi-host contract checks with a disposable adapter and no real media."""
import os,tempfile,sys,subprocess as sp,json
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace as NS
import agent_host as a,astra,project_chat as pc,sign_in,setup_director as setup,budget
def blocked(fn):
 try:fn()
 except ValueError:return
 raise AssertionError('expected refusal')
with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,LOCALAPPDATA=t,APPDATA=t,AI_CUT_AGENT='demo',CODEX_THREAD_ID='wrong',OPENAI_API_KEY='private'),patch.object(astra,'session',side_effect=AssertionError('wrong provider')):
 d=Path(t);adapter=d/'测试 连接.py'
 adapter.write_text("""import json,sys,os
from pathlib import Path
x=json.loads(sys.stdin.buffer.read());op=x['op']
assert x['agent']=='demo' and 'CODEX_THREAD_ID' not in os.environ and 'OPENAI_API_KEY' not in os.environ
with open('events','a') as f:f.write(op+'\\\\n')
r=dict(ok=True)
if op=='status':r.update(agent='demo',capabilities=['decide','vision','image','chat'])
elif op=='decide':
 assert x['images'] and x['effort']=='low' and x['schema']
 r.update(rows=[dict(id=0,cut=3)])
elif op=='image':(Path(x['output'])/'test.png').write_bytes(b'test')
elif op in ('prepare','open'):r.update(thread=x['thread'] or 'test.thread')
else:raise AssertionError()
print(json.dumps(r))
""".replace('\\\\n','\\n'),'utf8')
 a.configure(adapter=str(adapter),home=str(d/'tools'))
 with patch.object(setup,'ensure_desk',return_value=d/'workspace/starter'):
  setup.install(dict(path='test.exe',major=25,version='25.0',runtime=12))
 assert a.load()==a.config and (a.skill()/'bridge/agent_host.py').exists()
 assert (a.config_file().parent/'runtime.txt').read_text('utf16').splitlines()==[sys.executable,str(a.skill()/'bridge/start_review.py')]
 assert sign_in.Gate().start()['ok']
 f=budget.bind(NS(target=None,project=d,tools=d/'tools'))
 assert astra.decide('test',[{}],dict(cut='integer'),[d/'test.png'])==[dict(id=0,cut=3)]
 assert astra.generate_image('test',32,32).exists()
 blocked(lambda:astra.generate_gif('test',32,32))
 s=budget.action(f);assert s['calls']==2
 budget.action(f,dict(op='pause',day=s['day'],revision=s['revision']))
 blocked(lambda:astra.decide('test',[{}],dict(cut='integer'),[d/'test.png']))
 budget.current.set(None)
 base=pc.location(d,d/'test.prproj')
 a.connect(base,d/'test.prproj','origin.1')
 a.connect(base,d/'test.prproj',opening=True)
 assert pc.record(base)['thread']=='origin.1'
 blocked(lambda:a.connect(base,d/'test.prproj','bad'))
 assert (d/'events').read_text().splitlines().count('prepare')==1
 a.configure('other',str(adapter))
 assert not a.status()['ok'] and not pc.record(base)
 blocked(lambda:astra.generate_image('no',5,5))
 a.configure('claude')
 def cli(args,**kw):
  if args[1]=='auth':return sp.CompletedProcess(args,0,b'')
  assert '--tools' in args and '--no-session-persistence' in args
  assert json.loads(kw['input'])['message']['content'][0]['type']=='image'
  return sp.CompletedProcess(args,0,b'{"type":"result","structured_output":{"rows":[{"id":0,"cut":1}]}}')
 (d/'test.png').write_bytes(b'test')
 with patch('shutil.which',return_value=str(d/'claude.exe')),patch('subprocess.run',side_effect=cli):
  assert a.status()['ok']
  assert astra.decide('test',[{}],dict(cut='integer'),[d/'test.png'])[0]['cut']==1
  blocked(lambda:a.require('chat'))
 assert not any('codex' in p.read_text('utf8').lower() for p in Path(__file__).parent.glob('*') if p.suffix in ('.html','.js'))
 print('PASS alternate install, adapter, images, decisions, quota pause, project identity, no fallback, Claude mock, panel labels')
