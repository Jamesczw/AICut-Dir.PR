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
let selectedActor='',studioResolve=null
function studioConfirm(message){
 return new Promise(resolve=>{
  studioResolve=resolve
  el(openBox('确认当前序列操作'),'p',message)
  let b=el($('bar'),'button','确认执行');b.className='primary';b.onclick=()=>{studioResolve=null;close();resolve(true)}
 })
}
let studioData,studioIndex=0,studioDirty=false,studioBusy=false
const productionPages=[1,2,3,5,6,10,11],studioCue=new Map()
function statusStudio(t){if($('studioMsg'))text('studioMsg',t)}
let astraAllowed=false
async function authorizeAstra(level='low'){
 if(level!=='low'&&!await studioConfirm('本次使用 GPT-6.3 Astra · '+levels[level]+'，可能消耗更多额度和时间。继续？'))throw Error('已取消')
 if(!astraAllowed)astraAllowed=await studioConfirm('本次面板会话中，AI 操作将通过本机 Codex 的 ChatGPT 登录调用 GPT-6.3 Astra（默认轻度，其他强度另行确认），消耗模型额度。按操作发送分镜文本、字幕转写、生成要求、候选与剪辑缩略图、音频文件名、声学特征及时间信息。完整视频和音频留在本机。是否允许？')
 if(!astraAllowed)throw Error('未启用 Astra，已取消本次操作')
}
async function studioCall(op,extra={},file=null){
 if(['script','voice','search','supplement','cut','pack','generate'].includes(op)){
  const level=['search','supplement','cut','generate'].includes(op)?strength():'low';await authorizeAstra(level);statusStudio('GPT-6.3 Astra · '+levels[level]+' · 正在处理，请勿切换序列…')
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
 if([5,10].includes(s.phase))studioLastPick=''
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
 await studioCall('get');studioIndex=Math.max(0,Math.min(studioIndex,studioData.shots.length-1));drawStudio()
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
    }else if(p.text)statusStudio(p.text)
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
function drawStudio(){
 let box=clear('studio'),d=studioData,n=s.phase,c=d.shots[studioIndex],top=el(box,'div',null),bar=el(top,'div',null)
 if(n===6||n===10){
  const launch=el(bar,'button','打开 Remotion Studio ↗'),info=el(bar,'small','')
  launch.className='primary'
  const receive=el(bar,'button','读取 Studio 并预览'),area=el(top,'div',null)
  receive.onclick=()=>run(async()=>{
   const origin=scope,version=s.version
   receive.disabled=true;info.textContent='正在读取最新回传，按当前序列画幅渲染…'
   try{
    const r=await api('/motion',{op:'studioPreview',version})
    if(origin!==scope)return
    area.textContent='';info.textContent=r.output
    const preview=el(area,'video',null);preview.controls=true;preview.src=r.url;preview.style.cssText='width:100%;max-height:260px'
    const apply=el(area,'button','采用到播放头上方空轨')
    apply.onclick=()=>run(async()=>{
     if(origin!==scope)throw Error('当前序列已改变')
     apply.disabled=true
     try{info.textContent=(await api('/motion',{op:'apply',version,key:r.key})).message}
     catch(e){info.textContent=e.message+' · 请核对序列后再操作'}
    })
   }catch(e){info.textContent=e.message}finally{receive.disabled=false}
  })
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
   if(op==='reference'&&!await studioConfirm('请仅使用本人或已获授权的声音。样声将保存到本地项目，用于识别和克隆，不上传云端。确认拥有授权并继续？'))return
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
 if(!c&&n!==1){
  const help={5:'动作匹配、音乐卡点与口播精剪',6:'运动方向转场与 Three.js 粒子动画'}
  if(help[n])el(top,'b',help[n])
  el(top,'p','请先上传分镜脚本，或把素材放入当前序列 V1 后重新点击本阶段。');return
 }
 if(n===2){
  if(d.directorAudio?.length){
   const details=el(box,'details',null);el(details,'summary','导演编排 · A1 原声 '+d.directorAudio.length+' 段')
   for(const v of d.directorAudio)el(details,'small',cutTimecode(v.start)+' – '+cutTimecode(v.end)+' · '+v.name+' · 源入 '+v.offset.toFixed(3)+'s · '+v.cue)
  }
  let a=article(),tools=row(a)
  fileBtn(tools,'上传样声','reference','.mp3,.wav,.aac,.flac,.m4a,.ogg').className='primary'
  el(a,'small','建议 5–8 秒清晰中文单人干声，无配乐、混响和其他人声。样声与原文仅在本机处理。')
  if(d.reference){el(a,'b',d.refName);audio(a,d.reference)}
  const engine={value:'gpt'}
  el(a,'small','GPT-SoVITS · '+(d.gptReady?'本地 GPU':d.gptStatus||'尚未安装完成'))
  let ref=el(el(a,'label','样声原文 · 请逐字核对'),'textarea',null)
  ref.value=d.refText||'';ref.rows=2;ref.maxLength=350;ref.placeholder='上传后自动识别，也可手动输入样声实际说的内容'
  let options=()=>({engine:engine.value,refText:ref.value.trim()})
  let clone=btn(a,'克隆声音',()=>action('clone',options()),true)
  if(d.preview){el(a,'small','克隆试听 · '+(d.engine==='gpt'?'GPT-SoVITS':'ZipVoice'));audio(a,d.preview)}
  field(a,'style','配音风格需求','以样声为准，可补充语速和节奏要求',d.style)
  if(!c)return
  let q=article(),head=row(q),actor=el(head,'select',null)
  actor.style.cssText='flex:1 1 125px;width:auto';actor.title='选择角色'
  if(!d.roles.includes(selectedActor))selectedActor=d.roles[0]||''
  for(let r of d.roles)el(actor,'option',(d.bindings[r]?.sample?'✓ ':'')+r).value=r
  actor.value=selectedActor
  actor.onchange=()=>{let r=actor.value;studioJob(async()=>{selectedActor=r;drawStudio()})}
  let adopt=btn(head,'采用克隆音色',()=>action('bind',{role:selectedActor,...options()}),true)
  let current=d.bindings[selectedActor]
  el(q,'small',current?.sample?'已采用 · '+current.name+' / '+current.engine:'该角色尚未绑定音色')
  audio(q,current?.sample)
  const selectionId=JSON.stringify([scope,d.cutEpoch,d.directorDraft,s.version])
  if(!turnSelections.has(selectionId))turnSelections.set(selectionId,new Set())
  const selected=turnSelections.get(selectionId),checks=new Map(),pickTools=row(q)
  const mark=(label,test)=>{let b=el(pickTools,'button',label);b.onclick=()=>{selected.clear();for(let t of d.dialogue)if(test(t))selected.add(t.key);ready()}}
  mark('仅选修改台词',t=>d.shots[t.index]?.impact?.some(v=>v.includes('配音'))&&t.text.trim())
  mark('全部选择',t=>t.text.trim());mark('当前角色全选',t=>t.roles.includes(selectedActor)&&t.text.trim())
  mark('仅选修改项',t=>checks.get(t.key)?.closest('article').querySelector('.words').value!==undefined&&checks.get(t.key).closest('article').querySelector('.words').value!==t.text||t.modified)
  mark('清空选择',()=>false)
  let list=el(q,'div',null);list.style.cssText='max-height:44vh;overflow:auto;display:grid;gap:10px'
  for(let t of d.dialogue.filter(v=>v.roles.includes(selectedActor))){
   let block=article(list);block.dataset.turn=t.key
   const label=el(block,'label',null),box=el(label,'input',null);box.type='checkbox';box.style.width='auto'
   checks.set(t.key,box);box.onchange=()=>{box.checked?selected.add(t.key):selected.delete(t.key);ready()}
   el(label,'b',t.shot+' · '+t.roles.join('、')+(t.modified?' · 已修改':''))
   const result=d.voiceResults?.[t.key]
   if(result){
    el(block,'small',(result.lastError||result.status)+' · '+(result.seconds||0)+' 秒 · '+result.text)
    audio(block,result.sample)
    if(result.pending&&result.sample){
     const inputs=row(block),start=frameField(inputs,'替换入点',result.start),end=frameField(inputs,'替换出点',result.end)
     btn(block,'手动采用此句',async()=>{
      const a=cutFrames(start.value),b=cutFrames(end.value)
      const seq=await api('/studio',{op:'target',mode:'voiceFile',version:s.version})
      if(await studioConfirm('仅写入 A1 '+cutTimecode(a)+' 至 '+cutTimecode(b)+'，将替换区间完全一致的片段。确认采用试听版本？'))await action('voicePlace',{turn:t.key,stamp:result.stamp,start:a,end:b,target:seq.target})
     })
    }
   }
   for(let [k,label,v] of [['words','台词',t.text],['direction','读音说明',t.note],['who','角色（合读用顿号分隔）',t.roles.join('、')]]){
    let a=el(el(block,'label',label),k==='who'?'input':'textarea',null);a.className=k;a.value=v
    if(k==='direction')a.placeholder='请输入配音情绪风格、语速等'
    a.oninput=()=>{studioDirty=true;statusStudio('台词待保存');if(k==='who'){voice.disabled=true;adopt.disabled=true}}
   }
  }
  btn(q,'保存编辑',()=>{drawStudio();statusStudio('角色与台词已保存')})
  const hint=el(q,'small','')
  let r=row(article())
  let summary=el(q,'small','生成前会读取当前序列 V1 的实际剪点。')
  const inspect=async()=>{
   let seq=await api('/studio',{op:'target',mode:'voice',version:s.version})
   summary.textContent=seq.project+' / '+seq.name+' · V1 '+seq.count+' 段 → '+seq.shots+' 镜 · '+cutTimecode(seq.first)+' 至 '+cutTimecode(seq.last)+' · '+seq.method
   return seq
  }
  btn(q,'检查粗剪时间轴',async()=>{await inspect();statusStudio('检查完成 · '+summary.textContent)})
  let voice=btn(r,'生成旁白配音',async()=>{
   const keys=[...selected];if(!keys.length)return
   const seq=await inspect()
   if(await studioConfirm(summary.textContent+'。只生成所选 '+keys.length+' 句，按已保存的台词写入 A1。超长或边界不明只保留候选，继续？')){
    await studioCall('voice',{target:seq.target,selected:keys})
    for(const key of keys)if(studioData.voiceResults?.[key]?.sample&&!studioData.voiceResults[key].lastError)selected.delete(key)
    drawStudio()
   }
  },true)
  function ready(){
   clone.disabled=!d.gptReady||!d.reference||!ref.value.trim()
   adopt.disabled=!selectedActor||!d.preview||engine.value!==d.engine||ref.value.trim()!==d.refText
   for(const [k,b] of checks)b.checked=selected.has(k)
   const missing=[...new Set(d.dialogue.filter(t=>selected.has(t.key)).flatMap(t=>t.roles))].filter(r=>!d.bindings[r]?.sample)
   hint.textContent=missing.length?'选中角色待绑定音色 · '+missing.join('、'):'仅处理勾选的台词，明显过长的配音留作候选。'
   voice.disabled=!selected.size
   voice.textContent='生成旁白配音（已选 '+selected.size+' 句）'
  }
  ref.oninput=()=>{ready();statusStudio('点击「克隆声音」更新试听')};ready()
  fileBtn(r,'上传音频','voiceFile','.mp3,.wav,.aac,.flac,.m4a,.ogg')
  el(r.parentNode,'small','先粗剪，再按 V1 实际剪点分句写入 A1，保留其他轨道。上传整片音频可跳过克隆。');audio(r.parentNode,d.audio)
  r.parentNode.appendChild(voice)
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
  dir.oninput=()=>go.disabled=!dir.value.trim()||!d.directorDraft;dir.oninput()
  btn(bar,'刷新序列',()=>action('get'))
  el(top,'small','扫描本机视频和图片。Codex 接收新素材抽帧、文件名与镜头说明，手动改动的镜头可能另取一帧。匹配后只铺到画面上方可用的空轨，保留原音轨。')
  if(!d.directorDraft)el(top,'p','请先完成导演初剪并写入当前序列。')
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
  if(s.directorMode!=='manual')control(top,'button','返回 Codex 导演剪辑',()=>switchStage(11))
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
   if(!live){el(a,'small',q.placementError||q.sourceNote||'请先完成导演初剪，刷新当前镜头。');return}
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
    if(!await studioConfirm('将当前镜头、相邻边界和候选缩略图及台词发给 Codex 分析，不写轨。继续？'))return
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
  el(a,'small','优先使用 Pr 原生运动和不透明度关键帧。其他风格由Astra 选配并在本地渲染替换。')
  btn(a,'AI 生成',async()=>{if(await studioConfirm('应用到当前序列的对应 V1 镜头，渲染模式会覆盖该片段。继续？'))await action('pack')},true)
  transitionTools(box)
  animationPanel(box,c)
 }
}

let studioLastPick=''
function studioFollow(){
 if(!studioData||studioBusy||studioDirty||work||!$('modal').hidden)return
 const [t,a,b,pos,name,seq,id]=latest.split('|')
 if(!id||t!=='V1'||studioLastPick===seq+id)return
 studioLastPick=seq+id
 let j=studioData.shots.findIndex(c=>c.start===+a&&c.end===+b)
 if(j<0&&studioData.name==='当前项目'){
  let shot=s.clips.find(q=>q.a===+a&&q.b===+b)?.shot
  j=studioData.shots.findIndex(c=>c.id===shot)
 }
 if(j<0)return
 studioIndex=j
 if(s.phase===2){
  let turn=studioData.dialogue.find(t=>t.index===j)
  if(turn){selectedActor=turn.roles[0];drawStudio();let block=$('studio').querySelector('[data-turn="'+turn.key+'"]');if(block)block.scrollIntoView({block:'nearest'})}
  return
 }
 if(s.phase===3)return
 if(s.phase===5){
  let items=$('studio').querySelectorAll('.stack > article')
  if(items[j])items[j].scrollIntoView({block:'nearest'})
 }else drawStudio()
}
if(embedded)setInterval(()=>window.parent.postMessage('director-ready','*'),4000)
