import agent_host as host_agent
import director_gate,budget,project_chat
from clockrate import fps,samples,dims,rate
import direct,studio,subprocess
import sound
import json,time,uuid,threading,sys,os,secrets,webbrowser,re
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from mcp import root,status,invoke
from workflow import Flow,EXT
D=root()
meta=json.loads((D/'tracks.json').read_text(encoding='utf8'))
R=Path(meta['review'])
import contexts,astra,runpy
from sign_in import gate as login
baseflow=Flow(D,meta)
order=runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/director.py'))['ORDER']
notes=D/'feedback.jsonl';lock=threading.Lock()
port=int(sys.argv[1]) if len(sys.argv)>1 else 18719
host='127.0.0.1:'+str(port);origin='http://'+host
nonce=secrets.token_hex(24)
panel_token=secrets.token_hex(32)
probe=None
import hashlib
binding=hashlib.sha256(str(D.resolve()).encode()).hexdigest()
def page():
 base=(R/'时间轴.html').read_text(encoding='utf8')
 ui=Path(__file__).with_name('desk.html').read_text(encoding='utf-8-sig')
 css,js=ui.split('<!--script-->')
 assert '</article></main>' in base and 'const data=' in base
 return base.replace('</article></main>','</article>'+css+'</main>').replace('</html>',js+'</html>').replace('@@TOKEN@@',nonce).replace('@@BINDING@@',binding).replace('包装审片','审片台').replace('只读预览','本机工作台').replace("window.onkeydown=e=>{","window.onkeydown=e=>{if(e.target.closest('textarea,input,[contenteditable]'))return;").replace("b.innerHTML=","b.innerHTML=").encode()
