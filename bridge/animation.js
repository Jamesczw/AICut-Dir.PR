function motionForm(box,title,shot){
 const add=(p,t,txt)=>el(p,t,txt??null)
 const line=p=>{let r=add(p,'div');r.className='row';return r}
 function button(p,t,fn){let b=add(p,'button',t);b.type='button';b.onclick=fn;return b}
 if(box.dataset.motion)return
 box.dataset.motion='true'
 let form=title?$('titleRef'):box
 effortUI(form,title?8:6)
 const copy=title?$('titleCopy'):add(form,'textarea')
 if(!title){copy.placeholder='动画主文案，如 50000+';copy.maxLength=48;copy.value=(shot.title||'').slice(0,48);copy.rows=2}
 const sub=add(form,'textarea');sub.rows=1;sub.maxLength=32;sub.placeholder='副标题或人物职务（选填）'
 const style=title?$('titleStyle'):add(form,'textarea')
 if(!title){style.placeholder='动画要求，如金色数字递增，弹性入场，少量粒子';style.maxLength=600;style.rows=2}
 let type=add(form,'select')
 add(form,'small','粒子聚字、消散支持 20 字以内主标题，不带副标题。星空穿梭可留空文字。')
 type.title='动画类型';type.style.cssText='width:100%;margin:8px 0;padding:7px'
 for(let [k,v] of Object.entries({auto:'AI 自动匹配',kinetic:'逐字强调',counter:'数字增长',card:'动态章节卡',lower:'人物姓名条',title:'重点标题',gather:'Three.js · 粒子聚字',disperse:'Three.js · 粒子消散',warp:'Three.js · 星空穿梭'}))add(type,'option',v).value=k
 let refRow=line(form),input=add(refRow,'input');input.type='file';input.hidden=true;input.accept='.mp4,.mov,.webm,.m4v,.mkv,.avi,.jpg,.jpeg,.png,.webp'
 let refButton=button(refRow,'＋ 参考效果',()=>input.click())
 let label=add(form,'small','可选图片或短视频，最多 512 MB。发送目标及参考缩略图，原片留在本地。')
 label.style.cssText='display:block;overflow-wrap:anywhere;margin-bottom:8px'
 let ref='',remove=button(refRow,'移除',()=>{input.value='';ref='';remove.hidden=true;label.textContent='未选择参考效果';reset()})
 remove.hidden=true
 input.onchange=()=>{let f=input.files[0];ref='';remove.hidden=!f;label.textContent=f?f.name:'未选择参考效果';reset()}
 let bar=title?$('makeTitle').parentNode:line(form)
 const sec=title?$('titleSeconds'):add(bar,'input')
 if(!title){sec.type='text';sec.value='00:00:03:00';sec.title='时:分:秒:帧 · '+fpsLabel()+'';sec.style.cssText='width:142px;flex:0 0 142px;font:15px Consolas'}
 if(!title)add(form,'small','时:分:秒:帧 · '+fpsLabel()+' · 最长 15 秒。生成前将播放头放到目标镜头。')
 let render=title?$('makeTitle'):button(bar,'生成预览',null)
 render.textContent='生成预览';render.className='primary'
 let preview=add(box,'video');preview.controls=true;preview.loop=true;preview.hidden=true;preview.style.cssText='width:100%;max-height:34vh;background:#222934;margin-top:6px'
 let info=add(box,'p','');info.style.cssText='color:#83e7c6;overflow-wrap:anywhere'
 let apply=button(box,'应用到当前序列',()=>execute(true));apply.hidden=true;apply.className='primary'
 let saved=null
 function reset(){saved=null;apply.hidden=true;preview.pause();preview.hidden=true;render.textContent='生成预览';info.textContent=''}
 for(let e of [copy,sub,style,type,sec])e.addEventListener('input',reset)
 const payload=()=>({version:s.version,op:'render',title,kind:type.value,copy:copy.value.trim(),style:style.value,sub:sub.value,ref,frames:title?Math.floor(+sec.value*fps()+.0001):cutFrames(sec.value)})
 function execute(placing){
  run(async()=>{
   let controls=[render,apply,type,copy,style,sub,sec,refButton,remove]
   controls.forEach(e=>e.disabled=true)
   try{
    if(placing){
     if(!saved||saved.fingerprint!==JSON.stringify(payload()))throw Error('参数已更改，请重新生成预览')
     if(!await studioConfirm('将透明 MOV 写入「'+saved.sequence+'」'+cutTimecode(saved.frame)+' 的空闲上层轨道，保留 V1 及原声。继续？'))return
     let r=await api('/motion',{version:s.version,op:'apply',key:saved.key})
     info.textContent=r.message;apply.hidden=true;saved=null;return
    }
    await studioFlush()
    let x=payload(),f=input.files[0]
    if(!x.copy&&x.kind!=='warp')throw Error('请先填写主文案')
    if(x.frames<5||x.frames>(Math.floor(fps()*(title?5:15))))throw Error('时长至少 5 帧，花字上限 5 秒，动画上限 15 秒')
    if(f&&f.size>512*1024*1024)throw Error('参考视频请截取到 512 MB 以内')
    if(!await studioConfirm('Astra '+levels[strength()]+' 将读取文案、分镜、风格和目标画面缩略图'+(f?'及参考效果缩略图（视频抽取 4 帧）':'')+'，消耗模型额度。完整素材留在本机。继续生成预览？'))return
    if(f&&!ref){info.textContent='本地提取参考效果…';ref=(await api('/motion-ref',f,{'X-Name':encodeURIComponent(f.name)})).key;x.ref=ref}
    info.textContent='Astra 选配动效 · HyperFrames 正在本地渲染…';apply.hidden=true
    let r=await api('/motion',x)
    saved={...r,fingerprint:JSON.stringify(x)}
    preview.src=r.url;preview.hidden=false;preview.muted=true;preview.play().catch(()=>{})
    info.textContent=r.sequence+' · '+cutTimecode(r.frame)+' · '+Array.from(type.options).find(o=>o.value===r.kind).text+' · 预览底色仅供查看，成品透明'
    render.textContent='重新生成';apply.textContent='采用预览';apply.hidden=false
    }catch(e){
    if(saved){apply.hidden=false;apply.textContent='重试采用预览'}
    info.textContent=e.message+(saved?' · 已保留上次预览':'')
   }
   finally{controls.forEach(e=>e.disabled=false)}
  })
 }
 render.onclick=()=>execute(false)
}
motionForm($('titleRef').parentNode,true)
