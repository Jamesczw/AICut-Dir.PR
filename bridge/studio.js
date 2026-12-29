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
  await studioFlush();statusStudio(msg);$('studioMsg').scrollIntoView({block:'nearest'})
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
  launch.onclick=async()=>{
   launch.disabled=true;info.textContent='正在启动本机 Studio…'
   try{const r=await api('/open-remotion',{op:'open'});info.textContent=r.message}
   catch(e){info.textContent=e.message}finally{launch.disabled=false}
  }
 }
 bar.className='row';if(n===10){drawRelay(box,d);return}if(n!==6&&n!==11)effortUI(top,n)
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
    note.style.color='var(--mint)'
    try{
     await studioJob(async()=>{
      await studioCall('reference',{index:j},f)
      drawStudio()
      $('sampleStatus')?.scrollIntoView({block:'nearest'})
     },'正在导入样声 · '+f.name)
     if(note.isConnected)fail($('studioMsg')?.textContent||'未完成导入，请重新选择样声。')
    }finally{samplePending=false}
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
  el(r,'b','音画铺排')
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
  const visual=el(a,'details',null);el(visual,'summary','AI 画面设计 · 依据分镜自动整理')
  for(const [k,v] of Object.entries(c.design||{}))el(visual,'p',k+' · '+v)
  const sheet=row(visual)
  for(const shot of d.shots.slice(studioIndex,studioIndex+8)){
   const src=d.library[shot.pick]?.poster
   if(src){const im=el(sheet,'img',null);im.src=src;im.title=shot.id;im.style.width='22%'}
  }
  for(let [key,label] of Object.entries({original:'文案原句',line:'台词',voice:'旁白',desc:'画面描述',scale:'景别',sfx:'音效',move:'运镜转场动效',title:'花字'})){
   field(a,key,label)
   if(key==='move')el(a,'small','在「视觉包装」执行 · 优先使用 Premiere 原生效果，其次由 AI 选配渲染').className='hint'
   if(key==='title')el(a,'small','在「字幕花字」执行').className='hint'
  }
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
 if(!c&&n===6){animationPanel(box);return}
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
  let head=article()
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
  const cloneArea=group(head,'克隆新音色 · 样声与试音',!assigned?.sample||!!d.reference)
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
  const styleBox=group(head,'配音风格与高级参数 · '+role)
  const presets=['AI 自动匹配','商业宣传','大气纪录片','自然对话','活力短视频','科技未来','温暖治愈','新闻播报','悬疑反转','激情号召','自由输入']
  const preset=menu(styleBox,presets,cfg.preset||presets[0])
  field(styleBox,'style','全片配音风格要求','例如前半段疑问，后半段加快节奏，强调数字。',d.style)
  const prefs=()=>({preset:preset.value,fit:fit.checked,normalize:norm.checked,...Object.fromEntries(sliders.map(([k,a])=>[k,+a.value]))})
  let sliders=[]
  for(const [key,name,min,max,step,def] of [['speed','语速 ×',.7,1.3,.05,1],['pitch','音调（半音）',-4,4,.5,0],['gain','音量 dB',-12,6,1,0],['pause','句内停顿（秒）',0,1.5,.05,0]]){
   const out=el(styleBox,'small',null),slider=input(styleBox,'',cfg[key]??def,'range')
   slider.min=min;slider.max=max;slider.step=step;slider.value=cfg[key]??def
   slider.oninput=()=>out.textContent=name+' '+slider.value;slider.oninput();sliders.push([key,slider,def])
  }
  const fit=toggle(styleBox,'自动适配时长，最多加速 15%',cfg.fit!==false),norm=toggle(styleBox,'统一配音响度',cfg.normalize!==false)
  el(styleBox,'button','恢复默认',()=>{preset.selectedIndex=0;fit.checked=norm.checked=true;for(const [,a,v] of sliders){a.value=v;a.oninput()}})
  btn(styleBox,'应用到当前角色',()=>action('voiceSettings',{role,prefs:prefs()}))
  el(styleBox,'small','预设由 Agent 辅助调整语速、音调。具体情绪表现受样声和模型限制。参数修改后请应用。')
  const q=article(),bar2=row(q)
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
  chooseVoice.onchange=()=>ready()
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
  let a=article();el(a,'b','镜头效果');chooser(a);el(a,'small',c.desc)
  field(a,'move','运镜','推近、拉远、平移')
  field(a,'transition','转场','硬切、淡入、闪白')
  field(a,'effect','效果','旋转、暖色、黑白、科技冷色')
  el(a,'small','优先使用 Pr 原生运动和不透明度关键帧。其他风格由Agent 选配并在本地渲染替换。')
  btn(a,'AI 生成',async()=>{if(await studioConfirm('应用到当前序列的对应 V1 镜头，渲染模式会覆盖该片段。继续？'))await action('pack')},true)
  transitionTools(box)
  animationPanel(box,c)
 }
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
