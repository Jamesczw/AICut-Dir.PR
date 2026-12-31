function cutTimecode(frames){
 return [Math.floor(frames/(3600*nominal())),Math.floor(frames/(60*nominal()))%60,Math.floor(frames/nominal())%60,frames%nominal()].map(v=>String(v).padStart(2,'0')).join(':')
}
function cutFrames(value){
 let t=value.trim().replace(/：/g,':')
 if(/^\d{8}$/.test(t))t=t.match(/../g).join(':')
 if(!/^\d{2}:[0-5]\d:[0-5]\d:\d\d$/.test(t))throw Error('请输入 时:分:秒:帧，如 00:00:08:09。分钟和秒为 00–59，帧数须小于当前标称帧率。')
 let [h,m,s,f]=t.split(':').map(Number)
 if(f>=nominal())throw Error('帧必须小于 '+nominal())
 return ((h*60+m)*60+s)*nominal()+f
}
let voiceFocus='',voiceAll=false,voiceFilter='',voiceQuery='',voicePrefs={},selectedActor='',studioResolve=null
function studioConfirm(message){
 return new Promise(resolve=>{
  studioResolve=resolve
  el(openBox('确认当前序列操作'),'p',message)
  let b=el($('bar'),'button','确认执行');b.className='primary';b.onclick=()=>{studioResolve=null;close();resolve(true)}
 })
}
let studioData,studioIndex=0,studioDirty=false,studioBusy=false
const productionPages=[1,2,3,5,6,10,11],studioCue=new Map()
function statusStudio(t){
 if($('studioMsg'))text('studioMsg',t)
 if($('voiceProgress'))text('voiceProgress',t)
 if($('sampleStatus')&&samplePending)text('sampleStatus',t)
}
let samplePending=false
let astraAllowed=false
async function authorizeAstra(level='low'){
 if(level!=='low'&&!await studioConfirm('本次使用 Agent · '+levels[level]+'，可能消耗更多额度和时间。继续？'))throw Error('已取消')
 if(!astraAllowed)astraAllowed=await studioConfirm('本次面板会话中，AI 操作将通过当前 Agent 调用已连接的模型（默认轻度，其他强度另行确认），消耗模型额度。按操作发送分镜文本、字幕转写、相关术语、生成要求、候选与剪辑缩略图、音频文件名、声学特征及时间信息。完整视频和音频留在本机。是否允许？')
 if(!astraAllowed)throw Error('未启用 Agent，已取消本次操作')
}
async function studioCall(op,extra={},file=null){
 if(['script','voice','search','supplement','cut','pack','generate'].includes(op)&&!extra.local){
  const level=['search','supplement','cut','generate'].includes(op)?strength():'low';await authorizeAstra(level);statusStudio('Agent · '+levels[level]+' · 正在处理，请勿切换序列…')
 }
 let body={op,version:s.version,rev:studioData?.rev,index:studioIndex,...extra}
 let out=file?await api('/studio-upload',file,{'X-Action':op,'X-Target':extra.target||'','X-Index':body.index,'X-Name':encodeURIComponent(file.name),'X-Rev':body.rev,'X-Version':encodeURIComponent(s.version)}):await api('/studio',body)
 studioData=out;return out
}
async function studioFlush(){
 if(!studioDirty)return
 let fields={},style=$('voiceStyle')?.value
 for(let a of $('studio').querySelectorAll('[data-field]'))fields[a.dataset.field]=a.value
 let changes=Array.from($('studio').querySelectorAll('[data-turn]')).map(p=>({key:p.dataset.turn,text:p.querySelector('.words').value,note:p.querySelector('.direction').value,roles:p.querySelector('.who').value}))
 const clock=$('cutDuration')
 const timing=clock?.dataset.changed?{targetFrames:readDuration(clock,studioData)}:{}
 await studioCall('save',{fields,style,changes,...timing})
 if(clock)delete clock.dataset.changed
 if($('scriptEstimate'))$('scriptEstimate').textContent=estimateLabel(studioData)
 studioDirty=false;statusStudio('编辑已保存')
}
async function studioPage(){
 let on=productionPages.includes(s.phase)
 $('studio').hidden=!on;document.documentElement.classList.toggle('studioMode',on)
 if([2,5,10].includes(s.phase))studioLastPick=''
 if(!on){
  clear('studio')
  if(s.phase===8){
   $('titleDesignHost')?.remove()
   await studioCall('get')
   let select=$('scriptTitles')
   if(!select){select=document.createElement('select');select.id='scriptTitles';select.style.cssText='display:block;width:100%;margin:8px 0';$('titleCopy').before(select)}
   select.textContent='';el(select,'option','选择分镜花字文案（非必选）').value=''
   for(let shot of studioData.shots)if(shot.title)el(select,'option',shot.id+' · '+shot.title).value=shot.title
   select.onchange=()=>{if(select.value){$('titleCopy').value=select.value.slice(0,200);$('titleCopy').dispatchEvent(new Event('input'))}}
  }
  return
 }
 $('memo').hidden=$('memo').previousElementSibling.hidden=true
 $('footer').hidden=s.actual!==s.phase
 $('status').hidden=true
 await studioCall('get',{voiceDesk:embedded&&s.phase===2,readTimeline:embedded&&[3,5].includes(s.phase)});studioIndex=Math.max(0,Math.min(studioIndex,studioData.shots.length-1));drawStudio()
}
async function studioJob(fn,msg='正在处理…'){
 if(studioBusy||work)return
 studioBusy=work=true
 let timer,stopButton,polling=false,finished=false
 const started=Date.now()
 try{
  await studioFlush();statusStudio(msg);(samplePending?$('sampleStatus'):$('studioMsg'))?.scrollIntoView({block:'nearest'})
  $('studio').querySelectorAll('button,textarea,select,input').forEach(e=>{if(!e.disabled){e.disabled=true;e.dataset.waiting=1}})
  timer=setInterval(async()=>{
   if(polling)return
   polling=true
   try{
    let p=await api('/studio-progress')
    if(finished||!studioBusy)return
    if(p.voiceJob&&!stopButton){
     stopButton=el($('voiceProgress')?.parentElement||$('studioMsg').parentElement,'button','中止任务')
     stopButton.onclick=async()=>{try{statusStudio((await api('/voice-stop',{job:p.voiceJob})).message);stopButton.disabled=true}catch(e){statusStudio(e.message)}}
    }
    if(p.job&&msg==='正在解析脚本…'){
     statusStudio(p.text+' · 本批 '+p.batchElapsed+' 秒 · 累计 '+p.elapsed+' 秒')
     if(!stopButton){
      stopButton=el($('studioMsg').parentElement,'button','中止拆镜并保留进度')
      stopButton.onclick=async()=>{
       stopButton.disabled=true
       try{statusStudio((await api('/split-stop',{job:p.job})).message)}
       catch(e){if(!finished){statusStudio(e.message);stopButton.disabled=false}}
      }
     }
    }else if(p.text)statusStudio(p.text+(p.text.includes('Qwen3-TTS')?' · 已用 '+Math.floor((Date.now()-started)/1000)+' 秒':''))
   }catch(e){if(!finished&&msg==='正在解析脚本…')statusStudio('读取进度失败 · 已等待 '+Math.floor((Date.now()-started)/1000)+' 秒 · '+e.message)}
   finally{polling=false}
  },1200)
  await fn()
  if($('studioMsg')?.textContent===msg)statusStudio('操作结束')
 }catch(e){statusStudio(e.message);say(e.message)}
 finally{finished=true;clearInterval(timer);stopButton?.remove();$('studio').querySelectorAll('[data-waiting]').forEach(e=>{e.disabled=false;delete e.dataset.waiting});studioBusy=work=false}
}
function readDuration(clock,d){
 const value=cutFrames(clock.value),min=d.shots.length*5
 if(value<min||value>nominal()*3600)throw Error('全片时长须在 '+cutTimecode(min)+' 至 01:00:00:00 之间，每镜至少 5 帧')
 return value
}
function estimateLabel(d){
 return '脚本合计 '+cutTimecode(d.scriptFrames)+' · 建议全片 '+cutTimecode(d.suggestedFrames)+'（按台词、旁白约 4.5 字/秒及停顿估算，无对白镜头沿用分镜时长）'
}
const turnSelections=new Map()
/* EDITABLE_PROJECTS */
function drawStudio(){
 let box=clear('studio'),d=studioData,n=s.phase,c=d.shots[studioIndex],top=el(box,'div',null),bar=el(top,'div',null)
 if(n===6||n===10){
  const launch=el(bar,'button','打开 Remotion Studio ↗'),info=el(bar,'small','')
  launch.className='primary'
  window.openEditable=editablePanel(top,bar)
  box.appendChild(top.querySelector('[data-ac=code]'))
  launch.onclick=async()=>{
   launch.disabled=true;info.textContent='正在启动本机 Studio…'
   try{const r=await api('/open-remotion',{op:'open'});info.textContent=r.message}
   catch(e){info.textContent=e.message}finally{launch.disabled=false}
  }
 }
 bar.className='row';if(n===10){drawRelay(box,d);box.appendChild(box.querySelector('[data-ac=code]'));return}if(n!==6&&n!==11)effortUI(top,n)
 if(c?.impact){
  const impact=el(top,'details',null);el(impact,'summary',c.id+' 修改影响 · '+c.impact.join('、'))
  el(impact,'button','联动更新本镜字幕草稿',()=>studioJob(async()=>{
   const out=await api('/linked-caption',{version:s.version,rev:studioData.rev,index:studioIndex})
   statusStudio(out.message)
  }))
  el(impact,'small','保留原轨。按需进入对应步骤修改，精修结果不自动覆盖。')
  for(const [name,num] of [['旁白制作',2],['视频粗剪',5],['字幕花字',8]])el(impact,'button',name,()=>switchStage(num))
 }
 let msg=el(top,'div',d.message||'');msg.className='msg';msg.id='studioMsg'
 let article=(p=box)=>el(p,'article',null),row=p=>{let a=el(p,'div',null);a.className='row';return a}
 function btn(p,t,fn,primary=false){let b=el(p,'button',t);b.className=primary?'primary':'';b.onclick=()=>studioJob(fn);return b}
 function field(p,key,label,hint='',value=c?.[key]||''){
  let l=el(p,'label',label),a=el(l,'textarea',null);a.rows=2;a.maxLength=2500;a.value=value;a.placeholder=hint
  if(key==='style')a.id='voiceStyle';else a.dataset.field=key
  a.oninput=()=>{studioDirty=true;statusStudio('编辑待保存')};return a
 }
 function fileBtn(p,title,op,accept,j=studioIndex){
  let input=el(p,'input',null);input.type='file';input.hidden=true;input.accept=accept
  let b=el(p,'button',title);b.onclick=()=>input.click()
  input.onchange=async()=>{let f=input.files[0];input.value='';if(!f)return
   if(op==='script'&&(d.source||d.rev>0)&&!await studioConfirm('替换当前工作脚本及匹配结果？已完成的序列不变。'))return
   if(op==='reference'){
    const note=$('sampleStatus')
    const fail=m=>{note.textContent=m;note.style.color='#ffb680';note.scrollIntoView({block:'nearest'})}
    if(!f.size||f.size>25*1024**2)return fail('请选择非空且不超过 25 MB 的音频。')
    if(work||studioBusy||samplePending)return fail('其他操作正在进行，请稍后重新选择样声。')
    const here=scope,version=s.version
    if(!await studioConfirm('导入「'+f.name+'」作为样声。5–15 秒完整保留，超过 15 秒将从前两分钟自动选取 5–15 秒。仅在本机处理，不会自动克隆或写入序列。确认拥有声音授权并继续？')){note.textContent='已取消导入，原样声未更改。';return}
    if(here!==scope||s.version!==version||s.phase!==2||work||studioBusy)return fail('当前页面或任务已变化，请重新选择样声。')
    samplePending=true
    const startedAt=Date.now()
    const clock=setInterval(()=>{if(note.isConnected&&samplePending)note.textContent='本机正在处理样声与原文识别 · '+Math.floor((Date.now()-startedAt)/1000)+' 秒 · 完成后可试听及校对'},1000)
    note.style.color='var(--mint)'
    try{
     await studioJob(async()=>{
      await studioCall('reference',{index:j},f)
      drawStudio()
      $('sampleStatus')?.scrollIntoView({block:'nearest'})
     },'正在导入样声 · '+f.name)
     if(note.isConnected)fail($('studioMsg')?.textContent||'未完成导入，请重新选择样声。')
    }finally{clearInterval(clock);samplePending=false}
    return
   }
   let target=''
   if(op==='voiceFile'){
    try{
     let seq=await api('/studio',{op:'target',mode:'voiceFile',version:s.version})
     if(!await studioConfirm(seq.project+' / '+seq.name+' · 从首个 V1 剪点开始放置整片配音，替换整条 A1。继续？'))return
     target=seq.target
    }catch(e){statusStudio(e.message);return}
   }
   studioJob(async()=>{await studioCall(op,{index:j,target},f);if(op==='script'){studioIndex=0;studioCue.clear();const here=scope;await load();if(s.phase===11&&scope===here)setTimeout(()=>{if(scope===here&&s.phase===11&&!work&&$('modal').hidden)$('directorProposal')?.click()},0);return};drawStudio()},op==='script'?'正在解析脚本…':'正在导入本机素材…')}
  return b
 }
 function chooser(p){
  let menu=el(p,'select',null)
  d.shots.forEach((q,j)=>{el(menu,'option',[q.scene,q.id,q.segment].filter(Boolean).join(' / ')+'　'+(q.original||q.desc).slice(0,38)).value=j})
  menu.value=studioIndex;menu.onchange=()=>{let j=+menu.value;studioJob(async()=>{studioIndex=j;drawStudio()})}
 }
 function audio(p,f){if(f?.url){let a=el(p,'audio',null);a.controls=true;a.preload='metadata';a.src=f.url}}
 const action=async(op,x={})=>{await studioCall(op,x);drawStudio()}
 function durationField(){
  const label=el(bar,'label','全片时长');label.htmlFor='cutDuration'
  const input=el(bar,'input',null);input.id='cutDuration';input.type='text';input.placeholder='00:00:08:09'
  input.style.cssText='font:16px Consolas,monospace;flex:0 0 150px;text-align:center;letter-spacing:1px'
  input.value=cutTimecode(d.targetFrames||Math.round(d.shots.reduce((x,q)=>x+q.dur,0)*fps()))
  input.onfocus=()=>input.select()
  input.oninput=()=>{input.dataset.changed='1';studioDirty=true;statusStudio('时长待保存 · 切换步骤或执行操作时保存')}
  input.onblur=()=>{try{input.value=cutTimecode(readDuration(input,d))}catch(e){statusStudio(e.message)}}
  input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();studioJob(async()=>statusStudio('已保存目标时长 '+input.value))}}
  el(top,'small','时:分:秒:帧 · '+fpsLabel()+'（非丢帧） · 已审剪点和独立配音按实际时长优先')
  return input
 }
 if(n!==11&&d.directorDraft){
  const info=el(top,'details',null)
  el(info,'summary','导演方案 · '+d.shots.length+' 镜 · '+cutTimecode(d.targetFrames))
  if(d.directorLessons?.length){
   const refs=el(info,'details',null);el(refs,'summary','规划时参考的终稿经验 · '+d.directorLessons.length)
   for(const item of d.directorLessons)el(refs,'p',[item.level,item.axis,item.when,item.advice].filter(Boolean).join(' · '))
  }
  el(info,'small',d.directorBrief);el(info,'small',d.directorStrategy)
  if(c)el(info,'small',c.id+' · '+(c.sourceNote||'')+' '+(c.why||''))
 }
 if(n===11){
  directorPanel(top,d,fileBtn)
  return
 }
 let mode,profile,voicePath
 function cutOptions(){
  if(!embedded)return
  const area=el(top,'div',null),r=row(area)
  area.dataset.ac='tracks';el(r,'b','音画铺排')
  const modes=[['picture','仅画面 · 保留音轨'],['sync','画面 + 视频同期声'],['dub','画面 + 本地配音']]
  if(d.referenceName)modes.unshift(['reference','复现已审剪点 · '+d.referenceName])
  mode=crSelect(r,modes)
  const list=d.localVoices||[]
  const likely=list.filter(p=>/配音剪辑点\.csv$|纯净配音|完整配音|全片配音/.test(p.split(/[\\/]/).pop()))
  if(!d.referenceName&&d.sourceFolder)mode.value=likely.length===1?'dub':'sync'
  if(d.directorDraft)mode.value='picture' // Preserve native A1 until separately requested.
  const choices=crSelect(area,[['','从本地检索结果选择配音'],...(d.localVoices||[]).map(v=>[v,v.split(/[\\/]/).pop()])])
  voicePath=crInput(area,'本地配音路径，或配音剪辑点.csv')
  choices.onchange=()=>{voicePath.value=choices.value}
  if(likely.length===1){choices.value=likely[0];voicePath.value=likely[0]}
  let info=el(area,'small','')
  profile=crSelect(row(area),[['','不套用剪辑经验'],...(d.rhythms||[]).map(z=>[z.id,z.name+' · 中位 '+z.median+' 秒'])])
  const guidance=el(area,'small','')
  profile.onchange=()=>{guidance.textContent=(d.rhythms||[]).find(z=>z.id===profile.value)?.note||''}
  mode.onchange=()=>{
   const ref=mode.value==='reference',dub=mode.value==='dub'
   choices.hidden=!dub||!d.localVoices?.length;voicePath.hidden=!dub
   profile.parentElement.hidden=guidance.hidden=ref
   info.textContent=ref?'复用同一脚本已审画面、配音和花字，不重算时长。确认后重建分镜列表。':dub?'以配音实长为准。配音剪辑表可跨镜、删句和拼接。确认后覆盖 V1、A1。':mode.value==='sync'?'按每段视频入出点提取声音，确认后覆盖 V1、A1。':'仅调整 V1。选用经验后，长混剪分镜会复核更多候选。'
  }
  mode.onchange()
  if(n===5){
   const more=el(area,'details',null);el(more,'summary','将当前序列沉淀为剪辑经验')
   const name=crInput(more,'经验名称，例如展会招商、人物口播')
   const note=el(more,'textarea',null);note.placeholder='可复用的剪辑原则、例外与修改原因（仅本机保存）';note.maxLength=700
   el(more,'small','记录当前剪点、轨道统计与说明。其他工程可选用节奏，原片和台词不随经验复制。')
   btn(more,'保存到 Skill 经验库',async()=>{const reply=await creation('learnCut',{name:name.value,note:note.value});await studioCall('get');drawStudio();statusStudio(reply.message)})
  }
 }
 const placeCut=async ()=>{
  if(mode&&(mode.value!=='picture'||profile.value)){
   return creativeReview('conform',{mode:mode.value,profile:profile.value,voicePath:voicePath.value.trim(),targetFrames:readDuration($('cutDuration'),studioData)},mode.value!=='reference','音画铺排预览')
  }
  const targetFrames=readDuration($('cutDuration'),studioData)
  const seq=await api('/studio',{op:'target',version:s.version})
  if(await studioConfirm('目标序列「'+seq.project+' / '+seq.name+'」 · V1 现有 '+seq.count+' 段。按 '+cutTimecode(targetFrames)+'（'+fpsLabel()+'）覆盖整条 V1，其他轨道不变。短镜头余量分配到其他镜头，总长度不足时停止。继续？'))await action('cut',{targetFrames,target:seq.target})
 }
 if(n===1){
  fileBtn(bar,'＋ 上传脚本','script','.xlsx,.csv,.txt,.md,.docx,.pdf').className='primary'
  el(bar,'small',d.name+' · '+d.shots.length+' 镜')
  if(!c)return
  durationField()
  el(top,'small',estimateLabel(d)).id='scriptEstimate'
  btn(bar,'采用建议时长',async()=>{
   const input=$('cutDuration');input.value=cutTimecode(studioData.suggestedFrames);input.oninput()
   await studioFlush();statusStudio('已保存建议时长 '+input.value+' · 未更改序列')
  })
  let a=article();chooser(a)
  a.classList.add('acFields');const visual=el(a,'details',null);visual.dataset.ac='visual';el(visual,'summary','AI 画面设计 · 依据分镜自动整理')
  for(const [k,v] of Object.entries(c.design||{}))el(visual,'p',k+' · '+v)
  const sheet=row(visual)
  for(const shot of d.shots.slice(studioIndex,studioIndex+8)){
   const src=d.library[shot.pick]?.poster
   if(src){const im=el(sheet,'img',null);im.src=src;im.title=shot.id;im.style.width='22%'}
  }
  for(let [key,label] of Object.entries({original:'文案原句',line:'台词',voice:'旁白',desc:'画面描述',scale:'景别',sfx:'音效',move:'运镜转场动效',title:'花字'})){
   field(a,key,label).parentElement.classList.add('acPair')
   if(key==='move')el(a,'small','在「视觉包装」执行 · 优先使用 Premiere 原生效果，其次由 AI 选配渲染').className='hint'
   if(key==='title')el(a,'small','在「字幕花字」执行').className='hint'
  }
  acCompose(visual,()=>a.querySelector('[data-field=move]'),'script')
  btn(a,'自然口语润色',async()=>{
   await authorizeAstra()
   const v=await creation('polishText',{index:studioIndex})
   const before=[v.original.line,v.original.voice].filter(Boolean).join(' / ')
   const after=[v.suggestion.line,v.suggestion.voice].filter(Boolean).join(' / ')
   if(!await studioConfirm('原句　'+before+'　→　建议　'+after+'　填入编辑框？原始文案和序列保持不变。'))return
   for(const k of ['line','voice']){
    const e=a.querySelector('[data-field='+k+']');e.value=v.suggestion[k];e.oninput()
   }
  })
  btn(a,'保存编辑',async()=>statusStudio('已保存编辑'),true)
 }
 if(!c&&n===6){animationPanel(box);box.appendChild(box.querySelector('[data-ac=code]'));return}
 if(!c&&n!==1&&n!==2){
  const help={5:'动作匹配、音乐卡点与口播精剪',6:'运动方向转场与 Three.js 粒子动画'}
  if(help[n])el(top,'b',help[n])
  el(top,'p','请先上传分镜脚本，或把素材放入当前序列 V1 后重新点击本阶段。');return
 }
 if(n===2){
  const roles=d.roles, lines=d.dialogue.filter(t=>t.text.trim()), results=d.voiceResults||{}
  if(!roles.includes(selectedActor))selectedActor=roles[0]||''
  const role=selectedActor, assigned=d.bindings[role], cfg=d.voiceSettings?.[role]||{}
  const selectionId=JSON.stringify([scope,d.cutEpoch,d.directorDraft,s.version])
  const covered=t=>{const v=d.shots[t.index];return (d.voiceCoverage||[]).some(([x,y])=>x<v.end&&y>v.start)}
  const missing=t=>!results[t.key]?.sample&&!covered(t)&&!['action','music','broll'].includes(d.shots[t.index]?.kind)
  const pending=t=>t.modified||missing(t)
  if(!turnSelections.has(selectionId))turnSelections.set(selectionId,new Set(lines.filter(pending).map(t=>t.key)))
  const selected=turnSelections.get(selectionId),checks=new Map()
  for(const k of selected)if(!lines.some(t=>t.key===k))selected.delete(k)
  const opts=voicePrefs[selectionId]??={auto:true,variants:1}
  const first=lines.find(t=>t.index===studioIndex&&t.roles.includes(role))||lines.find(t=>t.roles.includes(role))
  const target=lines.find(t=>t.key===voiceFocus&&t.roles.includes(role))||first
  if(!lines.some(t=>t.key===voiceFocus&&(voiceAll||t.roles.includes(role))))voiceFocus=target?.key||''
  const group=(p,label,open=false)=>{const g=el(p,'details',null);g.open=open;el(g,'summary',label);return g}
  const input=(p,label,value='',type='text')=>{const a=el(el(p,'label',label),type==='textarea'?'textarea':'input',null);if(type!=='textarea')a.type=type;a.value=value;return a}
  const menu=(p,labels,val)=>{const a=el(p,'select',null);for(const l of labels)el(a,'option',l).value=l;a.value=val;return a}
  const toggle=(p,label,v)=>{const l=el(p,'label',null),a=el(l,'input',null);a.type='checkbox';a.checked=v;a.style.width='auto';el(l,'span',' '+label);return a}
  const request=(op,x={})=>api('/studio',{op,index:studioIndex,version:s.version,rev:studioData.rev,...x})
  const focus=k=>{voiceFocus=k;drawStudio();$('studio').querySelector('[data-turn="'+k+'"]')?.scrollIntoView({block:'center'})}
  const pick=r=>{selectedActor=r;voiceAll=false;voiceFilter=voiceQuery=voiceFocus='';drawStudio()}
  let head=article();head.dataset.ac='roles'
  el(head,'small','Qwen3-TTS 1.7B Base · '+(d.qwenReady?'本机 GPU':'请检查本机模型和运行环境')+'　'+roles.filter(r=>d.bindings[r]?.sample).length+' / '+roles.length+' 个角色已绑定')
  const actors=row(head)
  const actor=menu(actors,roles,role);actor.style.cssText='flex:1;min-width:95px;width:auto';actor.title='选择角色'
  actor.onchange=()=>{const next=actor.value;studioJob(async()=>pick(next))}
  btn(actors,'音色库',()=>library(false))
  btn(actors,'AI 推荐音色',()=>library(true))
  el(head,'b',assigned?.sample?assigned.name+(assigned.engine==='qwen'?' · 当前音色':' · 历史试听，新配音使用 Qwen3-TTS'):'当前角色尚未绑定音色')
  audio(head,assigned?.sample)
  const shelf=el(head,'div',null)
  async function library(suggest){
   if(suggest&&!await studioConfirm('发送角色名称、示例台词、音色名称和标签给 Agent 推荐音色。不会发送声音文件，也不会自动绑定。'))return
   let data=await request(suggest?'voiceSuggest':'voiceShelf')
   shelf.textContent=''
   const items=suggest?data.matches:data.items
   const search=input(shelf,'搜索音色、角色或标签')
   const filters=menu(shelf,['全部','收藏','近期使用','男声','女声'],'全部')
   const panel=el(shelf,'div',null);panel.className='voiceShelf'
   function list(){
    panel.textContent=''
    const query=search.value.toLowerCase(),filter=filters.value
    let choices=items.filter(i=>(i.name+' '+i.tags+' '+(i.role||'')).toLowerCase().includes(query)&&(filter==='收藏'?i.star:filter.endsWith('声')?(i.tags+i.name).includes(filter):true))
    if(filter==='近期使用')choices.sort((a,b)=>b.used-a.used)
    if(!choices.length)el(panel,'small','未找到匹配音色。可先克隆并保存至音色库。')
    for(const item of choices){
     const a=article(panel),r=row(a),person=item.role||role
     el(r,'b',(item.star?'★ ':'')+(suggest?person+' · ':'')+item.name)
     el(a,'small',item.tags+' '+(item.why||''));audio(a,item.sample)
     btn(r,'采用到'+person,async()=>{if(await studioConfirm('将此音色和参数绑定给 '+person+'？已生成的配音保持不变。')){selectedActor=person;await action('voiceUse',{role:person,id:item.id})}})
     const edit=group(a,'编辑音色'),name=input(edit,'名称',item.name),tags=input(edit,'标签',item.tags),star=toggle(edit,'收藏',item.star)
     btn(edit,'保存更改',()=>action('voiceRename',{id:item.id,name:name.value,tags:tags.value,star:star.checked}))
     btn(edit,'删除',async()=>{if(await studioConfirm('从本地音色库删除「'+item.name+'」？独立工程副本保留。'))await action('voiceRemove',{id:item.id,confirm:true})})
    }
   }
   search.oninput=filters.onchange=list;list()
   el(shelf,'button','收起',()=>{shelf.textContent=''})
  }
  const cloneArea=group(head,'克隆新音色 · 样声与试音',!assigned?.sample||!!d.reference);cloneArea.dataset.ac='sample'
  const a=cloneArea,tools=row(a)
  fileBtn(tools,'上传样声','reference','.mp3,.wav,.aac,.flac,.m4a,.ogg').className='primary'
  btn(tools,'从当前视频提取声音',async()=>{
   const [track,x,y,,,,node]=latest.split('|')
   if(track!=='V1'||!node)throw Error('请先在 Premiere 选中 V1 人物镜头。')
   if(await studioConfirm('确认拥有声音授权？仅提取所选视频区间的源音频，最长两分钟。背景音乐或多人同时说话会影响克隆。'))await action('voiceExtract',{node,range:[+x,+y]})
  })
  const note=el(a,'div',d.reference?((d.refRange||'已导入样声')+' · '+(d.refText?'请试听并核对原文':'请试听并填写样声原文')):'请选择已获授权的单人干声。')
  if(d.shortReference)note.textContent='参考声音时长不足，请重新上传至少 5 秒的人声。'
  note.id='sampleStatus';note.setAttribute('role','status');note.style.color='var(--mint)'
  el(a,'small','至少 5 秒，最大 25 MB。5–15 秒完整保留，超过 15 秒从前两分钟自动选取 5–15 秒，仅在本机处理。')
  if(d.reference){el(a,'b',d.refName);audio(a,d.reference)}
  const wave=d.refWave
  if(wave&&d.reference){
   const canvas=el(a,'canvas',null);canvas.width=880;canvas.height=124;canvas.style.cssText='width:100%;height:62px;touch-action:none;cursor:crosshair'
   const r=row(a),start=input(r,'开始（秒）',wave.start,'number'),end=input(r,'结束（秒）',wave.end,'number')
   for(const field of [start,end]){field.step='.01';field.min=0;field.max=wave.duration;field.parentElement.style.flex='1'}
   const output=el(a,'small',null)
   function paint(){
    let ctx=canvas.getContext('2d'),l=+start.value/wave.duration*880,h=+end.value/wave.duration*880
    ctx.fillStyle='#10151b';ctx.fillRect(0,0,880,124);ctx.fillStyle='#17544f';ctx.fillRect(l,0,h-l,124)
    wave.peaks.forEach((v,i)=>{let x=i*880/wave.peaks.length,k=Math.max(1,60*Math.sqrt(v/32768));ctx.fillStyle=x>=l&&x<h?'#88f2d5':'#63778c';ctx.fillRect(x,62-k,1.5,k*2)})
    ctx.fillStyle='#fff';for(const x of [l,h])ctx.fillRect(x-2,0,4,124)
    output.textContent='拖动两端调整 · 选区 '+(+end.value-start.value).toFixed(2)+' 秒 · 当前样声 '+wave.quality
   }
   let drag
   function change(e){
    const rect=canvas.getBoundingClientRect(),v=Math.max(0,Math.min(wave.duration,(e.clientX-rect.left)/rect.width*wave.duration))
    if(!drag)drag=Math.abs(v-start.value)<Math.abs(v-end.value)?start:end
    drag.value=(drag===start?Math.max(0,Math.min(+end.value-.01,v)):Math.min(wave.duration,Math.max(+start.value+.01,v))).toFixed(2);paint()
   }
   canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);change(e)}
   canvas.onpointermove=e=>{if(drag)change(e)}
   canvas.onlostpointercapture=()=>drag=null;start.oninput=end.oninput=paint;paint()
   const trim=row(a)
   btn(trim,'应用选区并识别',()=>action('voiceTrim',{span:[+start.value,+end.value]}))
   btn(trim,'自动选段',()=>action('voiceTrim'))
   el(trim,'button','恢复选区',()=>{start.value=wave.start;end.value=wave.end;paint()})
  }
  const drafts=opts.refs??={},refkey=d.reference?.key||'new'
  const ref=input(a,'样声原文 · 请逐字核对',drafts[refkey]??d.refText??'','textarea')
  ref.maxLength=350;ref.placeholder='上传后自动识别，也可手动输入样声实际说的内容'
  const audition=input(a,'试音文案 · 优先当前角色代表台词',target?.text?.slice(0,80)||'你好，这是一段声音克隆试听。','textarea');audition.maxLength=150
  btn(a,'AI 推荐试音台词',async()=>{
   await authorizeAstra()
   const answer=await request('voiceExample',{role})
   audition.value=answer.text;statusStudio(answer.shot+' · 已填入试音文案')
  })
  const options=()=>({engine:'qwen',role,refText:ref.value.trim(),audition:audition.value.trim()})
  const buttons=row(a)
  let clone=btn(buttons,'克隆声音',()=>action('clone',options()),true)
  if(d.preview){el(a,'small',d.engine==='qwen'?'克隆试听 · Qwen3-TTS':'旧版试听，请重新克隆后采用');audio(a,d.preview)}
  let adopt=btn(buttons,'采用克隆音色',()=>action('bind',options()))
  if(d.preview){
   const save=group(a,'保存至音色库'),name=input(save,'音色名称',role||d.refName),tags=input(save,'标签');tags.placeholder='例如 女声、知性、商业宣传'
   const star=toggle(save,'收藏',false)
   btn(save,'保存音色',()=>action('voiceCollect',{...options(),name:name.value,tags:tags.value,star:star.checked}))
  }
  const styleBox=group(head,'配音风格与高级参数 · '+(role||'当前克隆'));styleBox.dataset.ac='style'
  const presets=['AI 自动匹配','商业宣传','大气纪录片','自然对话','活力短视频','科技未来','温暖治愈','新闻播报','悬疑反转','激情号召','自由输入']
  const preset=menu(styleBox,presets,cfg.preset||presets[0])
  const direction=input(styleBox,'当前角色风格要求（含自由配音）',cfg.direction||'','textarea')
  direction.id='roleDirection';direction.maxLength=499;direction.placeholder='例如温暖亲切，前半段舒缓，后半段逐渐加快。'
  preset.title='配音风格'
  const prefs=()=>({preset:preset.value,direction:direction.value.trim(),fit:fit.checked,normalize:norm.checked,...Object.fromEntries(sliders.map(([k,a])=>[k,+a.value]))})
  let sliders=[]
  for(const [key,name,min,max,step,def] of [['speed','语速 ×',.7,1.3,.05,1],['pitch','音调（半音）',-4,4,.5,0],['gain','音量 dB',-12,6,1,0],['pause','句内停顿（秒）',0,1.5,.05,0]]){
   const out=el(styleBox,'small',null),slider=input(styleBox,'',cfg[key]??def,'range')
   slider.min=min;slider.max=max;slider.step=step;slider.value=cfg[key]??def
   slider.oninput=()=>out.textContent=name+' '+slider.value;slider.oninput();sliders.push([key,slider,def])
  }
  const fit=toggle(styleBox,'自动适配时长，最多加速 15%',cfg.fit!==false),norm=toggle(styleBox,'统一配音响度',cfg.normalize!==false)
  const applyVoice=async reset=>{
   const values=reset?{}:prefs()
   let interpret=false
   if(values.direction&&(values.direction!==cfg.direction||values.preset!==cfg.preset||!cfg.curve)){
    interpret=astraAllowed||await studioConfirm('仅发送风格要求和预设名称给 Agent 轻度解析一次，不发送自由配音文案和声音。取消则使用本地风格匹配。')
   }
   opts.source=chooseVoice.value
   opts.showStyle=true
   await action('voiceSettings',{role,prefs:values,reset,interpret})
  }
  btn(styleBox,'恢复默认',()=>applyVoice(true))
  btn(styleBox,'应用到当前角色',()=>applyVoice(false))
  styleBox.open=!!opts.showStyle
  styleBox.ontoggle=()=>{opts.showStyle=styleBox.open}
  el(styleBox,'small','应用后，自由配音使用当前角色的风格和参数。恢复默认立即清除本角色要求，保留克隆音色。自由配音不适配分镜时长。')
  const q=article(),bar2=row(q);q.dataset.ac='lines'
  if(lines.length)field(q,'style','全片台词风格（不影响自由配音）','用于分镜台词的整体风格。',d.style)
  el(bar2,'b','台词编辑 · '+lines.length+' 句')
  btn(bar2,'发音词典',async()=>{
   const r=await request('voiceShelf')
   const editor=el(q,'article',null);q.insertBefore(editor,bar2.nextSibling)
   const terms=[...new Set(lines.flatMap(t=>t.text.match(/[A-Z]{2,}[0-9]*|[0-9]+(?:[.][0-9]+)?[+%年]?/g)||[]))].slice(0,20)
   if(terms.length)el(editor,'small','台词中可核对的读法 · '+terms.join('、'))
   const scopeBox=menu(editor,['当前工程','跨工程共用'],'当前工程')
   const words=input(editor,'每行填写 原词=读法，工程词条优先','','textarea')
   words.placeholder='SKU=S K U\nOTC=O T C\n50000+=五万以上'
   words.rows=6
   const sync=()=>words.value=Object.entries(scopeBox.selectedIndex?r.shared:d.voiceLex||{}).map(([a,b])=>a+'='+b).join('\n')
   scopeBox.onchange=sync;sync()
   el(editor,'small','仅影响朗读，原台词和字幕不变。四位年份自动逐字朗读。')
   btn(editor,'保存词典',()=>action('voiceLex',{text:words.value,shared:!!scopeBox.selectedIndex}))
   el(editor,'button','关闭',()=>editor.remove())
  })
  const pickTools=row(q),search=input(q,'',voiceQuery);search.placeholder='搜索镜号、角色、台词'
  const filter=menu(pickTools,['全部状态','已修改','缺少配音','已生成','待采用','失败'],voiceFilter||'全部状态')
  filter.style.width='auto'
  btn(pickTools,voiceAll?'仅当前角色':'全部角色',async()=>{voiceAll=!voiceAll;drawStudio()})
  const mark=(label,test)=>{let b=el(pickTools,'button',label);b.onclick=()=>{selected.clear();for(let t of lines)if(test(t))selected.add(t.key);ready()}}
  mark('仅选修改项',t=>t.modified||checks.get(t.key)?.closest('article')?.dataset.edited)
  mark('仅选未生成',missing)
  mark('全部选择',()=>true);mark('当前角色全选',t=>t.roles.includes(role))
  mark('清空选择',()=>false)
  const list=el(q,'div',null);list.className='voiceLines'
  const failed=t=>{let v=results[t.key];return v&&(v.lastError||!v.sample)}
  function refresh(){
   voiceQuery=search.value;voiceFilter=filter.value
   for(const t of lines){
    const check=checks.get(t.key);if(!check)continue
    let block=check.closest('article'),r=results[t.key]
    block.hidden=!(t.shot+t.roles.join('')+block.querySelector('.words').value).includes(voiceQuery)||![true,t.modified||block.dataset.edited,missing(t),r?.sample,r?.pending&&r?.sample,failed(t)][filter.selectedIndex]
   }
  }
  search.oninput=filter.onchange=refresh
  const generate=async(keys,auto,variants=1,local=false)=>{
   if(!keys.length)throw Error('请选择需要生成的台词')
   const wrong=studioData.dialogue.filter(t=>keys.includes(t.key)&&t.roles.some(k=>!studioData.bindings[k]?.sample))
   if(wrong.length===keys.length)throw Error('请先为所选角色绑定音色：'+[...new Set(wrong.flatMap(t=>t.roles))].join('、'))
   const seq=auto?await inspect():null
   if(auto&&!await studioConfirm(summary.textContent+'。将按已保存的文字生成 '+keys.length+' 句并写入 A1，超长或边界不明只保留候选。'))return
   await studioCall('voice',{target:seq?.target,auto,variants,selected:keys,local})
   for(const key of keys)if(studioData.voiceResults?.[key]?.sample&&!studioData.voiceResults[key].lastError)selected.delete(key)
   drawStudio()
   if(keys.length===1)$('studio').querySelector('[data-turn="'+keys[0]+'"]')?.scrollIntoView({block:'center'})
  }
  let playing
  for(const t of lines.filter(t=>voiceAll||t.roles.includes(role))){
   const block=article(list);block.dataset.turn=t.key
   const head=row(block),check=toggle(head,t.shot,false)
   checks.set(t.key,check);check.onchange=()=>{check.checked?selected.add(t.key):selected.delete(t.key);ready()}
   const result=results[t.key],shot=d.shots[t.index]
   const title=el(head,'button',t.roles.join('、')+' · '+t.text);title.className='lineTitle'
   const state=el(head,'small',failed(t)?'失败':t.modified?'已修改':result?.pending?'待采用':result?.sample?'已生成':covered(t)?'A1 已有声音':'未生成')
   const inside=el(block,'div',null);inside.className='lineBody';inside.hidden=t.key!==(voiceFocus||target?.key)
   title.onclick=()=>{
    const open=inside.hidden
    for(const z of list.querySelectorAll('.lineBody'))z.hidden=true
    inside.hidden=!open;voiceFocus=open?t.key:''
    if(open){studioIndex=t.index;if(t.roles.includes(role))audition.value=t.text.slice(0,80)}
   }
   const startFrame=shot.start??0,endFrame=shot.end??Math.round(shot.dur*fps())
   if(shot.end!=null)el(inside,'small',cutTimecode(startFrame)+' – '+cutTimecode(endFrame)+' · 镜头 '+((endFrame-startFrame)/fps()).toFixed(2)+' 秒')
   for(let [k,label,v] of [['words','台词',t.text],['direction','读音说明',t.note],['who','角色（合读用顿号分隔）',t.roles.join('、')]]){
    let e=input(inside,label,v,k==='who'?'text':'textarea');e.className=k
    if(k==='direction')e.placeholder='请输入配音情绪风格、语速等'
    e.oninput=()=>{studioDirty=true;block.dataset.edited='1';state.textContent='已修改';statusStudio('台词待保存');if(k==='who'){voice.disabled=true;adopt.disabled=true}}
   }
   const tools=row(inside)
   btn(tools,'定位时间轴',async()=>{await request('voiceLocate',{turn:t.key});statusStudio('已定位到 '+t.shot)})
   btn(tools,result?.sample?'重新生成':'生成试听',async()=>{voiceFocus=t.key;await generate([t.key],false,+versions.value,true)},true)
   btn(tools,'AI 优化表达',async()=>{
    await authorizeAstra()
    const r=await request('voiceDirection',{turn:t.key})
    const area=el(inside,'article',null)
    el(area,'small',r.short+' · '+r.note)
    for(const [k,v,label] of [['words',r.short,'填入精简台词'],['direction',r.note,'填入配音建议']])el(area,'button',label,()=>{let e=inside.querySelector('.'+k);e.value=v;e.oninput()})
   })
   if(result){
    const delta=result.seconds-(result.end-result.start)/fps()
    el(inside,'small',(result.lastError||result.status)+' · '+(result.seconds||0)+' 秒'+(delta>0?' · 超出 '+delta.toFixed(2)+' 秒':'')+' · '+result.text)
    audio(inside,result.sample)
    if(result.sample){
     el(tools,'button','上下句连听',()=>{
      if(playing){playing.pause();playing=null;return}
      const at=lines.indexOf(t),queue=lines.slice(Math.max(0,at-1),at+2).map(v=>results[v.key]?.sample?.url).filter(Boolean)
      const next=()=>{if(!queue.length||!inside.isConnected){playing=null;return}playing=new Audio(queue.shift());playing.onended=next;playing.play().catch(()=>{playing=null;statusStudio('试听不可用')})};next()
     })
     const inputs=row(inside),start=frameField(inputs,'替换入点',result.start),end=frameField(inputs,'替换出点',result.end)
     function use(p,r,label){
      btn(p,label,async()=>{
       const a=cutFrames(start.value),b=cutFrames(end.value)
       const seq=await api('/studio',{op:'target',mode:'voiceFile',version:s.version})
       if(await studioConfirm('只将「'+r.text+'」写入 A1 '+cutTimecode(a)+' – '+cutTimecode(b)+'，不覆盖相邻台词。确认采用？'))await action('voicePlace',{turn:t.key,stamp:r.stamp,start:a,end:b,target:seq.target,confirm:true})
      })
     }
     use(inside,result,'手动采用此句')
     if(delta>0)btn(inside,'自动调整语速',async()=>{voiceFocus=t.key;await studioCall('voiceRetime',{turn:t.key,stamp:result.stamp});drawStudio()})
     const history=group(inside,'历史版本 · '+(d.voiceHistory?.[t.key]?.length||1))
     for(const r of d.voiceHistory?.[t.key]||[result]){
      el(history,'small',(result.applied===r.stamp?'当前采用 · ':'')+r.seconds+' 秒 · '+r.text)
      audio(history,r.sample);if(r.sample)use(history,r,'采用此版本')
     }
    }
   }
  }
  refresh()
  const manage=row(q)
  btn(manage,'保存编辑',async()=>{drawStudio();statusStudio('角色与台词已保存')})
  const summary=el(q,'small','写入前读取 Premiere 实际剪点。仅试听不写入。')
  const inspect=async()=>{
   let seq=await api('/studio',{op:'target',mode:'voice',version:s.version})
   summary.textContent=seq.project+' / '+seq.name+' · V1 '+seq.count+' 段 → '+seq.shots+' 镜 · '+cutTimecode(seq.first)+' 至 '+cutTimecode(seq.last)+' · '+seq.method
   return seq
  }
  btn(manage,'检查粗剪时间轴',inspect)
  fileBtn(manage,'上传已有配音','voiceFile','.mp3,.wav,.aac,.flac,.m4a,.ogg')
  audio(q,d.audio)
  const footer=article();footer.className='voiceFooter'
  const progress=el(footer,'small',null);progress.id='voiceProgress';progress.textContent=d.freeTake&&d.message===d.freeTake.message?d.message:'';progress.setAttribute('role','status')
  const free=input(footer,'自由配音（选填）',opts.free||'','textarea')
  free.id='freeVoiceText';free.rows=2;free.style.cssText='min-height:48px;height:54px;resize:vertical'
  free.placeholder='输入文字，使用当前克隆音色生成并放到播放头空音轨。留空则生成勾选台词。'
  const hasClone=d.engine==='qwen'&&!!d.preview,hasRole=assigned?.engine==='qwen'&&!!assigned.sample
  const sourceBar=row(footer)
  const chooseVoice=el(sourceBar,'select',null);chooseVoice.title='自由配音音色'
  if(hasClone)el(chooseVoice,'option','当前克隆 · '+d.refName).value='clone'
  if(hasRole)el(chooseVoice,'option',role+' · '+assigned.name).value='role'
  if([...chooseVoice.options].some(o=>o.value===opts.source))chooseVoice.value=opts.source
  const applied=[cfg.preset!=='AI 自动匹配'&&cfg.preset!=='自由输入'&&cfg.preset,cfg.direction,cfg.speed&&cfg.speed!==1?'语速 ×'+cfg.speed:'',cfg.pitch?'音调 '+cfg.pitch+' 半音':'',cfg.gain?'音量 '+cfg.gain+' dB':'',cfg.pause?'停顿 '+cfg.pause+' 秒':''].filter(Boolean)
  el(footer,'small','自由配音 · '+(role||'当前克隆')+' · '+(applied.join(' · ')||'原音色，无风格要求'))
  if(d.freeTake){
   const result=group(q,'最近一次自由配音 · '+d.freeTake.message,d.freeTake.pending)
   audio(result,d.freeTake.sample)
   if(d.freeTake.pending)btn(result,'放置到当前播放头',()=>action('voiceFreePlace'))
  }
  const batchOptions=row(footer),r=row(footer),versions=menu(batchOptions,['1','2','3'],String(opts.variants))
  versions.style.width='auto';versions.title='每句版本数'
  el(batchOptions,'small','版 / 句')
  const auto=toggle(batchOptions,'自动铺排到 A1',opts.auto)
  const hint=el(footer,'small',null)
  const voice=btn(r,'生成旁白配音',async()=>{
   const text=free.value.trim()
   if(!text)return generate([...selected],auto.checked,+versions.value)
   statusStudio('正在本机生成自由配音…')
   await studioCall('voiceFree',{text,role,source:chooseVoice.value,refText:ref.value.trim()})
   drawStudio()
  },true)
  free.oninput=()=>{opts.free=free.value;ready()}
  chooseVoice.onchange=()=>{opts.source=chooseVoice.value;ready()}
  const retry=btn(r,'失败重试',()=>generate(lines.filter(failed).map(t=>t.key),false,1,true))
  retry.hidden=!lines.some(failed)
  versions.onchange=()=>{opts.variants=+versions.value;ready()}
  auto.onchange=()=>opts.auto=auto.checked
  function ready(){
   clone.disabled=d.shortReference||!d.qwenReady||!d.reference||!ref.value.trim()
   adopt.disabled=!role||!d.preview||d.engine!=='qwen'||ref.value.trim()!==d.refText
   for(const [k,b] of checks)b.checked=selected.has(k)
   const people=[...new Set(lines.filter(t=>selected.has(t.key)).flatMap(t=>t.roles))]
   const unbound=people.filter(r=>!d.bindings[r]?.sample)
   auto.disabled=+versions.value>1;auto.checked=!auto.disabled&&opts.auto
   hint.textContent=people.length+' 个角色'+(unbound.length?' · 待绑定 '+unbound.join('、'):'')+(auto.disabled?' · 多版本仅生成候选':'')+' · 单句试听仅本地合成'
   const custom=!!free.value.trim()
   sourceBar.style.display=custom&&chooseVoice.options.length?"":"none"
   batchOptions.style.display=custom?"none":""
   versions.disabled=custom
   if(custom){
    auto.disabled=true;auto.checked=false
    const changed=chooseVoice.value==='clone'&&ref.value.trim()!==d.refText
    hint.textContent=changed?'样声原文已更改，请重新克隆声音':chooseVoice.value?'仅生成框内文字 1 版 · 自动导入素材库并铺到播放头空音轨':'请先克隆声音或绑定角色音色'
    voice.disabled=changed||!chooseVoice.value||!d.qwenReady
    voice.textContent='生成旁白配音'
    return
   }
   voice.disabled=!selected.size
   voice.textContent='生成旁白配音（已选 '+selected.size+' 句）'
  }
  ref.oninput=()=>{drafts[refkey]=ref.value;ready();statusStudio('点击「克隆声音」更新试听')};ready()
 }
 if([3,5].includes(n)&&d.directorDraft&&!d.nativePatch)el(top,'small','Premiere 正在使用旧桥接。单镜操作将生成静音副本。重开扩展或保存并重启 Premiere 后可直接引用原片。').style.color='#ffbd89'
 if(n===3){
  const dir=el(bar,'input',null)
  dir.type='text';dir.id='supplementPath';dir.placeholder='粘贴新素材文件夹路径，包含子文件夹'
  dir.style.cssText='flex:1 1 100%;width:100%';dir.value=d.supplementFolder||''
  const go=btn(bar,'AI 检索并自动铺排',async()=>{
   await action('supplement',{folder:dir.value.trim(),snapshot:d.v1Token})
   if(studioData.supplementNotice){
    el(openBox('补充素材'),'p',studioData.supplementNotice)
    el($('bar'),'button','查看素材列表',close).className='primary'
   }
  },true)
  dir.oninput=()=>go.disabled=!dir.value.trim();dir.oninput()
  btn(bar,'刷新序列',()=>action('get'))
  el(top,'small','扫描本机视频和图片。Agent 接收新素材抽帧、文件名与镜头说明，手动改动的镜头可能另取一帧。匹配后只铺到画面上方可用的空轨，保留原音轨。')
  if(!d.directorDraft)el(top,'p','按当前序列 V1 检索匹配，也可手动采用到播放头。')
  for(const record of d.partialResults||[]){
   const card=article(top);el(card,'b',record.group+' · 未完成 '+record.errors.length+' 段')
   for(const err of record.errors)el(card,'small',err)
   if(record.retry)btn(card,'仅重试失败项 · '+record.group,()=>action('retryPartial',{group:record.group,snapshot:d.v1Token}))
   else el(card,'small','写入状态不明确，请先核对序列，避免重复铺排')
  }
  const items=d.supplementItems||[]
  el(top,'b',d.supplementSummary||'补充素材列表')
  const list=el(box,'div',null);list.className='stack'
  for(const u of items){
   const a=article(list);el(a,'b',u.name);el(a,'small',u.folder+' · '+(u.error||[u.status,u.failure].filter(Boolean).join(' · ')))
   for(const [track,start,end] of u.placed)el(a,'small','已铺排记录 · '+track+'　'+cutTimecode(start)+' – '+cutTimecode(end))
   if(u.error)continue
   const controls=row(a)
   preview(controls,u,u.sourceIn||0)
   const off=frameField(controls,'源入',u.sourceIn||0)
   off.disabled=!u.seconds
   const span=frameField(controls,'时长',u.frames||Math.min(Math.round(3*fps()),u.seconds?Math.max(1,Math.round(u.seconds*fps())):Infinity))
   btn(controls,'采用到播放头',async()=>action('appendAt',{key:u.id,sourceIn:cutFrames(off.value),frames:cutFrames(span.value),snapshot:d.v1Token}),true)
  }
  list.scrollTop=studioCue.get(n)||0;list.onscroll=()=>studioCue.set(n,list.scrollTop)
 }
 function frameField(p,title,frames){
  let a=el(p,'label',title),q=el(a,'input',null)
  q.type='text';q.style.cssText='display:block;width:115px;font-variant-numeric:tabular-nums';q.value=cutTimecode(frames);q.title='时:分:秒:帧';return q
 }
 function preview(p,u,frame){
  if(!u?.url)return
  const b=el(p,'button','预览')
  b.onclick=()=>{
   const box=openBox(u.label||u.name)
   const v=el(box,u.kind==='image'?'img':'video',null)
   v.style.cssText='display:block;max-height:65vh;width:100%;object-fit:contain'
   v.controls=true;v.src=u.url+(u.kind==='video'?'#t='+frame/fps():'')
  }
 }
 if(n===5){
  const input=durationField()
  if(s.directorMode!=='manual')control(top,'button','返回 Agent 导演剪辑',()=>switchStage(11))
  cutOptions()
  editTools(box,input)
  btn(bar,'按时长调整',placeCut);variantForm(top,d)
  if(embedded&&s.actual!==5)btn(bar,'前往旁白制作',()=>switchStage(2))
  if(!d.shots.every(c=>c.pick))el(top,'small','仍有空镜，可在下方选择替换素材。')
  el(top,'small','请在预览中核对总时长、声音来源和即将覆盖的轨道。')
 }
 if(n===5){
  btn(bar,'刷新当前镜头',()=>action('get'))
  el(top,'small','源入、源出按序列帧率联动，出点不含末帧。应用剪点只重写该镜 V1，保留时长和音轨。替换会移除原片段的效果。')
  const list=el(box,'div',null);list.className='stack'
  const supplements=(d.supplementItems||[]).filter(v=>!v.error)
  d.shots.forEach((q,j)=>{
   const a=article(list),r=row(a),live=q.live
   a.dataset.shotCandidate=j;el(r,'b',q.id).className='pin'
   el(r,'span',q.desc||q.original||q.line)
   if(!live){el(a,'small',q.placementError||q.sourceNote||'请检查当前 V1 片段与分镜的对应关系并刷新。');return}
   btn(a,'无损截取原片',async()=>{
    const v=await creation('extractOriginal',{index:j,snapshot:d.v1Token})
    el(a,'small',v.message);statusStudio(v.message)
   })
   const len=live.b-live.a
   el(a,'small','V1　'+cutTimecode(live.a)+' – '+cutTimecode(live.b)+'　·　'+live.name)
   const controls=row(a),menu=el(controls,'select',null)
   menu.style.cssText='max-width:100%;flex:1 1 180px;min-width:100px'
   const candidates=new Map()
   for(const k of [live.key,...q.options])if(k&&d.library[k])candidates.set(k,d.library[k])
   if(!live.key)el(menu,'option','请选择替换素材').value=''
   for(const [k,u] of candidates)el(menu,'option',(k===live.key?'当前 · ':'候选 · ')+(u.label||u.name||'文件不可用')).value=k
   const add=el(menu,'option','从补充素材中选择…');add.value='extra';add.disabled=!supplements.length
   el(menu,'option','替换为本地文件…').value='local'
   const area=el(a,'div',null),time=row(a),previewBar=row(a)
   const start=frameField(time,'源入点',live.offset),end=frameField(time,'源出点',live.offset+len)
   let key,u,path,aiSignature=''
   const adjust=el(a,'details',null);el(adjust,'summary','AI 调整当前镜头')
   const note=el(adjust,'textarea',null);note.placeholder='如动作开始太晚、画面重复。留空自动分析，静帧不能核实口型。';note.maxLength=600
   const why=el(adjust,'small','只分析本镜及相邻画面，填入建议后仍需点击应用。')
   btn(adjust,'分析并填入剪点',async()=>{
    if(!await studioConfirm('将当前镜头、相邻边界和候选缩略图及台词发给 Agent 分析，不写轨。继续？'))return
    const result=await api('/studio',{op:'adviseShot',index:j,version:s.version,rev:d.rev,shot:q.id,snapshot:d.v1Token,note:note.value})
    if(result.a!==live.a||result.b!==live.b||!candidates.has(result.key))throw Error('当前剪点或候选变化，请刷新')
    menu.value=result.key;menu.onchange();aiSignature=result.signature
    for(const field of [start,end,apply])if(!field.disabled)delete field.dataset.waiting
    start.value=cutTimecode(result.offset);end.value=cutTimecode(result.offset+len)
    previewBar.textContent='';preview(previewBar,u,result.offset)
    why.textContent=result.reason+' · 建议尚未写入。确认后点击上方应用剪点或替换。'
   })
   function link(isStart){
    const frame=isStart?cutFrames(start.value):cutFrames(end.value)-len
    if(frame<0)throw Error('出点需大于或等于镜头时长')
    start.value=cutTimecode(frame);end.value=cutTimecode(frame+len)
   }
   for(const e of [start,end])e.onchange=()=>{try{link(e===start)}catch(err){statusStudio(err.message)}}
   const apply=btn(time,'应用剪点',async()=>{
    const sourceIn=cutFrames(start.value),sourceOut=cutFrames(end.value)
    if(sourceOut-sourceIn!==len)throw Error('源入和源出需保持原镜时长')
    if(menu.value==='local'&&!path.value.trim())throw Error('请填写本地素材的完整文件路径')
    if(!await studioConfirm('将 '+q.id+' 写入 V1，时间轴位置与音频不变。该片段上的效果可能丢失。继续？'))return
    await studioCall('trimShot',{index:j,shot:q.id,key,path:path?.value.trim()||'',sourceIn,sourceOut,aiSignature,snapshot:d.v1Token})
    focusCandidate(j)
   },true)
   function show(k,v){
    key=k;u=v;previewBar.textContent=''
    const still=u&&u.seconds===0,limit=u?.seconds?Math.round(u.seconds*fps()):0
    const off=k&&k===live.key?live.offset:Math.max(0,Math.min(limit-len,Math.round((q.centers?.[k]||0)*fps()-len/2)))
    start.value=cutTimecode(off);end.value=cutTimecode(off+len)
    start.disabled=end.disabled=!!still
    apply.textContent=k&&k===live.key?'应用剪点':'替换当前镜头'
    apply.disabled=(!k&&!path)||(!!limit&&limit<len)
    if(u)preview(previewBar,u,off)
    if(limit)el(previewBar,'small','可用时长 '+cutTimecode(limit)+(limit<len?' · 短于当前镜头，请换素材':''))
   }
   menu.onchange=()=>{
    aiSignature='';area.textContent='';path=null
    if(menu.value==='local'){
     path=el(area,'input',null);path.placeholder='粘贴视频或图片的完整本地路径';path.style.width='100%';show('',null)
     const pick=el(area,'input',null);pick.type='file';pick.hidden=true;pick.accept='video/*,image/*'
     const select=el(area,'button','选择本地文件');select.onclick=()=>pick.click()
     pick.onchange=()=>{
      const file=pick.files[0];if(!file)return
      if(file.path)path.value=file.path
      else statusStudio('此面板未提供本地文件路径，请直接粘贴文件完整路径。')
     }
    }else if(menu.value==='extra'){
     let sub=el(area,'select',null);sub.style.maxWidth='100%'
     for(const [i,v] of supplements.entries())el(sub,'option',v.folder+' · '+v.name).value=i
     sub.onchange=()=>{const v=supplements[+sub.value];show(v.id,v)};sub.onchange()
    }else show(menu.value,candidates.get(menu.value))
   }
   menu.onchange()
  })
  list.scrollTop=studioCue.get(n)||0;list.onscroll=()=>studioCue.set(n,list.scrollTop)
 }
 if(n===6&&c){
  let a=article();a.dataset.ac='effects';el(a,'b','镜头效果');chooser(a);el(a,'small',c.desc)
  field(a,'move','运镜','推近、拉远、平移')
  field(a,'transition','转场','硬切、淡入、闪白')
  field(a,'effect','效果','旋转、暖色、黑白、科技冷色')
  el(a,'small','优先使用 Pr 原生运动和不透明度关键帧。其他风格由Agent 选配并在本地渲染替换。')
  btn(a,'AI 生成',async()=>{if(await studioConfirm('应用到当前序列的对应 V1 镜头，渲染模式会覆盖该片段。继续？'))await action('pack')},true)
  transitionTools(box)
  animationPanel(box,c)
  box.insertBefore(box.querySelector('[data-motion]'),box.children[1]);box.appendChild(box.querySelector('[data-ac=code]'))
 }
}

