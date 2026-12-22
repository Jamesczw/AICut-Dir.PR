// Candidate preview and adoption are separate. A generated asset is never preselected.
function focusCandidate(j){
 studioIndex=j;drawStudio()
 const a=$('studio').querySelector('[data-shot-candidate="'+j+'"]')
 if(a)a.scrollIntoView({block:'nearest'})
}
async function useGenerated(j,key){
 const shot=studioData.shots[j]
 if(shot.placementError)throw Error(shot.placementError)
 statusStudio('正在核对 V1 并写入 '+shot.id+'，请勿切换序列…')
 studioData=await creation('adopt',{index:j,shot:shot.id,key,snapshot:studioData.v1Token})
 focusCandidate(j);say(studioData.message)
}
function renderCandidateInfo(item,file,q,key){
 const meta=[]
 if(file.sourceSize)meta.push(file.sourceSize+' · '+file.sourceFrames+' 帧循环')
 if(file.seconds)meta.push(file.seconds.toFixed(2)+' 秒')
 if(meta.length)el(item,'small',meta.join(' · '))
 if(file.warning)el(item,'small',file.warning).style.cssText='color:#ffb78d;white-space:normal'
 const loc=el(item,'small',q.placement?'V1  '+cutTimecode(q.placement[0])+' – '+cutTimecode(q.placement[1]):'请核对 V1 镜号')
 loc.style.cssText='display:block;white-space:normal;line-height:1.6;color:var(--mint)'
 if(q.placementError)loc.title=q.placementError
}
function shotClipDialog(j,first,provided=''){
 const q=studioData.shots[j],b=openBox(q.id+' · 动画候选')
 const images=q.options.filter(k=>studioData.library[k]?.kind==='image')
 const label=t=>{const a=el(b,'label',t);a.style.cssText='display:block;margin:14px 0 5px;font-weight:600';return a}
 const menu=items=>{const a=crSelect(b,items);a.style.cssText='width:100%;max-width:100%;padding:8px';return a}
 label('制作方式')
 const method=menu([['scene','三维运镜 · Three.js'],['gif','动态图片 · GPT Image GIF'],['pro','专业视频模型 · 预留，未接入']])
 method.value=first;method.options[2].disabled=true
 label('参考图')
 const source=menu([['',''],...images.map(k=>[k,studioData.library[k].label||studioData.library[k].name]),['path','粘贴本地图片路径…']])
 source.value=provided||(images.includes(q.pick)?q.pick:images[0]||'')
 const path=crInput(b,'本地图片完整路径 · PNG / JPG / WebP')
 const thumb=el(b,'img',null);thumb.alt='本镜参考图';thumb.style.cssText='max-height:118px;max-width:100%;object-fit:contain;margin:9px auto'
 const styleLabel=label('场景')
 const style=menu([['auto','Astra 自动设计'],['gallery','三维展台 · 环绕展示'],['portal','穿越光环 · 镜头推进'],['drift','景深运镜 · 全屏推近']])
 const fitLabel=label('画幅适配')
 const fit=menu([['fit','保留主体 · 柔化背景补边'],['cover','铺满画面 · 居中裁切'],['alpha','透明背景 · ProRes 4444 MOV']])
 label('画面和动作要求')
 const prompt=el(b,'textarea',null);prompt.rows=4;prompt.maxLength=2400
 prompt.style.cssText='display:block;width:100%;box-sizing:border-box'
 prompt.value=[q.desc||q.original,q.move,q.effect].filter(Boolean).join('，')
 prompt.placeholder='例如，橙子轻轻跳起再落回石台，固定机位，首尾循环'
 label('候选时长（秒）')
 const seconds=crInput(b,'留空跟随当前剪点或分镜时长','number')
 seconds.min=.1;seconds.step=.1;seconds.max=30
 el(b,'small','单次最多 30 秒。采用时按 V1 镜头长度截取或循环，不移动其他剪点。')
 const note=el(b,'p','');note.style.cssText='line-height:1.65;color:#bdd5db'
 const allow=crCheck(crRow(b),'已核对发送内容，同意使用当前 ChatGPT 账号额度',false)
 const button=control($('bar'),'button','生成动画候选',async()=>{
  if(!prompt.value.trim())throw Error('请填写画面或动作要求')
  if(!allow.checked)throw Error('请先核对发送内容并确认账号额度')
  if(source.value==='path'&&!path.value.trim())throw Error('请填写参考图路径')
  if(seconds.value&&!(+seconds.value>0&&+seconds.value<=30))throw Error('请设置 30 秒内的候选时长')
  const isGif=method.value==='gif'
  const pack={index:j,shot:q.id,kind:method.value,source:source.value,path:source.value==='path'?path.value.trim():'',
   prompt:prompt.value.trim(),style:style.value,fit:isGif?fit.value:'fit',seconds:seconds.value?+seconds.value:null,
   share:isGif&&!!source.value,newStill:!isGif&&!source.value,account:'chatgpt',confirm:true}
  const inputs=[...b.querySelectorAll('select,input,textarea'),button,$('close')]
  inputs.forEach(a=>a.disabled=true)
  const ticker=setInterval(async()=>{try{let r=await api('/studio-progress');if(r.text&&button.isConnected)button.textContent=r.text}catch(_){}},1300)
  button.textContent='生成中，请勿重复提交…';text('error','')
  try{
   studioData=await creation('clip',pack);close();focusCandidate(j);say(studioData.message)
  }catch(e){
   checkLogin()
   try{await studioCall('get');drawStudio()}catch(_){}
   throw e
  }finally{clearInterval(ticker);inputs.forEach(a=>a.disabled=false);allow.checked=false;button.textContent='生成动画候选'}
 })
 button.className='primary'
 function update(){
  const gif=method.value==='gif',key=source.value
  source.options[0].textContent=gif?'仅用文字生成 GIF':'GPT Image 新生成 1 张底图'
  styleLabel.hidden=style.hidden=gif;fitLabel.hidden=fit.hidden=!gif
  styleLabel.style.display=gif?'none':'block';fitLabel.style.display=gif?'block':'none'
  style.style.display=gif?'none':'block';fit.style.display=gif?'block':'none'
  path.hidden=key!=='path'
  const img=studioData.library[key];thumb.style.display=img?'block':'none'
  if(img)thumb.src=img.url
  note.textContent=gif?
   '将发送动作描述和画幅'+(key?'，并上传所选参考图的去除元数据副本':'')+'，生成一次 GIF。在本机循环编码，原始分辨率由 GPT Image 决定。'+(fit.value==='alpha'?' 无透明通道时保留为 MP4 并提示。':''):
   'Astra · '+levels[strength()]+' 读取画面要求，设计运镜和光色。'+(key?'参考图仅在本机渲染，不上传。':'另用 GPT Image 生成 1 张底图，也加入本镜候选。')+' 输出无声 MP4。'
  allow.checked=false
 }
 for(const e of [source,method,fit])e.onchange=update
 for(const e of [style,path,prompt,seconds])e.oninput=()=>allow.checked=false
 update()
}
