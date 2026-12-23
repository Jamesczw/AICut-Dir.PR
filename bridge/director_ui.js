// Native cuts are read only until an explicit, snapshot-bound commit.
function directorPanel(top,d,fileBtn){
 const origin=scope
 const wrap=el(top,'div',null);wrap.id='directorDesk'
 const key='director.input.'+origin
 let pref={}
 try{pref=JSON.parse(sessionStorage.getItem(key)||'{}')}catch(_){}
 const resume=el(wrap,'div',null);resume.className='deskResume'
 el(resume,'small',s.directorMode==='first'?'自主剪辑任务 · 请先完成导演粗剪，写入并回读后开放各制作窗口。':'制作窗口已开放 · 当前审批阶段')
 if(s.directorMode==='review')control(resume,'button',stages[s.actual]+'  ›',()=>switchStage(s.actual))
 const drafts=el(wrap,'article',null);drafts.className='deskDraft'
 const head=el(drafts,'div',null);head.className='deskRow'
 el(head,'b','导演剪辑记录')
 const recent=crSelect(head,[['','本序列暂无草稿']]);recent.setAttribute('aria-label','草稿记录')
 const summary=el(drafts,'small','正在读取草稿…'),stage=el(drafts,'div',null)
 summary.setAttribute('role','status')
 const stats=el(drafts,'small','')
 stats.style.cssText='display:block;color:#77e5cb;font-variant-numeric:tabular-nums'
 let ticker
 function measure(task){
  clearInterval(ticker)
  const mark=Date.now()
  function paint(){
   if(!valid()){clearInterval(ticker);return}
   const t=Math.floor((task.elapsed||0)+(busy?(Date.now()-mark)/1000:0))
   const fmt=n=>String(n).padStart(2,'0')
   stats.textContent='已用 '+[Math.floor(t/3600),Math.floor(t/60)%60,t%60].map(fmt).join(':')+' · 重试 '+(task.retries||0)+' 次'
  }
  paint();if(busy)ticker=setInterval(paint,1000)
 }
 const form=el(wrap,'article',null)
 function section(number,title){
  const line=el(form,'div',null);line.className='deskStep'
  el(line,'i',number);el(line,'b',title);return line
 }
 const src=section('01','脚本与素材')
 const upload=fileBtn(src,d.shots.length?'更换脚本':'＋ 上传脚本','script','.xlsx,.csv,.txt,.md,.docx,.pdf')
 if(!d.shots.length)upload.className='primary'
 if(d.shots.length&&s.directorMode==='review')control(src,'button','编辑分镜',()=>switchStage(1))
 el(form,'small',d.shots.length?(d.name||'当前项目')+' · '+d.shots.length+' 镜 · '+d.shots.filter(q=>q.pinned).length+' 镜手选':'先上传脚本，再指定原素材目录。')

 function menu(box,label,options){
  const field=el(box,'label',label)
  const input=crSelect(field,options)
  input.setAttribute('aria-label',label);return input
 }
 if(d.shots.length){
  const preview=el(form,'details',null);preview.open=!d.directorDraft;preview.style.cssText='max-height:310px;overflow:auto';el(preview,'summary','查看分镜 · '+new Set(d.shots.map(c=>c.parentId||c.id)).size+' 段 → '+d.shots.length+' 镜')
  for(const c of d.shots){
   const block=el(preview,'article',null)
   el(block,'strong',c.id+' · 原段 '+(c.parentId||c.sourceShot||c.id)+' ('+(c.part||1)+'/'+(c.parts||1)+') · '+c.dur.toFixed(2)+' 秒')
   el(block,'small',[c.role||c.aiRole,c.line,c.voice].filter(Boolean).join(' · ')||'无台词')
   el(block,'div',[c.scale,c.desc].filter(Boolean).join(' · '))
   el(block,'small',[c.move,c.transition,c.sfx,c.title].filter(Boolean).join(' / '))
  }
 }
 const script=menu(form,'剪辑依据',[['panel','当前分镜 · 保留手选素材和入点'],['original','原始脚本重剪 · 忽略面板修改']])
 script.options[1].disabled=!d.source
 if(d.source&&(d.referenceCut||d.directorDraft))script.value='original'
 if(d.source&&pref.source===d.source&&pref.applied===(d.directorDraft||'')&&['original','panel'].includes(pref.script))script.value=pref.script
 const folder=crInput(el(form,'label','本地原素材目录'),'粘贴本地素材文件夹路径（含子文件夹）')
 folder.value=(pref.baseFolder===d.sourceFolder?pref.folder:null)??d.sourceFolder??''
 section('02','导演要求')
 const note=el(form,'textarea',null);note.setAttribute('aria-label','导演要求')
 note.placeholder='描述节奏、必留台词、删减段落和转场。例如先听到地点再切外景，片尾保留原声。'
 note.rows=3;note.maxLength=2400;note.value=pref.note||''
 const pair=el(form,'div',null);pair.className='deskPair'
 const preserve=crCheck(form,'保留序列已有音轨，只改画面',pref.preserve===true)
 const cutMode=menu(form,'剪辑模式',[['quick','快速AI剪辑 · 编排完成直接铺排'],['focus','精细AI剪辑 · 一次重点检查'],['deep','深度AI剪辑 · 一次逐镜复核']])
 el(form,'small','快速模式优先铺排。对白快速匹配最多等 10 秒，口型存疑仅标记。写入后可手动修改或按需 AI 复核。')
 el(form,'small','先确认导演方案，再检索原素材并匹配包装、音乐和音效。未匹配的片段留位，疑点在预览后列出。')
 const timing=el(pair,'label','目标时长 · '+fpsLabel())
 const clock=crInput(timing,'留空自动 · 时:分:秒:帧');clock.id='cutDuration'
 clock.value=pref.adaptive?pref.time||'':''
 clock.onfocus=()=>clock.select()
 const options=el(form,'div',null);options.className='deskPair'
 const style=menu(options,'剪辑节奏',[['','自由节奏'],...(d.rhythms||[]).map(v=>[v.id,v.name])])
 if(Array.from(style.options).some(o=>o.value===pref.style))style.value=pref.style
 const model=el(options,'div',null);effortUI(model,11)
 function remember(){
  try{sessionStorage.setItem(key,JSON.stringify({folder:folder.value,baseFolder:d.sourceFolder,note:note.value,adaptive:true,preserve:preserve.checked,time:clock.value,baseTime:d.targetFrames,style:style.value,script:script.value,source:d.source,applied:d.directorDraft||''}))}catch(_){}
 }
 form.addEventListener('input',remember);form.addEventListener('change',remember)

 const controls=el(form,'div',null);controls.className='deskGo'
 const help=el(controls,'small','')
 const valid=()=>origin===scope&&wrap.isConnected
 let timer,active='',busy=false,autoKey=''
 function state(){
  start.disabled=busy||!d.shots.length
  upload.disabled=busy
  recent.disabled=busy
  for(const input of form.querySelectorAll('input,textarea,select'))input.disabled=busy

  manual.disabled=busy||s.directorMode!=='review'
  help.textContent=busy?'正在处理，请保持导演页打开和目标序列不变。':!d.shots.length?'请先上传脚本。':!folder.value.trim()?'可在方案确认时补填素材目录。':'引用原片写入当前序列，在 Premiere 节目监视器审片。'
 }
 folder.oninput=state
 const call=(op,extra={})=>creation('director'+op,extra)
 function error(e){clearInterval(ticker);summary.textContent=e.message;busy=false;autoKey='';state();if(e.message!=='已取消')drafts.scrollIntoView({block:'nearest'})}
 function issueBox(task){
  return new Promise(resolve=>{
   const body=openBox('素材需要选择 · '+task.issues.length+' 项')
   studioResolve=resolve
   const list=el(body,'div',null);list.style.cssText='max-height:180px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere'
   for(const issue of task.issues)el(list,'p',issue)
   el(body,'p','AI 继续：保留可用素材，缺镜以同长黑场占位，后续可手动补充或 AI 生成。'+(task.configMode==='sync'?'黑场对应的同期声为静音。':''))
   el(body,'p','人工介入：中断本次写入，保留草稿。补齐或核对素材后重新开始剪辑。')
   el(body,'small',task.label+' · '+task.lines[0]+' · 原有目标片段 '+task.occupied+' 段')
   for(const [label,value] of [['中断执行','stop'],['继续执行','go']]){
    const b=el($('bar'),'button',label)
    if(value==='go')b.className='primary'
    b.onclick=()=>{studioResolve=null;close();resolve(value)}
   }
  })
 }
 function technical(message,again){
  if(!valid()||!$('modal').hidden)return
  const body=openBox('剪辑任务需要处理')
  el(body,'p',message)
  el(body,'p',again?'请核对上方问题。解决后点继续执行。若已修改时间轴或脚本，请中断后重新开始。':'请检查源文件、工程连接或账号额度。已完成的任务记录会保留。')
  if(again)el($('bar'),'button','继续执行').onclick=()=>{close();again()}
  el($('bar'),'button','中断执行').onclick=()=>close()
 }
 function followLayers(id){
  const pending=async()=>{
   if(scope!==origin||!loginReady)return
   if(work||!$('modal').hidden){setTimeout(pending,1800);return}
   try{
    const p=await call('Polish',{key:id})
    if(scope!==origin)return
    if(p.state==='working'){setTimeout(pending,2400);return}
    say(p.message)
    const out=$('directorDesk')?.querySelector('[role=status]')
    if(out&&studioData?.directorDraft===id)out.textContent=p.message
   }catch(e){if(scope===origin)say('初剪已保留 · 附加轨未完成 · '+e.message)}
  }
  setTimeout(pending,1500)
 }
 async function write(task){
  if(!valid()||!task.native||task.state!=='ready')return
  if(!task.adaptive&&task.issues?.length){
   const choice=await issueBox(task)
   if(!valid()||active!==task.key)return
   if(choice==='stop'){await call('Interrupt',{key:task.key});await history();return}
   if(choice!=='go'){summary.textContent='等待选择 · 尚未写入';await show(task.key);return}
  }
  busy=true;state();measure(task);stage.textContent='';summary.textContent='正在写入原片与附加轨并回读剪点，请勿操作时间轴…'
  try{
   const result=await call('Apply',{key:task.key,confirm:true,replace:true,acceptIssues:!!task.issues?.length})
   clearInterval(ticker);if(!valid())return
   if(result.polish)followLayers(task.key)
   await load();say(result.message);document.querySelector('section').scrollTop=0
  }catch(e){
   error(e)
   if(valid()){
    control(stage,'button','查看当前任务',()=>show(task.key))
    technical(e.message,async()=>{try{const latest=await call('Get',{key:task.key});if(latest.state==='ready')await write(latest);else await show(task.key)}catch(err){error(err)}})
   }
  }
 }
 async function show(id){
  clearTimeout(timer);active=id
  const task=await call('Get',{key:id})
  if(!valid()||id!==active)return
  summary.textContent=task.message
  busy=task.state==='running'||task.state==='writing';state()
  stage.textContent='';measure(task)
  if(task.state==='error'&&autoKey===id){
   autoKey='';technical(task.message,task.resumable?async()=>{
    try{busy=true;state();await call('Resume',{key:id});autoKey=id;await show(id)}catch(e){error(e)}
   }:null)
  }
  if(task.dialogueSync){const sync=el(stage,'small',task.dialogueSync+' · 详见剪点与复核意见');sync.style.cssText='display:block;overflow-wrap:anywhere;color:#9fe4df'}
  if(task.audioNotice&&task.state!=='running')el(stage,'small','声音提示 · '+task.audioNotice)
  if(task.state==='applied'&&task.issues?.length)el(stage,'small','待补与存疑 · '+task.issues.join(' / '))
  if(task.state==='applied'&&task.hold)el(stage,'small','待核对 · '+task.hold)
  if(task.resumable){
   control(stage,'button','从断点续作',async()=>{
    try{
     if(!await studioConfirm('保留已完成步骤，从未完成的阶段继续。沿用原任务推理强度 '+task.effort+'，继续消耗账号额度。完成后请确认写入。'))return
     autoKey='';busy=true;state()
     await call('Resume',{key:id});await show(id)
    }catch(e){error(e)}
   })
  }
  if(task.state==='writing'){timer=setTimeout(()=>{if(valid())show(id).catch(error)},2000)}
  if(task.state==='running'){
   control(stage,'button','中止任务并保留断点',async()=>{autoKey='';try{const r=await call('Stop',{key:id});summary.textContent=r.message}catch(e){summary.textContent=e.message}})
   timer=setTimeout(()=>{if(valid())show(id).catch(error)},1600)
  }else if(task.state==='ready'||task.state==='applied'){
   if(!task.native){summary.textContent='旧版记录仅供存档，请重新发起原片剪辑。';return}
   if(task.state==='ready'){
    if(autoKey===id&&(task.adaptive||!task.hold||task.issues?.length)){
     if(work||!loginReady||!$('modal').hidden||(!task.adaptive&&task.issues?.length&&document.visibilityState==='hidden')){
      summary.textContent='编排完成 · 等待面板可用或返回面板处理提示'
      timer=setTimeout(()=>{if(valid()&&active===id)show(id).catch(error)},1400);return
     }
     autoKey='';await run(()=>write(task));return
    }
    if(!task.adaptive&&task.issues?.length)summary.textContent='有 '+task.issues.length+' 项需要选择 · 请处理素材问题'
    if(task.hold)summary.textContent='需人工检查 · '+task.hold
    autoKey=''
    control(stage,'button',!task.adaptive&&task.issues?.length?'处理素材问题':'确认写入原片',async()=>{
     if(!task.adaptive&&task.issues?.length){await write(task);return}
     if(await studioConfirm(task.label+' · '+task.lines[0]+'。覆盖 '+task.occupied+' 个目标片段及其效果，继续？'))await write(task)
    }).className='primary'
   }else{
    el(stage,'small',task.passed?'已同步制作窗口，请在节目监视器审片。':'已同步制作窗口。请在节目监视器查看待补与存疑片段。')
    if(task.key===d.directorDraft)control(stage,'button','按需 AI 复核一次',async()=>{
     try{
      const target=await consent('仅复核已铺画面，保留附加轨。',task.configMode,true)
      await launch('Revise',{key:task.key,target,feedback:'仅复核明确错配和动作衔接，保留其余剪点，给出一次修正草稿。'})
     }catch(e){error(e)}
    })
    control(stage,'button','定位到片头',()=>api('/seek',{time:0}))
   }
   control(stage,'button','剪点与复核意见',()=>reviewDraft(task))
  }
 }
 async function history(){
  const result=await call('History')
  if(!valid())return
  recent.innerHTML=''
  if(!result.tasks.length){
   el(recent,'option','暂无记录').value=''
   summary.textContent='写入后在 Premiere 节目监视器审片。'
   return
  }
  const states={ready:'待写入',running:'处理中',error:'中止',cancelled:'已停止',applied:'已写入',writing:'写入中'}
  for(const z of result.tasks)el(recent,'option',z.date+' · '+(states[z.state]||z.state)).value=z.key
  recent.value=autoKey||result.tasks[0].key
  await show(recent.value)
 }
 async function consent(detail,mode,reviewOnly=false){
  if(!valid())throw Error('已切换项目，请重新打开导演剪辑')
  const target=await call('Target')
  const lanes='V1 的 '+target.video+' 段'+(mode==='keep'?'，保留所有音轨':' 和 A1 的 '+target.audio+' 段')
  if(!await studioConfirm(target.label+'。'+detail+(reviewOnly?' 先生成草稿，确认写入后才覆盖 ':' 决策完成将自动覆盖 ')+lanes+(target.video||(mode!=='keep'&&target.audio)?'，原片段效果可能丢失。':'。')+(reviewOnly?'保留附加轨。':'按需铺排附加轨。')+'请保持本页打开。遇到需要决定的问题会弹窗。将通过本机 Codex 调用模型，按'+levels[strength()]+'消耗账号额度。发送脚本、文件名、创作要求、转写和抽帧缩略图。完整媒体留在本机。继续？'))throw Error('已取消')
  if(!valid())throw Error('当前序列已变动')
  return target.sig
 }
 async function launch(op,params){
  const result=await call(op,params)
  autoKey=op==='Revise'?'':result.key;busy=true;state();drafts.scrollIntoView({block:'nearest'})
  await history()
 }
 function confirmPlan(p){
  return new Promise(resolve=>{
   const body=openBox('AI 导演方案 · 确认后开始检索')
   studioResolve=resolve
   const done=x=>{studioResolve=null;close();resolve(x)}
   for(const [label,value] of [
    ['视频类型',p.category],['剪辑主导',p.lead],['整体节奏',p.rhythm],['声音策略',p.sound],
    ['预估时长',cutTimecode(p.estimate)+' · '+p.count+' 镜 · 依实际声音和动作调整']
   ]){
    const line=el(body,'div',null);line.style.cssText='margin:8px 0;overflow-wrap:anywhere;white-space:pre-wrap'
    const title=el(line,'strong',label+'　');title.style.color='#86e9cd'
    el(line,'span',value)
   }
   const path=crInput(el(body,'label','原素材目录'),'粘贴本机文件夹路径')
   path.value=folder.value
   const correction=el(el(body,'label','修改要求'),'textarea',null)
   correction.rows=3;correction.maxLength=1600;correction.style.width='100%'
   correction.placeholder='例如：开头保留现场声，中段增加 10 秒纯音乐快剪'
   el(body,'small',p.label+' · 当前序列将覆盖 V1 的 '+p.video+' 段'+(preserve.checked?'，保留原音轨。':'，有主声音时覆盖 A1 的 '+p.audio+' 段。')+'原片段效果可能丢失。上层轨道只用空位。确认后按 '+levels[strength()]+' 调用 Codex 处理文件名、转写、缩略图和声学特征，完整媒体留在本机。请保持本页打开。')
   const revise=el($('bar'),'button','重新调整方案')
   const go=el($('bar'),'button','确认开始剪辑');go.className='primary'
   function sync(){revise.disabled=!correction.value.trim();go.disabled=!!correction.value.trim()||!path.value.trim()}
   correction.oninput=path.oninput=sync;sync()
   revise.onclick=()=>{folder.value=path.value;remember();done({revision:correction.value.trim()})}
   go.onclick=()=>{if(correction.value.trim()||!path.value.trim())return;folder.value=path.value;remember();done({folder:folder.value.trim()})}
  })
 }
 const start=control(controls,'button','查看 AI 导演方案',async()=>{
  try{
   await studioFlush()
   if(!astraAllowed)await authorizeAstra()
   const frames=clock.value.trim()?cutFrames(clock.value):0
   const params={mode:cutMode.value,graphics:true,score:!preserve.checked,preserve:preserve.checked,original:script.value==='original',request:note.value,frames,style:style.value}
   remember();busy=true;state();clearTimeout(timer)
   let revision=''
   while(valid()){
    summary.textContent='正在分析脚本与节奏 · 尚未检索素材'
    help.textContent=summary.textContent
    measure({elapsed:0})
    const p=await call('Proposal',{...params,revision})
    clearInterval(ticker)
    if(!valid())return
    summary.textContent='等待方案确认 · 尚未检索'
    const choice=await confirmPlan(p)
    if(!valid())return
    if(!choice){busy=false;state();summary.textContent='方案未确认 · 未开始检索';return}
    if(choice.revision){revision=choice.revision;continue}
    await launch('Start',{...params,proposal:p.token,confirmed:true,folder:choice.folder,target:p.sig})
    return
   }
  }catch(e){error(e);if(e.message!=='已取消')technical(e.message)}
 });start.className='primary';start.id='directorProposal'
 const handoff=el(wrap,'div',null);handoff.className='manualHandoff'
 const manual=control(handoff,'button','确认进入人工精修',async()=>{
  if(busy||s.directorMode!=='review')return
  if(!await studioConfirm(s.project+' 所在的整个工程将永久关闭 Codex 导演。新建序列、重连或重启均不会解锁。人工手动修改无法同步回 Codex 导演台。仅新建工程能再次使用导演。确认进入人工精修？'))return
  if(!valid())throw Error('当前序列已变动')
  const r=await call('Manual',{scope:origin,confirm:true})
  phase=5;await load();say(r.message);document.querySelector('section').scrollTop=0
 })
 el(handoff,'small','点击后可人工手动剪辑，人工手动修改无法同步回codex导演台。')
 el(handoff,'small','本工程全部序列将永久退出导演模式，仅新建工程可重新使用。')
 state()
 recent.onchange=()=>{if(recent.value)run(()=>show(recent.value).catch(error))}
 history().catch(error)
 async function reviewDraft(task){
  const body=openBox('原片剪点 · '+task.label)
  el(body,'p',task.lines[0])
  el(body,'small','节目监视器显示当前时间轴，历史记录仅供比对。音画与口型请在 Premiere 中复核。')
  for(const txt of task.lines.slice(1)){
   if(task.key===d.directorDraft&&/^\d+ · /.test(txt)){
    const line=control(body,'button',txt,()=>api('/seek',{time:cutFrames(txt.split(' · ')[2].split('–')[0])/fps()}))
    line.style.cssText='display:block;width:100%;text-align:left;margin:4px 0'
   }else el(body,'p',txt)
  }
  if(task.state!=='applied'||task.key!==d.directorDraft)return
  const feedback=el(body,'textarea',null);feedback.rows=3;feedback.maxLength=1600;feedback.style.width='100%'
  feedback.placeholder='只调整画面。调整声音或增删段落，请修改导演要求并重新剪辑。'
  control($('bar'),'button','按意见返修画面',async()=>{
   const text=feedback.value.trim();if(!text)throw Error('请填写返修意见')
   close()
   try{
    const target=await consent('保留原录音编排，返修画面。',task.configMode,true)
    await launch('Revise',{key:task.key,feedback:text,target})
   }catch(e){error(e)}
  })
 }
}