// Local panel navigation. All jumps reveal the original nodes; never dispatch a production action.
function installDesk(){
 if(!embedded||$('acTabs'))return
 const doc=document.documentElement,section=document.querySelector('main>section'),nav=document.querySelector('main>nav'),header=document.querySelector('header')
 const node=(p,t,id,name)=>{const o=document.createElement(t);if(id)o.id=id;if(name)o.textContent=name;p.append(o);return o}
 const btn=(p,id,name,fn)=>{const b=node(p,'button',id,name);b.type='button';b.onclick=fn;return b}
 let last=0,raf=0
 const tabs=node(section,'div','acTabs');$('head').after(tabs)
 const compactStatus=node(section,'div','acContext');$('head').before(compactStatus)
 const syncContext=()=>{compactStatus.textContent=[$('headerTitle').textContent,$('pr').textContent].filter(Boolean).join(' · ')}
 const ctx=new MutationObserver(syncContext)
 for(const x of [$('headerTitle'),$('pr')])ctx.observe(x,{childList:true,characterData:true,subtree:true})
 syncContext()
 // Reserve only the area occupied by the original approval strip, including wrapping.
 const originalFooter=$('footer')
 const approvalSpace=()=>{
  const floating=originalFooter&&!originalFooter.hidden&&getComputedStyle(originalFooter).position==='sticky'
  const height=floating?Math.ceil(originalFooter.getBoundingClientRect().height):0
  section.style.setProperty('--acReserve',height+'px')
 }
 if(window.ResizeObserver){
  const footSizes=new ResizeObserver(approvalSpace);footSizes.observe(originalFooter);footSizes.observe(section)
 }
 window.addEventListener('resize',approvalSpace)
 approvalSpace()
 const shade=node(document.body,'div','acShade')
 function drawer(on){doc.style.setProperty('--acTop',header.getBoundingClientRect().bottom+'px');doc.classList.toggle('acOpen',on);menu.setAttribute('aria-expanded',String(on))}
 const menu=btn(header,'acMenu','☰',()=>drawer(!doc.classList.contains('acOpen')))
 menu.setAttribute('aria-label','制作目录');header.prepend(menu);shade.onclick=()=>drawer(false)
 const find=btn(header,'acFind','找功能',search)
 find.title='查找面板功能 · Ctrl + K';$('projectChat').before(find)
 nav.addEventListener('click',e=>{if(e.target.closest('button'))drawer(false)})
 document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){drawer(false);if($('acSearch')&&!$('modal').hidden)close()}
  if(e.ctrlKey&&e.key.toLowerCase()==='k'&&!e.isComposing&&$('modal').hidden&&$('accountGate').hidden){e.preventDefault();search()}
 })
 const compact=matchMedia('(max-width:760px)')
 compact.addEventListener('change',()=>drawer(false))
 const settings=btn(nav,'acSettings','全局与审批',()=>search(true))
 settings.style.cssText='width:100%;margin:8px 0'
 const names={1:'分镜脚本',2:'旁白制作',3:'补充素材',4:'生成审看',5:'视频粗剪',6:'视觉包装',7:'音乐音效',8:'字幕花字',9:'最终交付',10:'Agent 生成素材',11:'Agent 导演'}
 const codes=['代码视频|源工程 确认渲染成品 Studio 原位更新 采用到空轨 导入参数','视觉精修|本地调整 强度 运动 信息密度 设计变化','商业片与模板|Excel 配图 模板库 归档 批量草稿 产品演示']
 const groups={
  11:['导演台|上传参考视频 更换脚本 原素材目录 参考要求 分析精度','脚本与素材|上传脚本 分镜 画面描述','剪辑方向|导演方案 剪辑风格 目标时长 剪辑模式 推理强度','任务与断点|中止任务 断点续作 剪点 复核 返修','人工精修|退出导演模式','品牌记忆|配色 字体 视觉规范'],
  1:['脚本编辑|上传脚本 采用建议时长','画面设计|分镜 机位 摄影 连续性','分镜内容|文案原句 台词 旁白 景别 运镜 花字 保存编辑'],
  10:['发起生成|图片 视频 音频 提示词 IP 标志 吉祥物 电影镜头 水墨 工艺 参考素材','回传候选|采用 替换当前镜头 重新生成',...codes],
  3:['本地检索|文件夹 自动铺排 仅重试失败项','检索结果|补充素材列表 播放头 采用'],
  4:['生成审看|上一镜 下一镜 上传 替换 采用 素材库','批注|反馈记录 修改意见'],
  5:['镜头剪点|源入点 源出点 无损截取原片 替换 AI 调整当前镜头','音画铺排|帧 全片时长 同期声 配音 剪辑经验','智能剪辑|动作匹配 音乐卡点','口播精剪|停顿 重复','其他版本|生成新版本 横屏 竖屏 更改画幅比例 多语言'],
  2:['角色音色|音色库 试音 角色 绑定','样声与克隆|上传样声 克隆声音 选区 波形 试听','风格与参数|语速 情绪 音调 停顿 音量 高级参数','台词编辑|发音词典 搜索 勾选 历史 替换 上传已有配音','自由配音|生成旁白配音'],
  6:['动画制作|预设动效 风格推荐 风格标签 声音可视化 音乐波形 水墨 IP 动画 产品 聚焦 揭晓','镜头效果|运镜 特效 转场','方向转场|运动方向 预览',...codes,'品牌记忆|色彩 字体 标志'],
  7:['音频库|自动选配 上传本地音频 Agent 生成音乐 生成音效','声音落点|播放头 音效 音乐','检索匹配|音频文件夹 本地音频库 自动检索并匹配','当前候选|试听 采用 替换','动画音效|补配'],
  8:['字幕识别|SRT A1 Vosk 语义断行 双语字幕 智能校对','AI 花字制作|人名条 动态文字 重音 逐字 花字方案','字幕草稿|修改字幕 保存编辑','代码视频|打开源工程 确认渲染成品','视觉精修|调整'],
  9:['终稿与学习|确定终稿 清理 复盘']
 }
 const selectors={
 '导演台':'[data-ac=reference]','脚本与素材':'.deskStep','剪辑方向':'[aria-label="导演要求"]','任务与断点':'.deskDraft','人工精修':'.manualHandoff','品牌记忆':'[data-ac=brand]',
 '脚本编辑':'#studio>div','画面设计':'[data-ac=visual]','分镜内容':'[data-field=original]','发起生成':'[data-ac=relay]','回传候选':'[data-ac=returns]',
 '代码视频':'[data-ac=code]','视觉精修':'[data-ac=fine]','商业片与模板':'[data-ac=campaign]',
 '本地检索':'#studio>div','检索结果':'#studio .stack','生成审看':'#story','批注':'#memo',
 '镜头剪点':'[data-shot-candidate]','音画铺排':'[data-ac=tracks]','智能剪辑':'[data-ac=edit]','口播精剪':'[data-ac=speech]','其他版本':'[data-ac=variant]',
 '角色音色':'[data-ac=roles]','样声与克隆':'[data-ac=sample]','风格与参数':'[data-ac=style]','台词编辑':'[data-ac=lines]','自由配音':'.voiceFooter',
 '动画制作':'#studio [data-motion]','镜头效果':'[data-ac=effects]','方向转场':'[data-ac=direction]',
 '音频库':'#soundZone>article','声音落点':'#cue','检索匹配':'#audioFolderBox','当前候选':'#searchSound','动画音效':'[data-ac=foley]',
 '字幕识别':'#capZone>article','AI 花字制作':'#capZone>article:nth-of-type(2)','字幕草稿':'#stageForm','终稿与学习':'#delivery'
 }
 function locate(label){
  const x=selectors[label];if(!x)return null
  if(label==='镜头剪点')return section.querySelector('[data-shot-candidate="'+studioIndex+'"]')||section.querySelector(x)
  return section.querySelector(x)
 }
 function jump(x,name){
  if(name==='其他版本'&&x?.nextElementSibling?.tagName==='ARTICLE')x.nextElementSibling.hidden=false
  if(!x||!x.isConnected||x.closest('[hidden]')){node(openBox(name),'p','','这项操作会在对应素材、草稿或任务就绪后显示。');return}
  for(let u=x;u&&u!==document.body;u=u.parentElement)if(u.tagName==='DETAILS')u.open=true
  if(!x.getClientRects().length){say('当前状态下「'+name+'」未展开');return}
  x.scrollIntoView({block:'start',inline:'nearest'})
  if(!x.disabled&&x.matches('button,select,summary,input,textarea'))x.focus({preventScroll:true})
  x.classList.add('acFocus');setTimeout(()=>x.classList.remove('acFocus'),1350)
  for(const b of tabs.children)b.setAttribute('aria-current',String(b.textContent===name))
 }
 function refresh(){
  raf=0;if(!s)return
  const row=(groups[s.phase]||[]).map(x=>x.split('|')[0]).filter(n=>{const x=locate(n);return x&&!x.closest('[hidden]')})
  if(last!==s.phase||tabs.dataset.list!==row.join('|')){
   last=s.phase;tabs.dataset.list=row.join('|');tabs.textContent=''
   for(const name of row){const b=btn(tabs,'',name,()=>jump(locate(name),name));b.setAttribute('aria-current',String(name===row[0]))}
  }
 }
 let scrollFrame=0
 function track(){
  scrollFrame=0
  if(!doc.classList.contains('acDesk')||!tabs.children.length)return
  const top=tabs.getBoundingClientRect().bottom+28
  const candidates=Array.from(tabs.children).map(b=>[b,locate(b.textContent)]).filter(([,el])=>el&&el.getClientRects().length)
  const previous=candidates.map(([b,el])=>[b,el.getBoundingClientRect().top]).filter(([,y])=>y<top).sort((a,b)=>b[1]-a[1])
  const active=previous[0]?.[0]||tabs.firstChild
  for(const b of tabs.children)b.setAttribute('aria-current',String(b===active))
 }
 // Clicked anchors stay selected until the user manually scrolls.
 function manualScroll(){if(!scrollFrame)scrollFrame=requestAnimationFrame(track)}
 section.addEventListener('wheel',manualScroll,{passive:true});section.addEventListener('touchmove',manualScroll,{passive:true})
 function schedule(){if(!raf)raf=requestAnimationFrame(refresh)}
 // Observe the active form only. Ignore player progress, countdown and typing.
 const watcher=new MutationObserver(entries=>{if(entries.some(x=>x.target.nodeType===1&&x.target.matches('#studio,#stageForm,#soundZone,#capZone,#titleDesignHost,#capZone>article,#directorDesk,#story,#delivery,#studio>div:first-child')))schedule()})
 watcher.observe(section,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden']})
 function layout(on){
  drawer(false);doc.classList.toggle('acDesk',on);settings.hidden=tabs.hidden=!on
  header.querySelector('strong').textContent=on?'◩　AiDir.Cut studioPR':'◩　AiDir.Cut'
  menu.hidden=!on;shade.hidden=!on;
  if(!on)find.textContent='新版布局';else find.textContent='找功能'
  try{localStorage.setItem('aicut.layout',on?'desk':'classic')}catch{}
  schedule()
 }
 const globalKeys=[['环境自检','acDiagnostics'],['工程对话','projectChat'],['审核记录','history'],['账号与连接','chatLogin'],['额度管理','acQuota'],['查看审件','sheet'],['阶段审批','approve']]
 // An index only. Read when typing. Never click a production control from search.
 let catalog
 function directory(){
  if(!catalog){
   catalog=[]
   for(const [n,area,labels] of [[11,"导演台","参考视频（选填）|上传参考视频|更换|移除|分析精度|参考要求|上传替换素材（选填）|清空替换素材|保存到本机剪辑节奏库|分析参考视频"],[11,"脚本与素材","脚本与素材|上传脚本|更换脚本|编辑分镜|查看分镜|剪辑依据|本地原素材目录"],[11,"剪辑方向","剪辑方向|剪辑风格|目标时长|剪辑模式|导演要求|保留序列已有音轨，只改画面|推理强度|查看 AI 导演方案|AI 导演方案|导演方案摘要|剪辑方向与节奏|逐镜制作建议|原素材目录|修改要求|重新调整方案|关闭|确认开始剪辑"],[11,"任务与断点","导演剪辑记录|草稿记录|导演任务进度|查看当前任务|中止任务并保留断点|从断点续作|素材问题 · 条件出现|缺失素材提示|处理素材问题|继续执行|中断执行|确认写入原片|Premiere 原生审片|按需 AI 复核一次|定位到片头|剪点与复核意见|原片剪点|返修意见|按意见返修画面"],[11,"人工精修","人工精修|人工精修确认说明|确认进入人工精修"],[11,"品牌记忆","本机品牌库|品牌名称|品牌色|本机字体|标志原文件|人物、商品、地点引用库|视觉规范|保存品牌并应用"],[1,"脚本编辑","上传脚本|中止拆镜并保留进度|整片时长|全片时长|采用建议时长|目标分镜"],[1,"分镜内容","分镜内容|文案原句|台词|旁白|画面描述|景别|音效|运镜转场动效|花字|自然口语润色|填入编辑框|保存编辑"],[1,"画面设计","目标分镜|AI 画面设计 · 依据分镜自动整理|构图与光影|联动更新本镜字幕草稿|旁白制作|视频粗剪|字幕花字"],[10,"发起生成","目标分镜|生成类型|创作要求|参考素材完整路径|视频生成时提取相邻镜头首尾帧作参考|AI 创作方案与提示词|更新提示词|复制提示词|复制任务指令|解除原版本关联|推理强度|Agent 生成"],[10,"回传候选","目标分镜|刷新落点与候选|安装 Agent|回传版本|替换音轨|预览|修改并重新生成|采用|替换当前镜头"],[10,"代码视频","打开 Remotion Studio ↗|导入 Studio 参数到独立工程|剪辑序列的源工程|新建代码视频|打开源工程|编辑选中片段源工程|用 Agent 修改|复制指令|刷新列表|渲染与采用|渲染历史|采用到空轨时自动匹配本地音效|预览|采用到空轨|原位更新选中片段|确认渲染成品"],[10,"视觉精修","剪辑序列的源工程|精修方向|补充要求（选填）|精修建议 · 拟新增可调入口|设计变化|运动强度|信息密度|仅本地调整|AI 精修当前作品"],[10,"商业片与模板","商业片结构|整片主文案|整片副标题|每幕一行|整片时长（秒）|分幕权重（选填）|每幕配图或产品截图（选填）|场景配图 1|场景配图 2|场景配图 3|场景配图 4|场景配图 5|创建整片预览|Excel 批量草稿|本地 Excel（选填）|或粘贴 Excel 表格|批量创建草稿|本机模板库|模板名称|跨工程模板|显示已归档模板|存为模板|套用到新草稿|归档模板|恢复模板"],[3,"本地检索","新素材文件夹|推理强度|刷新序列|查看素材列表|仅重试失败项|检索与铺排结果|AI 检索并自动铺排"],[3,"检索结果","补充素材列表|采用到空轨说明|预览|采用到播放头|刷新序列|仅重试失败项"],[4,"生成审看","生成审看显示条件|目标分镜|‹ 上一镜|下一镜 ›|素材库|候选素材|输入文件名或镜号|预览|采用|替换|选为候选|上传|AI 生成|生成要求|素材缺口、画面与动作|提交生成需求|查看审件|定位到 Pr"],[4,"批注","修改意见|保存批注|反馈记录"],[5,"镜头剪点","返回 Agent 导演剪辑|刷新当前镜头|前往旁白制作|目标分镜|选择替换素材|本地素材完整路径|选择本地文件|无损截取原片|源区间 · 联动保持原镜长度|源入点|源出点|应用剪点|替换当前镜头|AI 调整当前镜头|调整要求|推理强度|分析并填入剪点"],[5,"音画铺排","全片时长|音画铺排|配音候选|本地配音路径或剪辑点表|剪辑经验|按时长调整|确认按预览铺排|将当前序列沉淀为剪辑经验|经验名称|可复用的剪辑原则|保存到 Skill 经验库"],[5,"智能剪辑","动作匹配与音乐卡点|比较前后镜头的姿态、动作和运动方向|节奏参考音乐路径|卡点容差|预览智能剪辑方案|确认覆盖 V1"],[5,"口播精剪","口播精剪|停顿阈值|Agent 识别重复与重录|分析当前序列口播|试听|勾选删除区间|按勾选区间精剪 V1 和 A1"],[5,"其他版本","生成其他剪辑版本|剪辑风格|目标时长|版本要求|新建序列说明|生成新版本"],[2,"角色音色","选择角色"],[2,"样声与克隆","上传样声|从当前视频提取声音|参考声波形 · 5 至 15 秒|已选样声|开始（秒）|结束（秒）|应用选区并识别|自动选段|恢复选区|试听|样声原文|试音文案|AI 推荐试音台词|克隆声音|采用克隆音色|保存至音色库"],[2,"角色音色","音色库|AI 推荐音色|搜索音色、角色或标签|筛选音色|库中音色|试听|采用到当前角色|编辑音色|删除|收起|音色名称|标签|收藏|保存音色|保存更改"],[2,"风格与参数","选择角色|配音风格|当前角色风格要求（含自由配音）|语速 ×|音调（半音）|音量 dB|句内停顿（秒）|自动适配时长，最多加速 15%|统一配音响度|恢复默认|应用到当前角色"],[2,"台词编辑","选择角色|全片台词风格（不影响自由配音）|搜索镜号、角色、台词|台词筛选|全部角色|仅当前角色|仅选修改项|仅选未生成|全部选择|当前角色全选|清空选择|勾选台词|台词|读音说明|角色（合读用顿号分隔）|定位时间轴|生成试听|重新生成|AI 优化表达|填入精简台词|填入配音建议|保存编辑|检查粗剪时间轴|上传已有配音|失败重试|中止任务"],[2,"自由配音","每句版本数|自动铺排到 A1|自由配音（选填）|自由配音音色|自由配音规则|生成旁白配音"],[2,"台词编辑","上下句连听|试听|自动调整语速|替换入点|替换出点|手动采用此句|采用此版本|放置到当前播放头|历史版本|超长候选提示|发音词典|生效范围|每行填写 原词与读法|保存词典|关闭"],[6,"动画制作","打开 Remotion Studio ↗|预设动效动画方案|画面文字或数据（选填）|副标题（选填）|创意描述|风格标签|上传参考效果（选填）|移除参考效果|推理强度|采用时匹配本地动画音效（有对应事件时）|多场景按播放头处音轨节拍编排|画面输出方式|背景需求提示|上传设计素材（选填）|移除设计素材|Remotion 带背景标题卡|时长（时:分:秒:帧）|重新生成|采用|生成预览"],[6,"镜头效果","目标分镜|运镜|转场|效果|AI 生成"],[6,"方向转场","运动方向转场|自动识别方向|分析并预览转场|应用至空闲上层轨道"],[6,"代码视频","打开 Remotion Studio ↗|导入 Studio 参数到独立工程|剪辑序列的源工程|新建代码视频|打开源工程|编辑选中片段源工程|用 Agent 修改|复制指令|刷新列表|渲染与采用|渲染历史|采用到空轨时自动匹配本地音效|预览|采用到空轨|原位更新选中片段|确认渲染成品"],[6,"视觉精修","剪辑序列的源工程|精修方向|补充要求（选填）|精修建议 · 拟新增可调入口|设计变化|运动强度|信息密度|仅本地调整|AI 精修当前作品"],[6,"商业片与模板","商业片结构|整片主文案|整片副标题|每幕一行|整片时长（秒）|分幕权重（选填）|每幕配图或产品截图（选填）|场景配图 1|场景配图 2|场景配图 3|场景配图 4|场景配图 5|创建整片预览|Excel 批量草稿|本地 Excel（选填）|或粘贴 Excel 表格|批量创建草稿|本机模板库|模板名称|跨工程模板|显示已归档模板|存为模板|套用到新草稿|归档模板|恢复模板"],[6,"品牌记忆","本机品牌库|品牌名称|品牌色|本机字体|标志原文件|人物、商品、地点引用库|视觉规范|保存品牌并应用"],[7,"音频库","上传本地音频|Agent 编排已入库音频|自动选配"],[7,"检索匹配","本地音频库|检索与分析进度|自动检索并匹配"],[7,"当前候选","音乐|音效|搜索音乐或音效|当前音频候选|试听|采用到播放头|采用|替换|应用全部到当前序列"],[7,"声音落点","音乐|音效|播放头新增音效|定位|声音落点|当前音频候选|试听|采用|替换|替换当前落点|情绪曲线配乐|情绪曲线配乐|将配乐放入空轨"],[7,"动画音效","动画声音落点 · 查看与补配|动作音效事件|点击音效事件|滑动音效事件|仅补配待处理音效|Agent 补配"],[7,"音频库","Agent 生成音乐|Agent 生成音效|目标秒数|创作需求|打开 Agent 对话"],[8,"字幕识别","Vosk 中文完整版 · 当前序列|音频来源说明|参考已有字幕校正专名|Agent 智能校对 · 错别字、专名与上下文|Agent 语义断行|双语字幕|读取音轨 → 转写 → 校对 → 导入 SRT|自动识别并导入 SRT"],[8,"AI 花字制作","花字方案|选择分镜花字文案（非必选）|花字文案|创意描述|风格标签|上传参考效果（选填）|移除参考效果|推理强度|采用时匹配本地动画音效（有对应事件时）|时长（秒）|重新生成|采用|生成预览"],[8,"字幕草稿","字幕行|字幕|保存编辑"],[8,"代码视频","打开 Remotion Studio ↗|导入 Studio 参数到独立工程|剪辑序列的源工程|新建代码视频|打开源工程|编辑选中片段源工程|用 Agent 修改|复制指令|刷新列表|渲染与采用|渲染历史|采用到空轨时自动匹配本地音效|预览|采用到空轨|原位更新选中片段|确认渲染成品"],[8,"视觉精修","剪辑序列的源工程|精修方向|补充要求（选填）|精修建议 · 拟新增可调入口|设计变化|运动强度|信息密度|仅本地调整|AI 精修当前作品"],[6,"商业片与模板","商业片结构|整片主文案|整片副标题|每幕一行|整片时长（秒）|分幕权重（选填）|每幕配图或产品截图（选填）|场景配图 1|场景配图 2|场景配图 3|场景配图 4|场景配图 5|创建整片预览|Excel 批量草稿|本地 Excel（选填）|或粘贴 Excel 表格|批量创建草稿|本机模板库|模板名称|跨工程模板|显示已归档模板|存为模板|套用到新草稿|归档模板|恢复模板"],[9,"终稿与学习","当前工程 · 序列 01|终稿清理说明|终稿取舍说明（可选）|确定终稿|学习授权说明|确定终稿并AI学习"],[0,"连接与环境","CEP 顶栏|启动|重连|检测 Agent|重新检测登录|打开登录网页|环境自检|工程对话 ↗|启动与工程切换|系统输入|重新检测|手动指定位置|打开安装说明"],[0,"额度管理","今日工程用量|额度阈值|额度管理|暂停 Agent 消耗|重新开启 Agent|保持暂停|知道了，继续|关闭"],[0,"阶段审批","当前审批阶段|查看审件|定位到 Pr|审核记录|反馈记录|标为已处理|重新打开|修改意见|保存批注|确认下一步 →|确认通过|确认执行|关闭"],[0,"兼容入口","兼容与网页入口|多轨时间轴|查看本阶段清单|退回修改|确认退回|提交审核|确认交付|生成 Premiere 分轨 XML"],[0,"旧版生成工具","旧版工具说明|制作方式|参考图|本地图片路径|场景|画幅适配|画面和动作要求|候选时长（秒）|已核对发送内容，同意使用当前 Agent 账号额度|生成动画候选|采用|Agent 优化提示词|生成 1 张候选图"]]){
    for(const name of labels.split('|')){
     const pos=catalog.length+1
     catalog.push({id:'F'+String(pos).padStart(3,'0'),n,area,name,pos})
    }
   }
  }
  return catalog
 }
 const norm=x=>(x||'').replace(/[＋+↗…（）()。·\s]/g,'').toLowerCase()
 function indexEntry(entry){
  const {area,name,n,pos,id}=entry
  const notice=t=>node(openBox(name),'p','',t)
  if(!n){
   if(pos>=572)return notice('这是旧版或网页端的兼容项，当前 Premiere 面板未启用。请使用制作目录中的现有工具。')
   if([538,539,540,546].includes(pos))return notice('启动、重连位于 Premiere 扩展外框顶部。双击启动，单击重连。重连前请保存输入。')
   if(pos===547)return notice('在支持的文本框内使用系统输入法。系统输入窗口仅在需要时出现。')
   const key=pos===545?'projectChat':pos===541||pos===542||pos===543?'chatLogin':pos<=550?'acDiagnostics':pos<=558?'acQuota':pos===560?'sheet':pos===561?'linkPr':pos>=562&&pos<=565?'history':pos===566?'memo':pos===567?'save':'approve'
   const x=$(key)
   if(x&&!x.closest('[hidden]')&&x.getClientRects().length){jump(x,area);return}
   return notice('位于「'+area+'」。登录、进度和确认窗口只在对应任务或账号状态下显示。')
  }
  const g=$('steps').querySelector('[data-stage="'+n+'"]')
  if(!g||g.disabled)return notice(n===4?'只有生成需求已登记时才显示「生成审看」。新素材也可以在「Agent 生成素材」中查看。':'此工程当前未开放「'+names[n]+'」。')
  if(studioBusy||soundBusy||work)return notice('任务正在处理。完成后再切换板块。')
  run(async()=>{
   if(s.phase!==n)await switchStage(n)
   if(s.phase!==n)return
   refresh()
   const span=locate(area)
   const scope=span?.matches('textarea,input,button,select')?span.closest('article')||span:span
   const exact=x=>{
    if(!x||x.closest('[hidden],[style*="display: none"],[style*="display:none"]'))return false
    const label=x.closest('label')?.firstChild?.nodeValue
    return [x.title,x.getAttribute('aria-label'),label,x.matches('button,summary')?x.textContent:'',x.placeholder].some(t=>!!t&&norm(t)===norm(name))
   }
   const lookup=root=>root&&[...root.querySelectorAll('button,summary,input:not([type=file]):not([type=hidden]),textarea,select')].find(exact)
   let target=lookup(scope)
   if(!target&&!['采用','预览','替换','删除','移除','更换','关闭','试听','重新生成','推理强度'].includes(name))target=lookup(section)
   if(pos===314&&!target){if(span)jump(span,area);return notice('先克隆声音或为角色采用音色，再填写自由配音文本。音色选择框会在满足这两项条件时出现。')}
   if(target)jump(target,area)
   else if(span&&!span.closest('[hidden]'))jump(span,area)
   else return notice('请先在「'+names[n]+'」准备对应的素材、候选或草稿，再使用「'+area+'」。')
   if(!target||target.disabled){
    let note='按对应任务状态显示'
    if(pos>=26&&pos<=34)note='请先查看 AI 导演方案'
    else if(pos>=259&&pos<=273)note='请先展开音色库'
    else if(pos>=317&&pos<=326)note='勾选并生成配音后选择对应台词'
    else if(pos>=507&&pos<=531)note='商业片与模板集中在视觉包装'
    else if(pos>=327&&pos<=331)note='点击发音词典查看'
    else if(pos===81)note='自然口语润色完成后可用'
    else if(pos>=38&&pos<=53)note='任务或草稿存在后显示'
    say(id+' · '+name+' / '+area+' · '+note)
   }
  })
 }

 function search(only){
  if(!doc.classList.contains('acDesk')){layout(true);return}
  if(!s||!$('modal').hidden||!$('accountGate').hidden)return
  drawer(false)
  const host=openBox(only===true?'全局与审批':'找功能')
  const q=node(host,'input','acSearch');q.placeholder='输入功能名或编号，如 断点、音色、F204'
  const out=node(host,'div','acResults')
  const items=[]
  const add=(label,words,fn)=>items.push([label,words,fn])
  if(only!==true){
   for(const [n,arr] of Object.entries(groups)){
    const num=Number(n)
    const stageButton=$('steps').querySelector('[data-stage="'+n+'"]');if(!stageButton||stageButton.disabled)continue
    for(const pair of arr){
     const [name,keys]=pair.split('|')
     add(names[n]+' / '+name,keys,()=>run(async()=>{
      if(s.phase!==num)await switchStage(num)
      if(s.phase!==num)return
      refresh();jump(locate(name),name)
     }))
    }
   }
   const shown=new Set()
   for(const x of section.querySelectorAll('button,summary,select,textarea,input:not([type=hidden]):not([type=file])')){
    if(x.closest('[hidden],#acTabs,[style*="display: none"],[style*="display:none"]')||x.disabled)continue
    const name=(x.getAttribute('aria-label')||x.title||(x.matches('button,summary')?x.textContent:x.closest('label')?.firstChild?.nodeValue)||x.placeholder||'').trim().slice(0,52)
    if(!name||shown.has(name))continue
    shown.add(name);add('当前页面 / '+name,'',()=>jump(x,name))
   }
  }
  const diag=[...$('head').querySelectorAll('button')].find(e=>e.textContent==='环境自检')
  if(diag&&!diag.id)diag.id='acDiagnostics'
  for(const [name,id] of globalKeys){const x=id==='acDiagnostics'?diag:$(id);if(x&&!x.closest('[hidden]')&&x.getClientRects().length)add('全局 / '+name,x.textContent,()=>jump(x,name))}
  add('布局 / 切换到经典布局','恢复旧版',()=>layout(false))
  function render(){
   out.textContent=''
   const term=q.value.trim().toLowerCase().replace(/\s+/g,'')
   for(const [label,keys,cb] of items){
    if(!(label+keys).toLowerCase().replace(/\s+/g,'').includes(term))continue
    const b=btn(out,'',label,()=>{close();cb()})
    if(keys&&term)node(b,'small','',keys.slice(0,72))
   }
   if(term){
    const key=norm(term),id=/^f\d{1,3}$/.test(key)?'F'+key.slice(1).padStart(3,'0'):null
    for(const c of directory()){
     if(only===true&&c.n)continue
     if(id?c.id!==id:(!key||!norm(c.name).includes(key)))continue
     const b=btn(out,'',c.id+' · '+c.name,()=>{close();indexEntry(c)})
     b.dataset.acIndex=c.id
     node(b,'small','',(names[c.n]||'全局与审批')+' / '+c.area+(c.pos>=572?' · 仅说明':' · 定位'))
    }
   }
   if(!out.children.length)node(out,'small','','没有找到。部分功能仅在对应任务或素材就绪后开放。')
  }
  q.oninput=render;render();q.focus()
 }
 let on=true;try{on=localStorage.getItem('aicut.layout')!=='classic'}catch{}
 layout(on)
}
if(embedded)queueMicrotask(installDesk)