class H(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def send(self,data,kind='application/json',code=200):
  if isinstance(data,dict) and isinstance(data.get('error'),str):
   data=dict(data,error=data['error'].replace('Codex','Agent').replace('codex.exe','Agent CLI'))
  if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
  self.send_response(code);self.send_header('Content-Type',kind+'; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');panel=self.path in ('/panel','/timeline');
  if not panel:self.send_header('X-Frame-Options','DENY')
  self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; frame-ancestors "+("file: 'self'" if panel else "'none'")+"; base-uri 'none'");self.end_headers();self.wfile.write(data)
 def workspace(self):
  scope=self.headers.get('X-Scope','')
  if scope:return contexts.resolve(baseflow,scope)
  return baseflow
 def do_GET(self):
  if self.headers.get('Host')!=host:return self.send_error(403)
  if self.path=='/health':return self.send(dict(service='AI-Cut-Director',displayName='AiDir.Cut studioPR',panelRevision='desk-29'))
  try:
   if self.path in ('/account','/session','/panel','/'):return self.get(baseflow)
   if not login.status()['ok']:return self.send(dict(error='请先连接当前 Agent',login=True),code=401)
   if self.path=='/active':
    info=contexts.info()
    w=contexts.cache.get(info['scope'])
    if w:info['chat']=project_chat.status(w)
    return self.send(info)
   flow=self.workspace()
   return self.get(flow)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception as e:return self.send(dict(error=str(e)),code=409)
 def get(self,flow):
  if self.path=='/motion-progress' and getattr(flow,'scope',None):
   import motion
   return self.send(dict(step=motion.progress.get(flow.scope,'')))
  if self.path=='/usage':return self.send(dict(budget.action(budget.bind(flow)),external=host_agent.external()))
  if self.path=='/account':
   if self.headers.get('X-Director')!='panel' or self.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':return self.send(dict(error='请从本机面板进入'),code=403)
   return self.send(login.status(fresh=True))
  if self.path=='/session':
   if self.headers.get('X-Director')!='panel' or self.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':return self.send({'error':'请在本机审片台重连'},code=403)
   if D!=root():return self.send({'error':'绑定已变更，请重启审片服务'},code=409)
   return self.send(dict(binding=binding,token=panel_token))
  if self.path in ('/','/panel'):
   h=Path(__file__).with_name('workflow.html').read_text(encoding='utf-8-sig').replace('@@TOKEN@@',nonce).replace('@@BINDING@@',binding)
   h=h.replace('/* CHAT_LOGIN */',Path(__file__).with_name('account.js').read_text(encoding='utf-8-sig'))
   h=h.replace('<div id="story">',Path(__file__).with_name('audio.html').read_text(encoding='utf8')+'<div id="story">').replace('run(load);setInterval',Path(__file__).with_name('audio.js').read_text(encoding='utf8')+'\nrun(load);setInterval')
   h=h.replace('<div id="stageForm"',Path(__file__).with_name('studio.html').read_text(encoding='utf8')+'<div id="stageForm"').replace('run(load);setInterval',Path(__file__).with_name('studio.js').read_text(encoding='utf8')+'\nrun(load);setInterval')
   h=h.replace('run(load);setInterval',Path(__file__).with_name('animation.js').read_text(encoding='utf-8-sig')+'\nrun(load);setInterval')
   h=h.replace('run(load);setInterval',Path(__file__).with_name('director_ui.js').read_text(encoding='utf-8-sig')+'\nrun(load);setInterval')
   h=h.replace('run(load);setInterval',Path(__file__).with_name('creative.js').read_text(encoding='utf-8-sig')+'\n'+Path(__file__).with_name('shot_media.js').read_text(encoding='utf-8-sig')+'\n'+Path(__file__).with_name('relay.js').read_text(encoding='utf-8-sig')+'\nrun(load);setInterval')
   h=h.replace('run(load);setInterval',"run(observe);setInterval(()=>observe().catch(e=>say(e.message)),1300);setInterval")
   h=h.replace('/* EDITABLE_PROJECTS */',Path(__file__).with_name('editable.js').read_text('utf8'))
   return self.send(h.replace('@@ORDER@@',json.dumps(order)).encode(),'text/html')
  if self.path=='/timeline':return self.send(page().replace(b'<header>',b'<header><a href="/panel">\xe2\x86\x90 AiDir.Cut</a>'),'text/html')
  if self.path=='/sound':
   try:
    with lock:return self.send(sound.view(flow))
   except Exception as e:return self.send(dict(error=str(e)),code=400)
  if self.path=='/flow':
   with lock:
    if flow is not baseflow:contexts.refresh(flow)
    return self.send(dict(flow.state(),directorMode=director_gate.mode(flow),externalMedia=director_gate.external_media(flow),connected=status()['connected'] and root()==D,scope=getattr(flow,'scope','')))
  if self.path=='/check-panel':return self.send(dict(last=probe))
  if self.path=='/caption-progress':return self.send(direct.caption_status(flow))
  if self.path=='/audio-progress':return self.send(sound.scan_status(flow))
  if self.path=='/studio-progress':return self.send(studio.split_status(flow))
  if self.path=='/pulse':
   return self.send(dict(directorMode=director_gate.mode(flow),version=flow.ledger()['version'],status=flow.ledger()['state'],count=len(flow.events()),connected=status()['connected'] and root()==D))
  if self.path=='/state':
   with lock:return self.send(dict(notes=invoke('feedback'),panel=status() if D==root() else {'connected':False}))
  if self.path.startswith('/media/'):
   parts=self.path.split('/')
   if len(parts)==4:flow=contexts.resolve(baseflow,parts[2])
   f=flow.files.get(parts[-1])
  elif self.path.startswith('/review.mp4?'):
   flow=contexts.resolve(baseflow,self.path.split('?',1)[1]);f=flow.video/'review.mp4'
  else:f=R/'review.mp4' if self.path=='/review.mp4' else None
  if not f or not f.is_file():return self.send_error(404)
  n=f.stat().st_size
  m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''));a=int(m[1]) if m else 0;b=min(n-1,int(m[2])) if m and m[2] else n-1
  if a>b:return self.send_error(416)
  self.send_response(206 if m else 200)
  if m:self.send_header('Content-Range',f'bytes {a}-{b}/{n}')
  self.send_header('Accept-Ranges','bytes');self.send_header('Content-Type',EXT[f.suffix.lower()]);self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(b-a+1));self.end_headers()
  try:
   with f.open('rb') as fp:
    fp.seek(a)
    while a<=b:
     chunk=fp.read(min(b-a+1,262144))
     if not chunk:break
     self.wfile.write(chunk);a+=len(chunk)
  except (ConnectionError,OSError):pass
 def do_POST(self):
  global probe
  src=self.headers.get('Origin','')
  site=self.headers.get('Sec-Fetch-Site','')
  key=self.headers.get('X-Review','')
  panel=(src in ('','null','file://','file:') and site in ('','same-origin') and key==panel_token)
  if self.headers.get('Host')!=host or (src!=origin and not panel):return self.send({'error':'请求来源不匹配，请从本机审片台进入'},code=403)
  if D!=root():return self.send({'error':'绑定项目变化，请重启审片服务'},code=409)
  if key not in (nonce,panel_token):return self.send({'error':'服务已重启，请点击扩展顶部的重连后再确认'},code=403)
  try:
   size=int(self.headers['Content-Length'])
   if self.path=='/environment':
    import environment
    if key!=panel_token or self.headers.get('X-Director')!='panel' or not 0<size<100:raise ValueError('请在本机工作台操作')
    action=json.loads(self.rfile.read(size)).get('action')
    if host_agent.external():
     return self.send(dict(host_agent.status(True),source='当前 Agent',components=environment.audit(baseflow.tools)))
    if action=='choose':environment.choose()
    elif action!='scan':raise ValueError('无效操作')
    environment.reset();login.invalidate()
    state=login.status(fresh=True)
    return self.send(dict(state,source=environment.source,components=environment.audit(baseflow.tools)))
   if self.path=='/account/login':
    if key!=panel_token or self.headers.get('X-Director')!='panel' or site not in ('','same-origin') or not 0<size<=100:
     return self.send(dict(error='请从本机面板进入'),code=403)
    req=json.loads(self.rfile.read(size))
    if req not in ({'action':'auto'},{'action':'retry'}):raise ValueError('登录请求无效')
    return self.send(login.start(req['action']=='retry'))
   studio_request=None
   if self.path=='/studio':
    if not 0<size<2000000:raise ValueError('请求过大')
    studio_request=json.loads(self.rfile.read(size))
   if self.path in ('/relay','/creative','/motion'):
    if key!=panel_token or not 0<size<16000:raise ValueError('请在当前序列的 Premiere 面板内操作')
    studio_request=json.loads(self.rfile.read(size))
   readonly=isinstance(studio_request,dict) and (self.path,studio_request.get('op')) in (('/studio','get'),('/relay','sync'),('/creative','directorGet'),('/creative','directorHistory'))
   if not login.status(fresh=not readonly)['ok']:return self.send(dict(error='请先连接当前 Agent',login=True),code=401)
   flow=self.workspace()
   meta=flow.meta;notes=flow.log
   meter=budget.bind(flow)
   if self.path=='/voice-stop':
    if key!=panel_token or flow is baseflow or not 0<size<128:raise ValueError('无效任务')
    import voice_pool
    return self.send(voice_pool.stop(flow,json.loads(self.rfile.read(size)).get('job')))
   if self.path=='/split-stop':
    task=studio.split_task
    if key!=panel_token or flow is baseflow or not 0<size<256 or not task or task['scope']!=flow.scope or json.loads(self.rfile.read(size)).get('job')!=task['job']:raise ValueError('拆镜任务已结束或序列已切换')
    task['stop'].set()
    return self.send(dict(message='正在中止拆镜，保留已完成批次'))
   if self.path=='/editable':
    if key!=panel_token or flow is baseflow or not 0<size<1450000:raise ValueError('请从当前序列打开代码视频，表格限 1 MB')
    import editable
    req=json.loads(self.rfile.read(size))
    director_gate.allow(flow,'/open-remotion','open')
    if req.get('op')=='new' and req.get('cine'):astra.select('low')
    if req.get('op')=='refine':astra.select('low')
    if req.get('op') in ('apply','update','eventRetry'):
     with lock,studio.lock:return self.send(editable.execute(flow,req))
    return self.send(editable.execute(flow,req))
   if self.path=='/project-chat':
    if key!=panel_token or flow is baseflow or not 0<size<120 or json.loads(self.rfile.read(size))!={'op':'open'}:
     raise ValueError('请从当前工程序列打开工程对话')
    return self.send(project_chat.open_for(flow))
   if self.path=='/visual-memory':
    import visual_memory
    if key!=panel_token or flow is baseflow or not 0<size<8000:raise ValueError('请连接本机工程')
    with lock:return self.send(visual_memory.manage(flow,json.loads(self.rfile.read(size))))
   if self.path=='/usage':
    if key!=panel_token or flow is baseflow or not 0<size<1000:raise ValueError('请在工程面板内操作')
    return self.send(dict(budget.action(meter,json.loads(self.rfile.read(size))),external=host_agent.external()))
   if self.path=='/relay' and studio_request.get('op') in ('open','reserve','audioOpen','audioScan'):budget.check_open()
   if self.path!='/decision':
    op=studio_request.get('op') if isinstance(studio_request,dict) else self.headers.get('X-Action')
    director_gate.allow(flow,self.path,op)
   if self.path=='/reference-cut':
    import reference_cut
    if key!=panel_token or flow is baseflow:raise ValueError('请从当前序列操作')
    if not reference_cut.gate.acquire(False):raise ValueError('已有参考分析任务')
    try:
     astra.select('low')
     return self.send(reference_cut.handle(flow,self,size))
    finally:reference_cut.gate.release()
   if self.path=='/open-remotion':
    if key!=panel_token or flow is baseflow or not 0<size<128 or json.loads(self.rfile.read(size))!={'op':'open'}:raise ValueError('请使用本机面板')
    return self.send(__import__('studio_launch').launch(flow))
   if self.path=='/linked-caption':
    if key!=panel_token or flow is baseflow or not 0<size<1000:raise ValueError('请连接当前序列')
    with lock,studio.lock:return self.send(__import__('continuity').caption(flow,json.loads(self.rfile.read(size))))
   if self.path=='/variant':
    import variants
    if key!=panel_token or flow is baseflow or not 0<size<16000:raise ValueError('请在当前序列中操作')
    data=json.loads(self.rfile.read(size))
    with lock,studio.lock:return self.send(variants.create(flow,data,baseflow))
   def strength(x):
    op=x.get('op')
    adjustable=(self.path=='/motion' and op=='render') or (self.path=='/studio' and op in ('search','supplement','cut','generate'))
    astra.select(self.headers.get('X-Effort','low') if adjustable else 'low')
   if self.path=='/relay':
    import relay
    if flow is baseflow:raise ValueError('请连接已保存的当前序列')
    with lock,studio.lock:return self.send(relay.execute(flow,studio_request))
   if self.path=='/creative':
    import creative
    if key!=panel_token or flow is baseflow or not 0<size<16000:raise ValueError('请在已连接的 Premiere 扩展内操作')
    x=studio_request
    astra.select(self.headers.get('X-Effort','low') if x.get('op') in ('rough','speech','prompt','clip','conform','directorStart','directorProposal','directorRevise') else 'low')
    with lock,studio.lock:return self.send(creative.execute(flow,x))
   if self.path=='/ime':
    if key!=panel_token or not 0<size<=100000:raise ValueError('输入请求无效')
    data=json.loads(self.rfile.read(size))
    if not isinstance(data.get('value'),str):raise ValueError('请输入文字')
    import environment
    native=Path(sys.executable).parents[1]/'native/powershell/pwsh.exe'
    cmd=[str(native if native.is_file() else environment.ps),'-NoProfile','-NonInteractive','-STA','-File',str(Path(__file__).with_name('ime.ps1'))]
    res=subprocess.run(cmd,input=json.dumps(data).encode('ascii'),capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=1800)
    if res.returncode:raise ValueError('Windows 输入窗口未能打开，请检查本机脚本运行权限')
    return self.send(json.loads(res.stdout.decode('utf-8-sig')))
   if self.path in ('/motion-ref','/motion'):
    import motion
    if key!=panel_token:raise ValueError('请从本机面板进入')
    if not motion.lock.acquire(False):raise ValueError('动画任务进行中，请稍候')
    try:
     if self.path=='/motion-ref':return self.send(motion.upload(flow,self,size))
     if not 0<size<16000:raise ValueError('动画参数过长')
     x=studio_request;strength(x)
     with lock:return self.send(motion.execute(flow,x))
    finally:
     motion.progress.pop(getattr(flow,'scope',None),None)
     motion.lock.release()
   if self.path=='/studio-upload':
    with studio.lock:return self.send(studio.upload(flow,self,size))
   if self.path=='/studio':
    x=studio_request
    if (str(x.get('op')).startswith('voice') or x.get('op') in ('voice','voicePlace','retryPartial','supplement','appendAt','trimShot','adviseShot','composeBrief')) and (key!=panel_token or flow is baseflow):raise ValueError('请在当前序列的 Premiere 扩展中操作')
    strength(x)
    if x.get('op') in ['script','voiceFile','batch','reference'] or 'file' in x:raise ValueError('请使用上传按钮')
    with studio.lock:return self.send(studio.action(flow,x))
   if self.path=='/sound-upload':
    with lock:return self.send(sound.upload(flow,self,size))
   if self.path=='/upload':
    with lock:return self.send(flow.upload(self,size))
   if not 0<size<=20000:raise ValueError('size')
   x=json.loads(self.rfile.read(size))
   if self.path=='/finish':
    import finish
    if key!=panel_token:raise ValueError('请从本机面板确认')
    with lock,studio.lock:
     try:return self.send(finish.handle(flow,x))
     finally:studio.progress=''
   with lock:
    if self.path=='/sound':return self.send(sound.apply(flow,x))
    if self.path=='/panel-edit':return self.send(flow.update_panel(x))
    if self.path=='/direct':return self.send(direct.apply(flow,x))
    if self.path=='/record':return self.send(flow.record(x))
    if self.path=='/decision' and x.get('action')=='check':
     flow.active(x['version'])
     probe=dict(embedded=x.get('embedded'),version=x['version'],origin=src or 'missing',site=site,at=time.time())
     return self.send(dict(ok=True))
    if self.path=='/decision':
     director_gate.allow(flow,self.path,x.get('action'))
     with studio.lock:return self.send(flow.decide(x))
    if self.path=='/seek':
     if flow is baseflow and contexts.info()['scope']:raise ValueError('请在当前序列工作台定位')
     t=float(x['time'])
     if not 0<=t<meta['frames']/fps():raise ValueError('time')
     return self.send({'position':invoke('seek',t).splitlines()[0].split('\t')[3]})
    if self.path!='/note':return self.send({'error':'接口未找到，请重连工作台'},code=404)
    if x.get('ref'):
     if not any(k.get('id')==x['ref'] for k in flow.events()):raise ValueError('unknown comment')
     rec=dict(ref=x['ref'],done=bool(x['done']))
    else:
     frame=int(x['frame']);txt=str(x['text']).strip()
     if not 0<=frame<meta['frames'] or not txt or len(txt)>2000:raise ValueError('invalid note')
     clip=next(c for c in meta['video'][0] if c[1]<=frame<c[2])
     rec=dict(id=uuid.uuid4().hex,frame=frame,clip=clip[0],kind=str(x['kind'])[:12],text=txt)
    rec.update(version=meta['name'],at=time.strftime('%Y-%m-%d %H:%M:%S'))
    with notes.open('a',encoding='utf8') as f:f.write(json.dumps(rec,ensure_ascii=False)+'\n')
    return self.send(rec)
  except Exception as e:return self.send(dict(error=str(e)),code=400)
if __name__=='__main__':
 try:server=ThreadingHTTPServer(('127.0.0.1',port),H)
 except OSError:
  if '--open' in sys.argv:webbrowser.open(origin)
  raise
 if '--open' in sys.argv:webbrowser.open(origin)
 server.serve_forever()
