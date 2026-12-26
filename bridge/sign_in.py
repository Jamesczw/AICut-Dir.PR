import agent_host as host_agent
"""Browser sign-in broker. Codex owns OAuth, the loopback callback and all credentials."""
import os,subprocess as sp,tempfile,threading,time,msvcrt
from pathlib import Path
import astra

def claim():
 # Serialize the installer, web review and CEP windows for this Windows user.
 directory=Path(os.environ['LOCALAPPDATA'])/'AIcutDirector'
 directory.mkdir(exist_ok=True,parents=True)
 f=(directory/'browser-login.lock').open('a+b')
 try:
  f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  return f
 except OSError:
  f.close();return None

def launch():
 with tempfile.TemporaryDirectory(prefix='aicut-auth-') as tmp:
  exe,env,kind=astra.session(tmp)
  if kind!='signed_out':return None
  Path(env['CODEX_HOME']).mkdir(parents=True,exist_ok=True)
  # Fixed invocation. No shell, caller-supplied URL, auth code or redirected OAuth output.
  return sp.Popen([exe,'login'],env=env,cwd=Path(env['CODEX_HOME']).parent,
      stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW)

def response(state,text):return dict(ok=state=='ready',state=state,message=text)
class Gate:
 def __init__(self):
  self.lock=threading.RLock();self.cached=None;self.checked=0
  self.proc=None;self.attempted=False;self.external=False;self.started=0
 def invalidate(self):
  if host_agent.external():host_agent.status(True)
  with self.lock:self.cached=None
 def status(self,fresh=False):
  with self.lock:
   now=time.monotonic()
   if fresh or not self.cached or now-self.checked>(8 if self.cached['ok'] else 1.5):
    self.cached=astra.account();self.checked=time.monotonic()
   if self.cached['ok']:
    self.attempted=self.external=False
    return self.cached
   if self.cached['state']!='signed_out':return self.cached
   if self.proc and self.proc.poll() is None:
    return response('pending','请在系统浏览器中完成 Agent 登录。完成后此页面会自动解锁。')
   if self.external:
    token=claim()
    if token is None:return response('pending','另一窗口已发起登录，完成后将自动继续。')
    token.close();self.external=False
   if self.attempted:return response('retry','登录尚未完成，请重新打开登录网页或检测登录状态。')
   return self.cached
 def _watch(self,proc,token):
  try:
   try:proc.wait(timeout=300)
   except sp.TimeoutExpired:
    proc.terminate();proc.wait(timeout=5)
  except (OSError,sp.TimeoutExpired):pass
  finally:
   token.close()
   with self.lock:
    if self.proc is proc:self.proc=None;self.cached=None
 def start(self,retry=False):
  if host_agent.external():return host_agent.status(True)
  with self.lock:
   st=self.status(fresh=True)
   if st['ok'] or st['state'] in ('missing','error'):return st
   if self.attempted and not retry:return st
   if self.proc:
    if not retry or time.monotonic()-self.started<5:return st
    try:
     if self.proc.poll() is None:self.proc.terminate()
     self.proc.wait(timeout=3)
    except (OSError,sp.TimeoutExpired):return st
    self.proc=None
   self.attempted=True
   try:token=claim()
   except OSError:return response('error','无法访问本机登录工作目录，请检查当前用户权限。')
   if token is None:
    self.external=True
    return response('pending','已打开登录流程，请在浏览器中完成授权。')
   self.external=False
   try:self.proc=launch()
   except (ValueError,OSError,RuntimeError):
    token.close();return response('retry','未能打开登录页，请检查默认浏览器或在本机 Agent 中登录。')
   if self.proc is None:
    token.close();return self.status(fresh=True)
   self.started=time.monotonic()
   threading.Thread(target=self._watch,args=(self.proc,token),daemon=True).start()
   return self.status()
 def require_install_login(self):
  if host_agent.external():
   s=host_agent.status(True)
   if not s['ok']:raise RuntimeError(s['message'])
   print('Agent 接入通过',host_agent.config['name'],s['capabilities']);return
  state=self.start(retry=True)
  if state['state']=='pending':
   print('请在默认浏览器中使用 ChatGPT 登录。完成后将自动继续安装。',flush=True)
   deadline=time.monotonic()+310
   while state['state']=='pending' and time.monotonic()<deadline:
    time.sleep(2);state=self.status(fresh=True)
  if not state['ok']:raise RuntimeError(state['message']+' 如已关闭网页，请重新运行安装程序。')
  print('已通过本机 ChatGPT 登录检查。',flush=True)

gate=Gate()
