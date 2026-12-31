// All costly operations use explicit actions. Only a scoped, server-issued preview can be applied.
function control(p,tag,label,fn){
 const e=el(p,tag,label)
 if(fn)e.onclick=()=>run(fn)
 return e
}
function crRow(p){const r=el(p,'div',null);r.className='row';r.style.margin='9px 0';return r}
function crCheck(p,t,v){
 const label=el(p,'label',null),b=el(label,'input',null)
 b.type='checkbox';b.checked=v;b.style.cssText='width:auto;margin-right:6px;accent-color:#82e8c7';el(label,'span',t)
 return b
}
function crSelect(p,options){
 const e=el(p,'select',null)
 for(const [id,t] of options)el(e,'option',t).value=id
 return e
}
function crInput(p,hint,type='text'){
 const e=el(p,'input',null);e.type=type;e.placeholder=hint
 e.style.cssText='width:100%;margin:6px 0;padding:9px;box-sizing:border-box;background:#10151c;border:1px solid #364355;border-radius:6px;color:#fff'
 return e
}
function creation(op,extra={}){
 return api('/creative',{op,version:s.version,rev:studioData?.rev,...extra})
}
async function creativeReview(op,extra,ai,heading){
 await studioFlush()
 if(ai)await authorizeAstra(op==='rough'||op==='speech'||op==='conform'?strength():'low')
 const title={conform:'确认按预览铺排',rough:'确认覆盖 V1',transition:'应用至空闲上层轨道',music:'将配乐放入空轨',speech:'按勾选区间精剪 V1 和 A1'}[op]
 const waiting=openBox(heading)
 const busy=el(waiting,'p','正在分析，请不要切换项目或序列。首次加载模型可能稍慢。')
 let result
 try{result=await creation(op,extra)}catch(e){busy.textContent='未写入序列';throw e}
 if($('modal').hidden||!busy.isConnected)return
 const b=openBox(heading+' · '+result.sequence)
 const checks=[]
 if(result.preview){
  const video=el(b,'video',null);video.src=result.preview;video.loop=video.controls=video.muted=true
  video.style.cssText='max-height:40vh;width:100%;background:#06090f';video.play().catch(()=>{})
 }
 if(op==='rough')el(b,'small','将覆盖整条 V1。现有音频、字幕和上层包装不会跟随重排。')
 if(op==='music')el(b,'small','优先 A3，遇占用自动向上分配，保留旁白与音效。进度条表示目标能量，按片段试听后再确定。')
 for(let line of result.lines)el(b,'p',line)
 for(let clip of result.clips||[]){
  let row=el(b,'article',null);el(row,'b',clip.text)
  if(op!=='conform'){const meter=el(row,'progress',null);meter.max=1;meter.value=clip.energy;meter.style.cssText='display:block;width:100%;accent-color:#70dcc0;margin:9px 0'}
  const a=el(row,'audio',null);a.src=clip.url;a.controls=true;a.style.width='100%'
 }
 if(result.spans){
  el(b,'p','勾选要删除的部分。试听包含前后各半秒。仅用于单段正常速度原片，V1 重新引用源文件，A1 重建单声道，不保留原片段效果。请确认没有需要同步移动的字幕或标记。')
  const player=el(b,'audio',null);player.src=result.audio;player.controls=true;player.style.width='100%'
  let end=Infinity;player.ontimeupdate=()=>{if(player.currentTime>=end)player.pause()}
  result.spans.forEach(([a,z,label])=>{
   const r=crRow(b)
   checks.push(crCheck(r,cutTimecode(a)+' – '+cutTimecode(z)+' · '+label,true))
   const listen=el(r,'button','试听')
   listen.onclick=()=>{end=z/fps()+.5;player.currentTime=Math.max(0,a/fps()-.5);player.play().catch(()=>{})}
  })
 }
 el(b,'small','计划 20 分钟内有效。切换序列或改动剪点后请重新分析。')
 const apply=control($('bar'),'button',title,async()=>{
  const chosen=checks.flatMap((c,j)=>c.checked?[j]:[])
  if(checks.length&&!chosen.length)throw Error('请勾选删除范围')
  apply.disabled=true;apply.textContent='正在回读并写入…'
  try{
   const r=await creation(result.action,{token:result.token,confirm:true,chosen})
   close()
   try{await load()}catch(e){say('写入已返回成功，刷新失败。请重连并核对序列');return}
   say(r.message);if(s.phase===7)msg(r.message);else statusStudio(r.message)
  }catch(e){
   const refused=e.httpStatus>=400&&e.httpStatus<500
   apply.textContent=refused?'执行失败 · 重新分析':'结果未知 · 核对后重新分析'
   apply.disabled=false
   apply.onclick=()=>run(async()=>{
    if(!await studioConfirm('请先核对当前序列。重新分析只生成新预览，需再次确认才写入。'+(ai?'会使用模型额度。':'')))return
    if(op==='music'){await audioInit();if(!bank)throw Error('请先刷新音乐素材');extra.bankRev=bank.rev}
    await creativeReview(op,extra,ai,heading)
   })
   throw Error((refused?'执行失败，请检查序列。':'未收到可靠写入结果，请先核对序列。')+e.message)
  }
 })
 apply.className='primary'
}
function editTools(p,clock){
 let box=el(p,'article',null);box.dataset.ac='edit'
 el(box,'b','动作匹配与音乐卡点')
 const pose=crCheck(crRow(box),'比较前后镜头的姿态、动作和运动方向',true)
 const beat=crInput(box,'粘贴本地节奏参考音乐的完整路径（可选）')
 const row=crRow(box);el(row,'small','卡点容差')
 const tol=crSelect(row,[[3,'±3 帧'],[5,'±5 帧'],[8,'±8 帧'],[12,'±12 帧']])
 control(row,'button','预览智能剪辑方案',()=>creativeReview('rough',{seconds:cutFrames(clock.value)/fps(),pose:pose.checked,beat:beat.value.trim(),tolerance:+tol.value},true,'智能剪辑')).className='primary'
 el(box,'small','沿用上方全片时长。参考音乐从零开始分析前 15 分钟，不自动写入音轨。手动锁定的素材入点不移动。')
 const speech=el(p,'article',null);speech.dataset.ac='speech';el(speech,'b','口播精剪')
 const bar=crRow(speech);el(bar,'small','停顿阈值')
 const pause=crSelect(bar,[[.65,'0.65 秒'],[.4,'0.40 秒'],[1,'1 秒'],[1.5,'1.5 秒']])
 const repeat=crCheck(bar,'Agent 识别重复与重录',true)
 control(crRow(speech),'button','分析当前序列口播',()=>creativeReview('speech',{pause:+pause.value,repeats:repeat.checked},repeat.checked,'口播删减审核'))
 el(speech,'small','只处理从零开始的单段 V1 和可选的等长 A1，最长 30 分钟。识别重复时发送转写文本。先试听，确认后精剪。')
}
function transitionTools(p){
 const a=el(p,'article',null);a.dataset.ac='direction';el(a,'b','运动方向转场')
 el(a,'small','播放头放在前一个 V1 镜头内。比较出入镜光流，优先同向衔接。')
 const r=crRow(a),way=crSelect(r,['自动','左','右','上','下'].map(t=>[t,t==='自动'?'自动识别方向':'向'+t]))
 control(r,'button','分析并预览转场',()=>creativeReview('transition',{way:way.value},false,'方向转场'))
}
function pictureDialog(j){
 const c=studioData.shots[j]
 let b=openBox(c.id+' · Agent 生图 候选图')
 el(b,'small','使用本机 Agent 账号。生图只发送提示词和目标画幅，不上传原片。每次生成一张，居中裁切至序列尺寸，采用后直接写入当前 V1。')
 let prompt=el(b,'textarea',null);prompt.rows=6;prompt.maxLength=2400
 prompt.style.cssText='width:100%;margin:12px 0'
 prompt.value=[c.desc||c.original,c.scale,'适配 '+s.size+' 画面，主体居中，预留裁切空间。'].filter(Boolean).join('，')
 const auth=crCheck(crRow(b),'允许 Agent 读取本镜分镜及提示词并消耗额度进行优化',false)
 const optimize=control(b,'button','Agent 优化提示词',async()=>{
  if(!auth.checked)throw Error('请先勾选提示词优化授权')
  optimize.disabled=true
  try{prompt.value=(await creation('prompt',{index:j,style:prompt.value})).prompt;consent.checked=false;text('error','')}finally{optimize.disabled=false}
 })
 const consent=crCheck(crRow(b),'已核对提示词，同意使用当前 Agent 账号的图片生成额度',false)
 prompt.oninput=()=>consent.checked=false
 const generate=control($('bar'),'button','生成 1 张候选图',async()=>{
  if(!consent.checked||!prompt.value.trim())throw Error('请填写提示词并确认使用 Agent 额度')
  generate.disabled=true;generate.textContent='生成中，请勿重复提交…'
  prompt.disabled=optimize.disabled=true
  try{
   studioData=await creation('image',{confirm:true,account:'chatgpt',index:j,prompt:prompt.value})
   close();focusCandidate(j)
  }catch(e){checkLogin();throw e}
  finally{generate.disabled=prompt.disabled=optimize.disabled=false;generate.textContent='生成 1 张候选图';consent.checked=false}
 });generate.className='primary'
}
if(embedded){
 const moodButton=document.createElement('button');moodButton.textContent='情绪曲线配乐'
 $('match').after(moodButton)
 moodButton.onclick=()=>run(async()=>{
  if(!bank)throw Error('请先完成粗剪并上传音乐')
  await creativeReview('music',{bankRev:bank.rev},true,'情绪曲线配乐')
 })
}