// Optional look recipes, composed locally. No task or generation is started here.
function acCompose(host,field,mode){
 const recipes={
  '连贯运镜 · 主体入场':'以主体动作作剪接锚点，中景同轴跟进到近景。保留视线、屏幕运动方向、主光侧与道具位置，结束留出稳定帧。',
  '微距产品 · 光影揭晓':'低机位微距拍摄产品边缘，侧逆光勾出轮廓。焦点由材质移向品牌字标，镜头减速停稳，保留原包装和真实文字。',
  '访谈纪实 · 视线衔接':'平视中近景，人物看向画内，柔和侧光。先听完原声再切手部细节，回到同侧机位，切勿越轴。',
  '中国工艺 · 材质接力':'同一主体、轮廓和运动方向。微距跟随墨线，沿同一曲线接到瓷面反光、绣线针脚和镂空剪纸。交接处保持构图，末尾留白落款。',
  'IP 标志 · 极简轮廓':'按给定品牌或原创角色提炼一处识别特征。圆润几何轮廓、两种主色、正负形清晰，缩至 32 像素仍可辨认。单个主体居中，无多余文字，保留安全边距。',
  'IP 标志 · 柔光立体':'沿用原有轮廓比例与识别点，仅以柔和侧光、浅浮雕和窄边高光表现材质。简化小尺寸细节，保留主色及透明边缘，不改原标志文字。'
 }
 const g=el(host,'details',null);g.className='acGuide'
 el(g,'summary',mode==='script'?'镜头语言与连续性':'镜头语言与 IP 设计')
 const choices=Object.keys(recipes).filter(k=>mode!=='script'||!k.startsWith('IP'))
 const sel=crSelect(g,choices.map(k=>[k,k]));sel.title='镜头配方'
 const hint=el(g,'small',''),info=el(g,'small','只追加文字。不会生成素材、改写时间轴或发送请求。')
 sel.onchange=()=>hint.textContent=recipes[sel.value];sel.onchange()
 const b=el(g,'button',mode==='script'?'追加到运镜转场动效':'追加到创作要求')
 b.onclick=()=>{
  const x=field(),v=recipes[sel.value]
  if(!x||x.disabled||x.readOnly)return
  if(x.value.includes(v)){info.textContent='当前描述已包含此段。';return}
  const text=[x.value,v].filter(Boolean).join('\n')
  if(x.maxLength>0&&text.length>x.maxLength){info.textContent='已接近字数上限，请精简原文。';return}
  x.value=text;x.dispatchEvent(new Event('input',{bubbles:true}));info.textContent='已追加，原文保留，可继续修改。'
 }
}
function acSuggest(type,style,copy,title,example){
 const card=el(example.parentElement,'details',null);card.className='acGuide';example.after(card)
 el(card,'summary','按创意推荐风格 · 本机')
 const description=el(card,'small','读取当前创意与文案，推荐已有方案。只切换预设，不生成。')
 const row=el(card,'div',null);row.className='acTools'
 const candidates=title?[
 [/姓名|人名|职务|嘉宾|采访/,'人名条','曲线路径文字'],[/输入|搜索|打字/,'搜索框输入','遮罩文字揭示'],[/\d|金额|增长|规模/,'数字冲击','数字增长'],[/重音|节拍|口播|强调|歌词/,'逐词重音','关键词重构'],[/标题|揭晓|开场/,'行间接力','高张力动态文字'],[/.*/,'极简发布会排版','逐字弹簧动画']
 ]:[
 [/声波|节拍|音乐|声音|频谱/,'声音脉冲','无缝循环动画'],[/水墨|纸|刺绣|瓷|非遗/,'墨线入画','水墨描绘与揭示'],[/标志|吉祥物|logo|\bIP\b/i,'标志呼吸','品牌揭晓'],[/鼠标|点按|录屏|界面|操作|软件|截图/,'局部聚焦演示','软件操作演示'],[/数据|图表|增长|年度/,'数据叙事动画','数字增长'],[/原理|流程|步骤/,'SVG 原理演绎','动态章节卡'],[/产品|新品|发布|包装/,'形态接力','电影化产品运镜'],[/.*/,'形态接力','动态章节卡']
 ]
 const previous=new Set()
 function suggest(){
  const [,first,second]=candidates.find(([test])=>test.test(style.value+' '+copy.value))
  row.textContent=''
  const names=[first,second].sort((a,b)=>Number(previous.has(a))-Number(previous.has(b)))
  for(const name of names){
   const item=Array.from(type.options).find(o=>o.text===name)
   if(!item)continue
   const b=el(row,'button',name)
   b.onclick=()=>{
    if(type.disabled)return
    type.value=item.value;type.dispatchEvent(new Event('change',{bubbles:true}));previous.clear();previous.add(name)
    description.textContent='已选「'+name+'」。可修改参数，点击生成预览后再决定是否采用。'
   }
  }
 }
 card.ontoggle=()=>{if(card.open)suggest()}
 for(const f of [style,copy])f.addEventListener('input',()=>{if(card.open)suggest()})
}
function acMotionInputs(form,type,title){
 if(title)return {values:()=>({}),fields:[]}
 const panel=el(form,'div',null);panel.className='acGuide';panel.hidden=true
 const text=el(panel,'small','')
 const audio=el(panel,'div',null),load=el(audio,'button','读取本工程声音候选'),sel=el(audio,'select',null)
 sel.title='驱动动画的本地音频'
 const offset=crInput(audio,'从第几秒开始','number');offset.title='音频起点（秒）';offset.min=0;offset.step=.1;offset.value=0
 const focus=el(panel,'div',null),fields=[load,sel,offset]
 const range=(title,v)=>{const l=el(focus,'label',title),o=el(l,'output',v+'%'),r=el(l,'input',null);r.type='range';r.title=title;r.min=5;r.max=95;r.value=v;r.oninput=()=>o.textContent=r.value+'%';fields.push(r);return r}
 const x=range('聚焦位置 X',50),y=range('聚焦位置 Y',50)
 acFocusMap(focus,x,y)
 let rev=null
 load.onclick=async()=>{
  if(load.disabled)return
  load.disabled=true
  try{
   const bank=await api('/sound')
   if(!panel.isConnected)return
   rev=bank.rev;sel.textContent=''
   for(const [i,u] of bank.items.entries())el(sel,'option',u.name).value=i
   text.textContent=sel.options.length?'仅提取选段的本地响度曲线。成品不含音轨，采用时请对齐原音频。':'请先在「音乐音效」上传或检索音频。'
  }catch(e){text.textContent=e.message}finally{load.disabled=false}
 }
 type.addEventListener('change',()=>{
  const name=type.value;audio.hidden=name!=='声音脉冲';focus.hidden=name!=='局部聚焦演示';panel.hidden=audio.hidden&&focus.hidden
  text.textContent=audio.hidden?'按原图百分比调整缩放中心。未上传设计素材时聚焦文字。':'选择现有工程的本地候选。仅使用响度，不复制或合成音频。'
 })
 return {fields,values:()=>{
  if(type.value==='声音脉冲'){
   if(!sel.value||!Number.isFinite(offset.valueAsNumber)||offset.valueAsNumber<0)throw Error('请读取并选择本工程声音候选，起点须为非负秒数。')
   return {pulse:{rev,index:+sel.value,start:+offset.value}}
  }
  if(type.value==='局部聚焦演示')return {focus:[+x.value,+y.value]}
  return {}
 }}
}
function acAxes(fine){
 const panel=el(fine,'details',null);panel.className='acGuide';el(panel,'summary','手动指定精修参数（可选）')
 const picks={}
 for(const name of ['设计变化','运动强度','信息密度']){
  const label=el(panel,'label',null),on=el(label,'input',null);on.type='checkbox';on.style.width='auto'
  el(label,'span',name);const o=el(label,'output','自动'),r=el(panel,'input',null)
  r.type='range';r.min=1;r.max=10;r.value=5;r.title=name
  r.oninput=()=>{on.checked=true;o.textContent=r.value}
  on.onchange=()=>{o.textContent=on.checked?r.value:'自动'}
  picks[name]=[on,r]
 }
 el(panel,'small','勾选的数值优先于自动建议。仅适用读取这些参数的模板，自定义源工程可能无变化。')
 return ()=>Object.fromEntries(Object.entries(picks).filter(([,v])=>v[0].checked).map(([k,v])=>[k,+v[1].value]))
}
// The diagram is schematic. It does not open a file, render or sample a frame.
function acMotionMap(form,type){
 const strip=el(form,'div',null)
 strip.className='acMotionMap'
 form.prepend(strip)
 strip.innerHTML='<svg aria-hidden="true" viewBox="0 0 820 110" preserveAspectRatio="xMidYMid meet"><path stroke="#457968" fill="none" stroke-width="1.25" d="M88 73 C202 73 238 28 383 45 S590 84 724 39"/><path stroke="#8ce9ca" stroke-dasharray="3 6" fill="none" stroke-width="1.6" d="M88 73 C202 73 238 28 383 45 S590 84 724 39"/><g fill="#8ce9ca"><circle cx="88" cy="73" r="6"/><circle cx="383" cy="45" r="4"/><circle cx="724" cy="39" r="7"/></g><g fill="none" stroke="#5aa88d"><circle cx="724" cy="39" r="19"/><circle cx="724" cy="39" r="31"/></g><path fill="#e9fff7" stroke="#0f3027" stroke-width="2" d="M724 39l25 14-12 3 7 13-6 3-7-13-7 8z"/><g fill="#bde8d8" font-size="13"><text x="88" y="49">01　入场</text><text x="383" y="25">02　引导</text><text x="644" y="91">03　落稳</text></g></svg>'
 const caption=el(strip,'div',null)
 const update=()=>{
  const key=type.options[type.selectedIndex]?.text||''
  const words={
   '声音脉冲':['采样','脉冲','淡出'],'局部聚焦演示':['全景','聚焦','还原'],'墨线入画':['落笔','显影','定格'],'标志呼吸':['入场','微弹','呼吸'],'形态接力':['起点','展开','揭晓']
  }[key]||['入场','引导','落稳']
  strip.querySelectorAll('text').forEach((e,i)=>e.textContent='0'+(i+1)+'　'+words[i])
  caption.textContent='动效示意　/　'+key
 }
 type.addEventListener('change',update);update()
}
function acFocusMap(host,x,y){
 const dims=String(s.size||'').match(/(\d+)\s*[x×*]\s*(\d+)/i)
 const ratio=dims&&+dims[1]&&+dims[2]?+dims[1]/+dims[2]:16/9
 const pad=el(host,'div',null);pad.className='acFocusMap'
 const board=el(pad,'div',null);board.tabIndex=0;board.setAttribute('role','group')
 board.setAttribute('aria-label','聚焦点示意。点击或用方向键移动，按住 Shift 每次移动五个百分点。')
 board.style.width='min(100%,'+Math.round(Math.min(400,190*ratio))+'px)';board.style.aspectRatio=String(ratio)
 const pin=el(board,'i',null);pin.setAttribute('aria-hidden','true')
 const note=el(pad,'small',null)
 const update=()=>{
  pin.style.left=x.value+'%';pin.style.top=y.value+'%'
  note.textContent='聚焦点示意 · X '+x.value+'%　Y '+y.value+'%　点击定位或用方向键微调'
 }
 const move=(u,v)=>{
  if(x.disabled||y.disabled)return
  x.value=Math.round(u);y.value=Math.round(v)
  for(const input of [x,y])input.dispatchEvent(new Event('input',{bubbles:true}))
 }
 board.onclick=e=>{const r=board.getBoundingClientRect();if(r.width&&r.height)move(100*(e.clientX-r.left)/r.width,100*(e.clientY-r.top)/r.height)}
 board.onkeydown=e=>{
  const d=e.shiftKey?5:1,step={ArrowUp:[0,-d],ArrowDown:[0,d],ArrowLeft:[-d,0],ArrowRight:[d,0]}[e.key]
  if(!step||e.isComposing)return
  e.preventDefault();e.stopPropagation();move(+x.value+step[0],+y.value+step[1])
 }
 for(const r of [x,y])r.addEventListener('input',update)
 host.prepend(pad);update()
}

