// This workspace is a side panel, not an extra approval stage.
const relayDrafts=new Map(),relayLabels={image:'图片',video:'视频',audio:'音频'}
let relayBusy=false
function relayPrompt(r){
 if(!r.taskPrompt)return
 const b=openBox('Codex 工程对话');el(b,'p',r.message)
 const t=el(b,'textarea',null);t.rows=5;t.style.width='100%';t.value=r.taskPrompt;t.readOnly=true
 el($('bar'),'button','复制任务指令',()=>{t.select();if(document.execCommand('copy'))close()})
}
function relayAPI(op,extra={}){
 return api('/relay',{op,version:s.version,rev:studioData.rev,...extra})
}
function relayUpdate(result,j){
 studioData=result;studioIndex=Math.min(j,Math.max(0,result.shots.length-1))
 drawStudio();say(result.message||'')
}
async function relaySync(force=false){
 if(!loginReady||!embedded||!studioData||!s||!scope||relayBusy||studioBusy||studioDirty||!$('modal').hidden)return
 if(!force&&(work||imeEditing()||pendingEdit||dirty||![10].includes(s.phase)&&!studioData.relayCount))return
 relayBusy=true
 const prev=studioData,stage=s.phase,j=studioIndex
 try{
  const res=await relayAPI('sync',{refresh:force,background:![10].includes(stage)})
  if(prev!==studioData||s.phase!==stage||studioBusy||studioDirty||(!force&&work))return
  if(res.unchanged){if(res.message)statusStudio(res.message);return}
  if(![10].includes(stage)){studioData=res;if(stage===7)await audioInit();say(res.message);return}
  if(!force&&(imeEditing()||j!==studioIndex))return
  relayUpdate(res,studioIndex)
 }catch(e){statusStudio(e.message)}
 finally{relayBusy=false}
}
setInterval(()=>relaySync(),3000)
function drawRelay(box,d){
 const j=studioIndex,c=d.shots[j],id=c?.id||'S01',draftKey=scope+':'+id
 let row=p=>{const r=el(p,'div',null);r.className='row';r.style.cssText='display:flex;flex-wrap:wrap;gap:7px;margin:10px 0';return r}
 const panel=el(box,'article',null)
 el(panel,'b','目标分镜')
 const chooser=el(panel,'select',null)
 chooser.style.cssText='width:100%;margin:8px 0;padding:8px'
 for(const [i,q] of d.shots.entries()){
  const n=q.options.concat(q.audioOptions||[]).filter(k=>d.library[k]?.relayKind).length
  el(chooser,'option',q.id+'  ·  '+(q.desc||q.original||'').slice(0,36)+(n?'  ('+n+')':'')).value=i
 }
 if(!c)el(chooser,'option','S01 · 空序列首镜').value=0
 chooser.value=j;chooser.onchange=()=>{studioIndex=+chooser.value;drawStudio()}
 if(!c)el(panel,'small','当前没有分镜，首次发起生成将创建 S01。已有脚本请先到「分镜脚本」上传。')
 const brief=el(panel,'textarea',null)
 brief.rows=3;brief.maxLength=1800;brief.placeholder='补充创作要求，也可以在 Codex 打开后填写'
 brief.style.cssText='display:block;box-sizing:border-box;width:100%;margin:9px 0'
 brief.value=relayDrafts.get(draftKey)||'';brief.oninput=()=>relayDrafts.set(draftKey,brief.value)
 const actions=row(panel)
 for(const [kind,label] of Object.entries(relayLabels)){
  const btn=control(actions,'button','Codex 生成'+label,async()=>{
   statusStudio('正在打开 Codex…')
   try{const r=await relayAPI('open',{kind,shot:id,index:j,brief:brief.value});relayUpdate(r,j);relayPrompt(r)}
   catch(e){
    statusStudio(e.message)
    const b=openBox('无法发起生成');el(b,'p',e.message)
    if(e.message.includes('安装 Codex'))el(b,'small','请安装支持 Codex 的桌面应用，并确认已注册 codex:// 链接。')
   }
  })
  btn.style.flex='1 1 115px'
 }
 el(panel,'small','同一工程共用一个 Codex 对话。首次确认发送，后续在原对话粘贴任务指令，成品自动回传。')
 const head=row(box)
 el(head,'b',id+' · 回传候选')
 const refresh=control(head,'button','刷新落点与候选',()=>relaySync(true));refresh.style.marginLeft='auto'
 const msg=el(box,'div',d.message||'');msg.id='studioMsg';msg.className='msg'
 const waits=(d.relayWaiting||[]).filter(q=>q.index===j)
 if(waits.length)el(box,'small','等待回传 · '+waits.map(q=>relayLabels[q.kind]+' '+q.id).join('，'))
 if(c?.placementError)el(box,'p',c.placementError)
 const keys=[...(c?.options||[]),...(c?.audioOptions||[])].filter(k=>d.library[k]?.relayKind).sort((a,b)=>d.library[b].received-d.library[a].received)
 if(!keys.length){el(box,'p','本镜暂无回传素材。图片、视频和音频分别保留历史版本。');return}
 el(box,'small','采用优先放入空位，V1 有画面时叠加到空闲上层。替换只覆盖本镜 V1 或指定音轨，已有上层画面会保留。')
 for(const key of keys){
  const file=d.library[key],audio=file.relayKind==='audio',card=el(box,'article',null)
  card.style.cssText='margin:12px 0;padding:12px;border:1px solid #374250;border-radius:10px;background:#191f27'
  const title=el(card,'b',file.label);title.style.overflowWrap='anywhere'
  const item=el(card,audio?'audio':file.relayKind==='image'?'img':'video',null)
  item.controls=true;item.preload='metadata';item.src=file.url
  item.style.cssText='display:block;width:100%;max-height:210px;object-fit:contain;background:#10151c;border-radius:6px;margin:10px 0'
  const range=c.placement?cutTimecode(c.placement[0])+' – '+cutTimecode(c.placement[1]):'落点待核对'
  el(card,'small',range+(file.seconds?' · 素材 '+file.seconds.toFixed(2)+' 秒':'')+(c.appliedKey===key&&c.onTrack?' · V1 已采用':file.lastTrack?' · 上次放入 '+file.lastTrack:''))
  const line=row(card)
  let lane=null
  if(audio){
   lane=el(line,'select',null)
   for(let t=2;t<=Math.min(9,d.audioCount||0);t++)el(lane,'option','A'+t+((c.occupied||[]).includes('A'+t)?' · 已占用':' · 空闲')).value='A'+t
   if(!lane.options.length)el(card,'small','请在 Premiere 添加 A2 或更高音轨，再刷新。')
  }
  for(const [op,label] of [['adopt','采用'],['replace','替换当前镜头']]){
   const b=control(line,'button',label,async()=>{
    statusStudio('正在回读序列并核对落点…')
    try{
     const out=await relayAPI(op,{index:j,key,shot:id,lane:lane?.value||'',snapshot:d.v1Token,target:d.trackToken})
     relayUpdate(out,j)
    }catch(e){statusStudio(e.message);say(e.message)}
   })
   b.disabled=!c.placement||!d.trackToken||(audio&&!lane.options.length)
   if(op==='adopt')b.className='primary'
  }
 }
}
