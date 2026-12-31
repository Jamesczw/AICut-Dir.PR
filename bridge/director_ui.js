function visualBrand(parent){
 const panel=el(parent,'details',null),label=el(panel,'summary','品牌视觉记忆（选填）');panel.dataset.ac='brand'
 let loaded=false
 panel.ontoggle=async()=>{
  if(!panel.open||loaded)return
  loaded=true
  const info=el(panel,'small','正在读取本机品牌库…')
  try{
   let data=await api('/visual-memory',{op:'get'})
   const select=el(panel,'select',null);select.setAttribute('aria-label','本机品牌库')
   const fields={}
   for(const [k,l,h] of [['name','品牌名称','新建请输入新名称，留空保存解除当前工程绑定'],['colors','品牌色','强调、背景、文字，如 #008866 #102338 #FFFFFF'],['font','本机字体','例如 Microsoft YaHei'],['logo','标志原文件','本机 PNG、JPG 或 WebP 路径，品牌定版时使用'],['refs','人物、商品、地点引用库','名称=形象、规格、场景或本机参考图路径，多项用分号隔开'],['guide','视觉规范','构图、色彩、光影、禁用元素，如金色逆光、左侧留白']]){
    fields[k]=crInput(el(panel,'label',l),h)
   }
   function show(b){for(const k in fields)fields[k].value=k==='colors'?(b.colors||[]).join(' '):b[k]||''}
   function draw(){
    select.textContent='';el(select,'option','新建或不绑定品牌').value=''
    for(const b of data.profiles)el(select,'option',b.name).value=b.name
    select.value=data.current.name||'';show(data.current)
    label.textContent='品牌视觉记忆 · '+(data.current.name||'选填')
    info.textContent=data.index+' 条动效名称索引 · 当前品牌 '+data.learned+' 个序列的终稿记录'
   }
   select.onchange=()=>show(data.profiles.find(b=>b.name===select.value)||{})
   draw()
   el(panel,'small','同名保存会更新共用规范，绑定当前工程。品牌色、字体和规范参与 Agent 决策，标志路径仅本机使用。')
   const save=el(panel,'button','保存品牌并应用')
   save.onclick=async()=>{
    save.disabled=true
    try{
     const x={op:'save'}
     for(const k in fields)x[k]=fields[k].value.trim()
     data=await api('/visual-memory',x);draw();info.textContent+=' · 已保存'
    }catch(e){info.textContent=e.message}finally{save.disabled=false}
   }
  }catch(e){loaded=false;info.textContent=e.message}
 }
}
let branching=false
const variantHints={
 多语言改编:'输入目标语言，如英语。复制序列并翻译台词，保留原音，后续在旁白制作中选择音色。',
 自由描述:'写下开场、情绪、转场、必留内容和结尾。',
 电影叙事:'例如远景交代环境，逐步推近人物，保留表演停顿。',
 商业宣传:'例如痛点开场，展示产品与结果，品牌收尾。',
 高级品牌广告:'例如减少快切，用材质特写、克制推镜和留白。',
 快节奏卡点:'例如鼓点处换景，副歌加速，台词保持完整。',
 情绪氛围:'例如从安静到热烈，高潮后留一拍。',
 纪录片:'例如保留现场原声、人物停顿和自然动作。',
 剧情反转:'例如前段隐藏线索，反转处切人物反应。',
 短视频爆款:'例如前三秒展示结果，随后快速交代过程。',
 产品种草:'例如先展示使用场景，再突出细节和体验。',
 知识科普:'例如分步骤展示，关键结论留足阅读时间。',
 极简高级:'例如保持画面留白，减少转场和冗余镜头。',
 动画演绎:'例如用已有动画解释原理，在重点处停留。',
 参考视频风格:'请说明沿用参考片的哪些部分，例如仅参考节奏。',
 更改画幅比例:'请输入横屏、竖屏或方形、比例与分辨率，例如竖屏 9:16 1080×1920，可补充主体位置。'
}
function cutStyles(d,v){
 return [['',v?'继承当前剪辑风格':'AI 自动判断'],...Object.keys(variantHints).filter(k=>v||!['更改画幅比例','多语言改编'].includes(k)).map(k=>[k,k]),...(d.rhythms||[]).map(z=>[z.id,z.name])]
}
function styleHint(sel,v){return variantHints[sel.value]||(sel.value?'说明如何使用本机保存的节奏。':v?'写下新版本要求，例如突出产品细节，保留现场原声。':'描述剪辑风格、必留台词、删减段落与转场。')}
function variantForm(top,d){
 const toggle=el(top,'button','＋ 生成其他剪辑版本'),box=el(top,'article',null)
 toggle.dataset.ac='variant';box.hidden=true;toggle.onclick=()=>box.hidden=!box.hidden
 const style=crSelect(el(box,'label','剪辑风格'),cutStyles(d,true))
 el(box,'small','基于当前剪点调整景别，缩短时选取连续片段。改画幅采用主画面居中铺满、上层等比适配，字幕需检查。')
 const clock=crInput(el(box,'label','目标时长 · '+fpsLabel()),'留空继承 · 时:分:秒:帧')
 const note=el(el(box,'label','版本要求'),'textarea',null);note.rows=3;note.maxLength=1200;note.style.width='100%'
 const result=el(box,'small',''),submit=el(box,'button','生成新版本');submit.className='primary'
 el(box,'small','将新建序列执行剪辑操作，不影响当前序列。')
 let timer=0,serial=0
 function update(){
  clearTimeout(timer);const i=++serial;note.placeholder=styleHint(style,true)
  result.textContent='';submit.disabled=false
  if(style.value!=='更改画幅比例')return
  submit.disabled=true
  timer=setTimeout(async()=>{try{const r=await api('/variant',{op:'preview',request:note.value})
   if(i===serial){result.textContent='识别结果 · '+r.size;submit.disabled=false}
  }catch(e){if(i===serial)result.textContent=e.message}},450)
 }
 style.onchange=note.oninput=update;update()
 submit.onclick=()=>run(async()=>{
  if(branching)return
  const frames=clock.value.trim()?cutFrames(clock.value):0
  if(clock.value.trim()&&!frames)throw Error('请填写有效目标时长')
  if(style.value==='多语言改编'&&!note.value.trim())throw Error('请填写目标语言')
  if(!style.value&&!frames&&!note.value.trim())throw Error('请填写版本要求或选择风格')
  await studioFlush()
  if(style.value!=='更改画幅比例')await authorizeAstra('low')
  branching=true;submit.disabled=true;result.textContent='正在读取当前序列并制作新版本…'
  try{
   const out=await api('/variant',{op:'create',version:s.version,style:style.value,label:style.selectedOptions[0].text,request:note.value,frames})
   window.alert(out.message);location.reload()
  }catch(e){result.textContent=e.message}finally{branching=false;submit.disabled=false}
 })
}