let studioLastPick=''
function studioFollow(){
 if(!studioData||studioBusy||studioDirty||work||!$('modal').hidden)return
 const [t,a,b,pos,name,seq,id]=latest.split('|')
 if(!id||!(t==='V1'||s.phase===2&&t==='A1')||studioLastPick===seq+id)return
 studioLastPick=seq+id
 let j=studioData.shots.findIndex(c=>c.start===+a&&c.end===+b)
 if(j<0&&s.phase===2)j=studioData.shots.findIndex(c=>c.start<=+pos&&c.end>+pos)
 if(j<0&&studioData.name==='当前项目'){
  let shot=s.clips.find(q=>q.a===+a&&q.b===+b)?.shot
  j=studioData.shots.findIndex(c=>c.id===shot)
 }
 if(j<0)return
 studioIndex=j
 if(s.phase===2){
  let turn=studioData.dialogue.find(t=>t.index===j)
  if(turn){voiceFocus=turn.key;voiceFilter=voiceQuery='';selectedActor=turn.roles[0];drawStudio();let block=$('studio').querySelector('[data-turn="'+turn.key+'"]');if(block)block.scrollIntoView({block:'nearest'})}
  return
 }
 if(s.phase===3)return
 if(s.phase===5){
  let items=$('studio').querySelectorAll('.stack > article')
  if(items[j])items[j].scrollIntoView({block:'nearest'})
 }else drawStudio()
}
if(embedded)setInterval(()=>window.parent.postMessage('director-ready','*'),4000)
