let bank=null,ci=0,si=0,kind='music',mode='auto',soundBusy=false,prLast='',soundRev=0
const msg=t=>text('soundMsg',t),cue=()=>bank.cues[ci],soundAction=async fn=>{
 if(soundBusy)return; soundBusy=true
 try{await fn()}catch(e){msg(e.message);if(!$('modal').hidden)text('error',e.message)}finally{soundBusy=false}
}
const postSound=(op,extra={})=>api('/sound',{version:s.version,rev:bank.rev,cue:ci,item:si,op,...extra})
function soundEvent(id,fn){$(id).onclick=()=>soundAction(fn)}
function soundStamp(){if(!bank||!cue())return;let c=cue();text('stamp',(kind==='fx'?'音效':'音乐')+' · '+tc(Math.round(c.a*fps()))+' · '+c.title)}
function selectSound(n){
 si=n;let u=bank.items[n],player=$('listen');player.pause();player.removeAttribute('src')
 for(let b of $('soundList').children)b.classList.toggle('on',+b.dataset.n===n)
 text('nowSound',u?u.name+'　'+(Number.isFinite(u.seconds)?u.seconds.toFixed(2)+' s':'时长待核对'):'暂无候选，请检索或生成')
 $('takeSound').disabled=$('changeSound').disabled=!u
 let g=$('shape').getContext('2d');g.clearRect(0,0,660,80)
 if(!u||!u.url){$('takeSound').disabled=$('changeSound').disabled=true;if(u)text('nowSound',u.name+' · 音频不可用，请重新检索');return}
 player.src=u.url+'#t='+(n===cue()?.item?(cue().offset||0):0)
 if(!Array.isArray(u.shape)||!u.shape.length)return;let w=660/u.shape.length;g.fillStyle=kind==='music'?'#79e9c6':'#ffb578';u.shape.forEach((v,j)=>g.fillRect(j*w,40-38*v,Math.max(1,w-2),Math.max(2,76*v)))
}
$('shape').onclick=e=>{let a=$('listen');if(isFinite(a.duration))a.currentTime=a.duration*e.offsetX/$('shape').clientWidth}
function library(){if(!bank)return
 let list=clear('soundList'),q=$('searchSound').value.toLowerCase()
 bank.items.forEach((u,n)=>{if(u.kind!==kind||!u.name.toLowerCase().includes(q))return
 let b=el(list,'button',null,()=>selectSound(n));b.dataset.n=n;b.classList.toggle('on',n===si);el(b,'span',(n===cue()?.item?'✓ ':'')+u.name);el(b,'small',(Number.isFinite(u.seconds)?u.seconds.toFixed(1)+'s':'时长待核对'))})
 text('soundCount',list.children.length+' 条')
}
$('searchSound').oninput=library
function cueUI(n){if(!bank?.cues?.[n])return msg('未找到声音落点，请刷新当前序列')
 ci=n;let c=cue();kind=c.kind;let menu=clear('cue');$('searchSound').value=''
 $('musicTab').classList.toggle('on',kind==='music');$('fxTab').classList.toggle('on',kind==='fx')
 bank.cues.forEach((p,j)=>{if(p.kind===kind)el(menu,'option',tc(Math.round(p.a*fps()))+'　'+p.title+(p.onSequence?.length?'　✓ '+p.onSequence.map(v=>v.lane).join('/'):(p.pinned?'　✓':''))).value=j})
 menu.value=n;text('cueInfo',(c.b-c.a).toFixed(2)+' 秒 · '+(c.pinned?'手动锁定':'可自动匹配'))
 const live=c.onSequence||[]
 text('cueCurrent',live.length?'序列中　'+live.map(p=>p.lane+' · '+bank.items[p.index].name).join(' / '):'选配方案　'+(bank.items[c.item]?.name||'未选配'));soundStamp();library()
 selectSound(live[0]?.index??c.item??bank.items.findIndex(u=>u.kind===kind))
 if(!embedded&&s.hasVideo&&v.paused)v.currentTime=c.a
}
function tab(k){if(!bank)return msg('请先读取当前序列');let n=bank.cues.findIndex(p=>p.kind===k);if(n>=0)cueUI(n);else {msg(k==='fx'?'暂无音效落点，请点击「播放头新增音效」。当前仍为音乐。':'暂无音乐落点')}}
$('addFxCue').hidden=!embedded
soundEvent('addFxCue',async()=>{
 if(!bank)throw Error('请先读取当前序列')
 const result=await postSound('addFx')
 await audioInit()
 const n=bank.cues.findIndex(c=>c.kind==='fx'&&Math.round(c.a*fps())===result.frame)
 if(n<0)throw Error('落点已变化，请刷新序列')
 cueUI(n);msg('已选中音效落点 · '+tc(result.frame))
})
$('musicTab').onclick=()=>tab('music');$('fxTab').onclick=()=>tab('fx');$('cue').onchange=e=>cueUI(+e.target.value)
function followSound(){
 if(!embedded||!bank||soundBusy||!$('modal').hidden)return
 let [track,a,b,pos,label,seq,id]=latest.split('|')
 if(!id||! /^(A(?:[2-9]|[1-9][0-9]+)|V1)$/.test(track))return
 let key=seq+':'+id+':'+pos;if(key===prLast)return;prLast=key
 let found=bank.cues.findIndex(c=>c.onSequence?.some(v=>v.lane===track&&v.start===+a&&v.end===+b))
 if(found>=0){cueUI(found);return}
 let t=Number(pos)/fps(),k=(track==='A3'||track==='A4')?'music':track==='A2'?'fx':kind
 let exact=bank.cues.findIndex(c=>c.kind===k&&Math.round(c.a*fps())===+a&&Math.round(c.b*fps())===+b);if(exact>=0&&!$('memo').value){cueUI(exact);return}
 let opts=bank.cues.map((c,j)=>[j,c.kind===k?(t>=c.a&&t<c.b?0:Math.abs(c.a-t)):Infinity]).sort((a,b)=>a[1]-b[1])
 if(opts.length&&isFinite(opts[0][1])&&ci!==opts[0][0]&&!$('memo').value)cueUI(opts[0][0])
}
async function audioAt(index){
 const r=await api('/relay',{op:'audioAt',version:s.version,rev:bank.rev,item:index})
 await audioInit();msg(r.message)
}
function audioPool(){
 $('audioFolderBox').hidden=!embedded
 if(!embedded)return
 $('audioFolder').value=bank.libraryFolder||''
 let pool=clear('audioPool')
 const ids=[...new Set([...bank.items.flatMap((v,i)=>v.returned?[i]:[]),...(bank.libraryIds||[]),...(bank.designIds||[])])]
 const active=ids.flatMap(i=>bank.items[i]?.uses||[])
 text('audioSummary',ids.length?'序列中 · 音乐 '+active.filter(v=>v.kind==='music').length+' 段 · 音效 '+active.filter(v=>v.kind==='fx').length+' 段（包含手动采用）':'')
 for(let i of ids){
  let u=bank.items[i];if(!u)continue
  const a=el(pool,'article',null);el(a,'b',u.name)
  const ft=u.features
  el(a,'small',(u.excluded||(u.kind==='music'?'音乐':'音效'))+' · '+u.seconds+' 秒'+(ft?.bpm?' · 约 '+ft.bpm+' BPM':'')+(u.live?' · 已铺排 '+u.uses.length+' 段':u.lastLane?' · 历史记录，当前未读到':' · 未铺排'))
  for(const v of u.uses||[])el(a,'div',v.lane+' '+tc(v.start)+' – '+tc(v.end)+' · 源入 '+v.offset.toFixed(2)+' 秒 · '+v.reason)
  el(a,'button','试听',()=>{selectSound(i);$('listen').play().catch(()=>{})})
  el(a,'button','采用到播放头',()=>soundAction(()=>audioAt(i)))
 }
}
async function runDesign(fromBank=false){
 if(!bank)throw Error('请先读取当前序列')
 let folder=$('audioFolder').value.trim();if(!fromBank&&!folder)throw Error('请粘贴音频库路径')
 await authorizeAstra()
 const started=Date.now(),origin=scope,button=$('scanAudio'),box=$('audioScanStatus'),bar=$('audioProgress')
 let step='正在连接审片服务',last=started,polling=false,finished=false,refreshing=false
 button.disabled=true;button.textContent='检索匹配中…';box.hidden=false
 bar.removeAttribute('value')
 const draw=()=>{
  if(scope!==origin||finished)return
  const now=Date.now(),wait=Math.floor((now-last)/1000)
  text('audioScanText',step+' · 已用 '+Math.floor((now-started)/1000)+' 秒'+(wait>=12?' · 此步骤已等待 '+wait+' 秒':''))
 }
 const poll=async()=>{
  draw()
  if(polling||refreshing||scope!==origin)return
  polling=true
  try{
   const p=await api('/audio-progress')
   if(finished||refreshing||scope!==origin||!p.text)return
   step=p.text+(p.total?' '+p.current+'/'+p.total:'');last=Date.now()-1000*p.waiting
   if(p.total){bar.max=p.total;bar.value=Math.max(0,p.current-1)}else bar.removeAttribute('value')
   draw()
  }catch(e){step='进度连接暂不可用，等待任务返回'}finally{polling=false}
 }
 draw();const timer=setInterval(poll,800)
 try{
  const r=await api('/relay',{op:'audioScan',version:s.version,rev:bank.rev,folder,fromBank})
  if(scope!==origin)return
  refreshing=true;step='刷新音频候选和轨道信息';bar.removeAttribute('value');draw()
  await audioInit()
  if(scope!==origin)return
  msg(r.message);text('audioScanText',r.message+' · 用时 '+Math.ceil((Date.now()-started)/1000)+' 秒')
  bar.max=1;bar.value=1
 }catch(e){text('audioScanText','检索中断 · '+e.message);bar.removeAttribute('value');throw e}
 finally{
  finished=true;clearInterval(timer);button.disabled=false;button.textContent='自动检索并匹配'
  if(scope!==origin)box.hidden=true
 }
}
soundEvent('scanAudio',()=>runDesign())
async function animationEvents(){
 let host=$('animationEvents')
 if(!host){host=el($('soundZone'),'details',null);host.dataset.ac='foley';host.id='animationEvents';$('soundZone').prepend(host)}
 host.textContent=''
 el(host,'summary','动画声音落点 · 查看与补配')
 host.ontoggle=()=>{if(host.open)soundAction(refresh)}
 async function refresh(){
  const data=await api('/editable',{version:s.version,op:'eventList'})
  let body=host.querySelector('article')||el(host,'article',null);body.textContent=''
  if(!data.items.length)el(body,'small','尚未记录动画声音事件')
  const ids=[]
  for(const v of data.items){
   el(body,'div',tc(v.at)+' · '+v.event+' · '+v.status)
   if(['未匹配','待重试','待匹配'].includes(v.status))ids.push(v.id)
  }
  if(ids.length)for(const agent of [false,true])el(body,'button',agent?'Agent 补配':'仅补配待处理音效',null).onclick=()=>soundAction(async()=>{
   if(agent&&!await studioConfirm('仅发送动画动作、候选音效名称与秒数给 Agent 轻度匹配，确认后写入空轨。继续？'))return
   msg('正在匹配待补事件…')
   const result=await api('/editable',{version:s.version,op:'eventRetry',ids,agent})
   msg(result.message);await refresh()
  })
 }
 if(host.open)await refresh()
}
async function audioInit(){
 document.documentElement.classList.toggle('audioMode',s.phase===7);$('soundZone').hidden=s.phase!==7;if(s.phase!==7)return
 if(embedded)animationEvents().catch(e=>msg(e.message))
 if(!embedded)text('renderSound','生成 Premiere 分轨 XML');else {$('linkPr').hidden=true;text('match','Agent 编排已入库音频')}
 $('save').disabled=false;$('memo').placeholder='填写音乐、节奏、音量或音效修改意见…'
 if(embedded&&s.connected&&!soundBusy&&s.clips.length){
  try{msg((await api('/direct',{version:s.version,op:'sync'})).message)}catch(e){msg(e.message)}
 }
 bank=null;for(const id of ['soundList','cue','audioPool','cueCurrent','cueInfo','stock','audioSummary','nowSound'])clear(id);$('listen').pause();$('listen').removeAttribute('src');$('shape').getContext('2d').clearRect(0,0,660,80);$('takeSound').disabled=$('changeSound').disabled=true
 if(!s.clips.length){msg('请先在当前序列完成 V1 粗剪');return}
 try{bank=await api('/sound');audioPool();if(embedded)await studioCall('get')}catch(e){msg(e.message);return};text('stock',bank.items.length+' 条 · '+bank.cues.length+' 个落点'+(bank.directorHint?' · 导演要求 '+bank.directorHint.slice(0,180):''));cueUI(Math.min(ci,bank.cues.length-1));followSound()
}
function pickAudio(k){mode=k;$('soundFiles').click()}
$('batch').onclick=()=>pickAudio('auto')
for(let id of ['soundFiles'])$(id).onchange=e=>soundAction(async()=>{
 let files=[...e.target.files].filter(f=>/\.(mp3|wav|ogg|aac|flac|m4a)$/i.test(f.name));e.target.value='';let last,errors=[]
 if(!files.length)throw Error('请选择音频文件')
 for(let [n,f] of files.entries()){
 msg('正在分析 '+(n+1)+' / '+files.length+'　'+f.name)
 try{last=await api('/sound-upload',f,{'X-Sound-Version':encodeURIComponent(s.version),'X-Kind':mode,'X-Name':encodeURIComponent(f.name)})}catch(err){errors.push(f.name+' '+err.message)}
 }
 await audioInit()
 if(last&&!bank?.items?.[last.index])return msg('音频已入库，当前序列暂无对应落点');if(last){let t=bank.items[last.index].kind;if(t!==kind)tab(t);if(kind===t)selectSound(last.index);else return msg('已入库，请先新增音效落点再选择候选。')}
 msg('已导入 '+(files.length-errors.length)+' 条。点击自动选配或手动采用。'+errors.slice(0,2).join(' '))
})
soundEvent('match',async()=>{await authorizeAstra();if(embedded)return runDesign(true);let r=await postSound('auto');await audioInit();msg('已选配 '+r.matched+' 处')})
for(let id of ['takeSound','changeSound'])soundEvent(id,async()=>{
 if(embedded&&id==='takeSound')return audioAt(si)
 if(embedded)return sendMix('替换当前落点','use');await postSound('use');await audioInit();msg('已锁定该落点')
})
soundEvent('locate',async()=>{await api('/seek',{time:cue().a});msg('已定位到 '+tc(Math.round(cue().a*fps())))})
function gen(k){
 if(!bank)return msg('请先读取当前序列')
 let music=k==='music',box=openBox(music?'Agent 生成音乐':'Agent 生成音效')
 el(box,'label','目标秒数')
 let sec=el(box,'input',null);sec.type='number';sec.step='.01';sec.value=music?30:1
 let prompt=el(box,'textarea',null);prompt.placeholder='输入创作需求、风格、节奏、音色或动作';prompt.rows=5;prompt.maxLength=1800
 el(box,'small','生成后回传当前工程序列的音频候选，试听后采用。')
 el($('bar'),'button','打开 Agent 对话',()=>soundAction(async()=>{
  if(!prompt.value.trim())throw Error('请填写生成需求')
  const r=await api('/relay',{version:s.version,op:'audioOpen',purpose:k,duration:+sec.value,brief:prompt.value.trim()})
  studioData=r;close();msg(r.message);relayPrompt(r)
 }))
}
$('genMusic').onclick=()=>gen('music');$('genFx').onclick=()=>gen('fx')
async function sendMix(prefix='分轨处理',op='render'){
 msg(prefix+' · 正在处理，请勿切换序列…')
 if(!embedded)return msg('已生成 '+(await postSound('render')).path)
 const r=await api('/direct',{version:s.version,rev:bank.rev,cue:ci,item:si,op})
 await audioInit();msg(r.message);say(r.message)
}
soundEvent('renderSound',()=>sendMix())
async function soundNote(){
 let c=cue(),t=$('memo').value.trim();if(!t)throw Error('请填写音频修改意见')
 let f=Math.round(c.a*fps()),j=s.clips.findIndex(c=>c.a<=f&&f<c.b)
 await api('/record',{version:s.version,index:j,frame:f,kind:'修改',text:(kind==='music'?'A3 音乐':'A2 音效')+' · '+c.title+' · '+(bank.items[si]?.name||'')+'　'+t});reset();await load();msg('已保存音频意见')
}
