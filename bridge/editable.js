const codeChoices=new Map()
function editablePanel(top,bar){
 const box=el(top,'article',null)
 box.style.cssText='padding:12px;margin:8px 0;border:1px solid #374650;border-radius:10px;overflow-wrap:anywhere'
 el(box,'b','代码视频 · 可编辑源工程')
 const note=el(box,'small','先在 Studio 预览。点右下角「编辑内容」，修改后点击「保存参数」，再回来确认渲染。')
 note.style.display='block'
 const row=()=>{let r=el(box,'div',null);r.className='row';r.style.margin='8px 0';return r}
 const menu=el(row(),'select',null);menu.style.width='100%';menu.title='剪辑序列的源工程'
 const first=row(),second=row(),info=el(box,'small',''),area=el(box,'div',null)
 const origin=scope,version=s.version
 let active='',busy=false
 const call=(op,x={})=>api('/editable',{op,version,key:active,...x})
 const button=(r,label,fn)=>{
  const b=el(r,'button',label)
  b.onclick=async()=>{
   if(busy||work||scope!==origin)return
   busy=true;menu.disabled=true;b.disabled=true
   try{await fn()}catch(e){info.textContent=e.message}
   finally{busy=false;menu.disabled=false;b.disabled=false}
  }
  return b
 }
 const choose=async key=>{
  active=key;area.textContent='';info.textContent=''
  if(!active)return
  codeChoices.set(origin,key)
  const h=await call('history')
  if(active!==key)return
  info.textContent=h.path
  if(h.versions.length)versions(h.versions)
 }
 async function list(preferred){
  const {items}=await call('list')
  menu.textContent=''
  el(menu,'option','选择已保存的源工程').value=''
  for(const item of items)el(menu,'option',item.name+' · '+item.key.slice(0,7)).value=item.key
  menu.value=preferred||codeChoices.get(origin)||''
  await choose(menu.value)
 }
 menu.onchange=()=>choose(menu.value).catch(e=>info.textContent=e.message)
 function versions(items){
  const history=el(area,'select',null);history.title='渲染历史';history.style.maxWidth='100%'
  items.forEach((v,i)=>el(history,'option','V'+(items.length-i)+' · '+v.date).value=i)
  const player=el(area,'video',null);player.controls=true;player.style.cssText='display:block;width:100%;max-height:260px;margin:6px 0'
  history.onchange=()=>player.src=items[+history.value].url;history.onchange()
  const r=el(area,'div',null);r.className='row'
  for(const [op,label] of [['apply','采用到空轨'],['update','原位更新选中片段']]){
   button(r,label,async()=>{
    const rev=items[+history.value],pick=latest
    const msg=op==='apply'?'在播放头上方空轨添加此版本的画面。':'仅更新选中的同源等长视频片段。保留其他片段及音轨，目标片段自身效果可能丢失。'
    if(!await studioConfirm(history.selectedOptions[0].textContent+' · '+msg))return
    if(op==='update'&&latest.split('|')[6]!==pick.split('|')[6])throw Error('选择已改变')
    info.textContent=(await call(op,{confirm:true,revision:rev.id,pick})).message
   })
  }
 }
 async function open(op,x={}){
  info.textContent='正在打开实时预览…'
  const r=await call(op,x)
  await list(r.key)
  info.textContent='实时预览 · '+r.path
 }
 button(bar,'导入 Studio 参数到独立工程',()=>open('import'))
 button(first,'新建代码视频',()=>open('new')).className='primary'
 button(first,'打开源工程',()=>open('open'))
 button(first,'编辑选中片段源工程',()=>open('selected',{pick:latest}))
 button(second,'用 Agent 修改',async()=>{
  const r=await call('chat')
  const t=el(openBox('在工程对话中补充要求并发送'),'textarea',null);t.value=r.prompt;t.rows=5;t.style.width='100%'
  el($('bar'),'button','复制指令',()=>{t.select();if(document.execCommand('copy'))close()})
 })
 button(second,'刷新列表',()=>list(active))
 button(second,'确认渲染成品',async()=>{
  if(!active)throw Error('请先选择并预览源工程')
  if(!await studioConfirm('已在 Studio 核对预览并保存参数？将导出新版成品（透明 MOV 或带背景 MP4），不自动写入序列。'))return
  info.textContent='正在渲染，请稍候…'
  const t=Date.now(),timer=setInterval(()=>info.textContent='正在渲染 · '+Math.floor((Date.now()-t)/1000)+' 秒',1000)
  try{const r=await call('export',{confirm:true});await list(r.key);info.textContent='已导出 · '+r.path}finally{clearInterval(timer)}
 }).className='primary'
 list().catch(e=>info.textContent=e.message)
 return open
}