// Native cuts are read only until an explicit, snapshot-bound commit.
function directorPanel(top,d,fileBtn){
 const origin=scope
 const wrap=el(top,'div',null);wrap.id='directorDesk'
 const key='director.input.'+origin
 let pref={}
 try{pref=JSON.parse(sessionStorage.getItem(key)||'{}')}catch(_){}
 const resume=el(wrap,'div',null);resume.className='deskResume'
 el(resume,'small',s.directorMode==='first'?'可直接从左侧进入任意制作板块，也可在这里启动整片剪辑。':'制作窗口已开放 · 当前审批阶段')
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
 if(d.shots.length)control(src,'button','编辑分镜',()=>switchStage(1))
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
 visualBrand(form)
 section('02','导演要求')
 const note=el(form,'textarea',null);note.setAttribute('aria-label','导演要求')
 note.placeholder='描述节奏、必留台词、删减段落和转场。例如先听到地点再切外景，片尾保留原声。'
 note.rows=3;note.maxLength=2400;note.value=pref.note||''
 const area=el(form,'div',null);form.insertBefore(area,src)
 area.dataset.ac='reference';el(area,'b','参考视频（选填）')
 const file=el(area,'input',null);file.type='file';file.hidden=true;file.accept='.mp4,.mov,.m4v,.avi,.webm,.mkv'
 const choose=el(area,'button','＋ 上传参考视频');choose.onclick=()=>file.click()
 const refBox=el(area,'div',null);refBox.hidden=true
 const filename=el(refBox,'small',''),remove=el(refBox,'button','移除')
 const depth=menu(refBox,'分析精度',[['auto','AI 自动判断'],['low','章节'],['medium','主要镜头'],['high','细致拉片']])
 const goal=crInput(refBox,'参考要求，如仅参考节奏，或保留结构替换商品。留空由 AI 判断');goal.maxLength=350
 const assets=el(refBox,'input',null);assets.type='file';assets.accept='.jpg,.jpeg,.png,.webp,.mp4,.mov,.webm,.mkv';assets.multiple=true;assets.hidden=true
 const pick=el(refBox,'button','＋ 上传替换素材（选填）');pick.onclick=()=>assets.click()
 const names=el(refBox,'small','商品、人物、LOGO 或视频，最多 6 个')
 const drop=el(refBox,'button','清空替换素材');drop.hidden=true
 const keep=crCheck(refBox,'保存到本机剪辑节奏库',false)
 const analyze=el(refBox,'button','分析参考视频'),result=el(refBox,'div',null)
 result.style.cssText='white-space:pre-wrap;max-height:230px;overflow:auto'
 const refKey='director.reference.'+origin
 let recipe=null
 try{
  const saved=JSON.parse(sessionStorage.getItem(refKey)||'null')
  if(saved?.recipe?.key&&saved.draft===(d.directorDraft||'')){
   recipe=saved.recipe;goal.value=saved.goal;depth.value=saved.depth
   filename.textContent=saved.name;choose.textContent='更换';refBox.hidden=false
   names.textContent=saved.names;result.textContent=saved.summary+'\n已恢复本次分析，当前脚本优先。修改参考设置需重新选择参考视频。'
  }
 }catch(_){}
 function invalidate(){try{sessionStorage.removeItem(refKey)}catch(_){}recipe=null;result.textContent='';state()}
 assets.onchange=()=>{names.textContent=Array.from(assets.files).map(f=>f.name).join('、');drop.hidden=!assets.files.length;invalidate()}
 drop.onclick=()=>{assets.value='';assets.onchange()}
 file.onchange=()=>{const f=file.files[0];refBox.hidden=!f;choose.textContent=f?'更换':'＋ 上传参考视频';filename.textContent=f?.name||'';invalidate()}
 remove.onclick=()=>{file.value='';goal.value='';drop.onclick();file.onchange()}
 for(const c of [goal,depth,keep])c.addEventListener('input',invalidate)
 analyze.onclick=()=>run(async()=>{
  invalidate()
  const f=file.files[0]
  if(!f){result.textContent='请重新选择参考视频';return}
  if(assets.files.length>6||[f,...assets.files].some(a=>a.size>512*1024*1024)){result.textContent='最多6个替换文件，单文件不超过512 MB，参考片不超过5分钟';return}
  if(!await studioConfirm('原片本地临时分析，替换素材在本机项目缓存。发送脚本、创意、缩略图和时间数据给 Agent。相同分析优先复用缓存。继续？'))return
  const inputs=[file,depth,goal,keep,analyze,choose,assets,pick,drop,remove];inputs.forEach(e=>e.disabled=true)
  const time=Date.now(),tick=()=>result.textContent='参考分析中 · '+Math.floor((Date.now()-time)/1000)+' 秒'
  tick();const id=setInterval(tick,1000)
  try{
   const keys=[]
   for(const a of assets.files)keys.push((await api('/reference-cut',a,{'X-Name':encodeURIComponent(a.name),'X-Asset':'1'})).key)
   recipe=await api('/reference-cut',f,{'X-Name':encodeURIComponent(f.name),'X-Level':depth.value,'X-Brief':encodeURIComponent(goal.value||note.value),'X-Assets':keys.join(','),'X-Save':keep.checked?'1':'0'})
   if(keep.checked)el(style,'option',recipe.profile.name).value=recipe.profile.id
   result.textContent=(recipe.cached?'复用分析 · ':'')+'已关联导演方案 · '+recipe.profile.count+' 段 · '+recipe.profile.median+' 秒中位时长\n'+recipe.profile.note+'\n'+recipe.shots
   try{sessionStorage.setItem(refKey,JSON.stringify({recipe,draft:d.directorDraft||'',goal:goal.value,depth:depth.value,name:f.name,names:names.textContent,summary:result.textContent}))}catch(_){}
  }catch(e){result.textContent=e.message+' · 已有脚本可直接继续'}
  finally{clearInterval(id);inputs.forEach(e=>e.disabled=false);state()}
 })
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
 const style=menu(options,'剪辑风格',cutStyles(d,false))
 form.insertBefore(options,pair)
 const hint=()=>note.placeholder=styleHint(style,false)
 style.onchange=hint
 if(Array.from(style.options).some(o=>o.value===pref.style))style.value=pref.style
 hint();const model=el(options,'div',null);effortUI(model,11)
 function remember(){
  try{sessionStorage.setItem(key,JSON.stringify({folder:folder.value,baseFolder:d.sourceFolder,note:note.value,adaptive:true,preserve:preserve.checked,time:clock.value,baseTime:d.targetFrames,style:style.value,script:script.value,source:d.source,applied:d.directorDraft||''}))}catch(_){}
 }
 form.addEventListener('input',remember);form.addEventListener('change',remember)

 const look=el(form,'small','')
 look.className='acBadge'
 const direction=()=>{
  const description=style.value+' '+note.value+' '+(d.name||'')
  const rule=[[/发布|产品|新品/,'同一轮廓串联特写，卖点留出阅读时间'],[/展会|招商/,'原声切入，动作衔接，数据落稳'],[/软件|界面|演示|SaaS/i,'先展示操作，再停住看结果'],[/音乐|节拍|快节奏/,'节拍切换景别，主体动作优先'],[/年度|统计/,'以同单位数字呈现变化'],[/非遗|水墨|工艺/,'以轮廓和材质变化衔接微距画面']].find(([test])=>test.test(description))
  look.textContent='视觉建议 · '+(rule?.[1]||'尊重原片动势，重点文字留足阅读时间')
 }
 direction();style.addEventListener('change',direction);note.addEventListener('input',direction)
 const controls=el(form,'div',null);controls.className='deskGo'
 const help=el(controls,'small','')
 const valid=()=>origin===scope&&wrap.isConnected
 let timer,active='',busy=false,autoKey=''
 function state(){
  start.disabled=busy||(!d.shots.length&&!recipe?.story?.length)
  upload.disabled=busy
  recent.disabled=busy
  for(const input of form.querySelectorAll('input,textarea,select'))input.disabled=busy

  manual.disabled=busy||s.directorMode!=='review'
  help.textContent=busy?'正在处理，请保持导演页打开和目标序列不变。':!d.shots.length&&!recipe?.story?.length?'上传脚本，或分析参考片重构分镜。':!folder.value.trim()?'可在方案确认时补填素材目录。':'引用原片写入当前序列，在 Premiere 节目监视器审片。'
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
  if(!await studioConfirm(target.label+'。'+detail+(reviewOnly?' 先生成草稿，确认写入后才覆盖 ':' 决策完成将自动覆盖 ')+lanes+(target.video||(mode!=='keep'&&target.audio)?'，原片段效果可能丢失。':'。')+(reviewOnly?'保留附加轨。':'按需铺排附加轨。')+'请保持本页打开。遇到需要决定的问题会弹窗。将通过本机 Agent 调用模型，按'+levels[strength()]+'消耗账号额度。发送脚本、文件名、创作要求、转写和抽帧缩略图。完整媒体留在本机。继续？'))throw Error('已取消')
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
   const production=(p.scenes||[]).filter(v=>v.production)
   if(production.length){
    const methods=el(body,'details',null)
    el(methods,'summary','逐镜制作建议 · '+production.length+' 镜（首次铺排不等待生成）')
    for(const v of production)el(methods,'div',(v.scene||'')+' / '+v.shot+' / '+(v.segment||'')+' · '+v.production)
   }
   if(recipe){
    const summary=el(body,'p',p.referenceSummary);summary.style.whiteSpace='pre-wrap'
    if(!d.shots.length)el(body,'p',recipe.story.map(v=>v.id+' '+v.desc+' '+v.line).join(' / '))
   }
   const path=crInput(el(body,'label','原素材目录'),'粘贴本机文件夹路径')
   path.value=folder.value
   const correction=el(el(body,'label','修改要求'),'textarea',null)
   correction.rows=3;correction.maxLength=1600;correction.style.width='100%'
   correction.placeholder='例如：开头保留现场声，中段增加 10 秒纯音乐快剪'
   el(body,'small',p.label+' · 当前序列将覆盖 V1 的 '+p.video+' 段'+(preserve.checked?'，保留原音轨。':'，有主声音时覆盖 A1 的 '+p.audio+' 段。')+'原片段效果可能丢失。上层轨道只用空位。确认后按 '+levels[strength()]+' 调用 Agent 处理文件名、转写、缩略图和声学特征，完整媒体留在本机。请保持本页打开。')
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
   const rhythmOnly=/[只仅].{0,6}(节奏|快慢|剪点)/.test(note.value+' '+goal.value)
   const ref=recipe?(rhythmOnly?recipe.rhythm:recipe.profile.note):''
   const request=[note.value,style.value?'剪辑风格 '+style.selectedOptions[0].text:'',ref?'参考策略（用户最新要求和本片脚本优先）'+ref:''].filter(Boolean).join('\n')
   if(request.length>2400)throw Error('合并参考策略后超过2400字，请精简导演要求')
   const params={reference:recipe?.key||'',rhythmOnly,mode:cutMode.value,graphics:true,score:!preserve.checked,preserve:preserve.checked,original:script.value==='original',request,frames,style:style.value}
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
    p.referenceSummary='参考策略 · '+ref+'\n'+p.rhythm;const choice=await confirmPlan(p)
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
  if(!await studioConfirm(s.project+' 所在的整个工程将永久关闭 Agent 导演。新建序列、重连或重启均不会解锁。人工手动修改无法同步回 Agent 导演台。仅新建工程能再次使用导演。确认进入人工精修？'))return
  if(!valid())throw Error('当前序列已变动')
  const r=await call('Manual',{scope:origin,confirm:true})
  phase=5;await load();say(r.message);document.querySelector('section').scrollTop=0
 })
 el(handoff,'small','点击后可人工手动剪辑，人工手动修改无法同步回 Agent 导演台。')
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
