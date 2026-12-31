// Keep an uncommitted preview alive while Premiere updates the selected shot.
let motionDraft=null
function animationPanel(parent,shot){
 const id=JSON.stringify([scope,s.version,s.size,fps()])
 if(!motionDraft||motionDraft.id!==id){
  const box=el(parent,'article',null)
  motionDraft={id,box}
  el(box,'b','动画制作')
  visualBrand(box)
  el(box,'small','  '+s.size+' / '+fpsLabel())
  motionForm(box,false,shot)
 }else parent.appendChild(motionDraft.box)
}
function motionForm(box,title,shot){
 if(box.dataset.motion)return
 box.dataset.motion='true'
 const form=title?$('titleRef'):box
 const add=(p,t,v)=>el(p,t,v??null)
 function line(p){let r=add(p,'div');r.className='row';r.style.flexWrap='wrap';return r}
 function btn(p,t,fn){let b=add(p,'button',t);b.type='button';b.onclick=fn;return b}
 function hint(v){let e=add(form,'small',v);e.style.cssText='display:block;line-height:1.55;overflow-wrap:anywhere;margin:5px 0';return e}
 function menu(name,map){
  hint(name)
  let e=add(form,'select');e.title=name;e.style.cssText='width:100%;padding:7px;margin-bottom:6px'
  for(let [key,item] of Object.entries(map))add(e,'option',item[0]).value=key
  return e
 }
 const common={auto:['AI 自动匹配',title?'按台词重音逐字点亮，最后一个词放大停留。':'从镜头右侧展开悬浮信息卡，细线连接主体，最后收拢。'],
 counter:['数字增长','数字由零加速滚动，在目标值停住，单位保持不动。','50000+'],
 card:['动态章节卡','色块横向展开，主标题上移，副标题随后淡入。','第一章'],
 gather:['粒子聚字','冷白微粒从四周向中心聚拢，字形清晰后停留。','新视界'],
 disperse:['粒子消散','文字由左向右化成金色粉尘，向画面上方散开。','再出发']}
 const options=title?{...common,
 lower:['人名条','姓名加粗，企业与职务逐行对齐，左下角滑入。请在花字文案中写明姓名、企业、职务，多组企业与职务由 AI 自动排版。','林晓\n星河科技 总经理\n晨光研究院 理事'],
 kinetic:['逐字强调','按说话节奏逐字弹入，末尾两字变色。','关键就在这里'],
 emotion:['情绪花字','重点词快速抖动两次，末尾叹号弹跳，搭配漫画强调线。','太惊喜了！'],
 title:['重点标题','描边标题从中心弹出，下划线扫过后停住。','年度亮点'],
 caption:['引语与金句','引号先出现，金句淡入，署名放在右下角。','好奇心让改变发生']
 }:{...common,
 stick:['火柴人剧情动画','角色快步走近，停下挥手，最后开心跳起。'],
 board:['白板手绘动画','用手绘线条画出灯泡，再展开创意说明。'],
 strip:['动态漫画演绎','双人分格，左边提出疑问，右边惊讶回应。'],
 actor:['角色动作与表情','同一个角色先疑惑，再指向右侧，最后开心挥手。'],
 teach:['知识科普动画','讲解员指向分步图示，按场解释三个要点。'],
 idea:['抽象概念可视化','从分散到聚合，用节点与连线表现协作。'],
 book:['绘本故事动画','暖色纸张、远山和太阳，主角沿小路走来。'],
 compose:['AI 自主创作','先展示界面点击，再展开产品卡片，最后品牌定格。可用换行写各场文案。'],
 imitate:['参考动画逆向制作','分析参考中的入场、移动方向、停顿和转场，用我的文案和设计素材重新编排。无参考时按描述设计。'],
 bars:['数据图表 · 柱状对比','按数据比例从下向上生长，最高值高亮。','华东 38→华南 52→华北 46'],
 trend:['数据图表 · 趋势曲线','从左向右描出增长趋势，节点依次亮起。','一月 12→二月 20→三月 35'],
 flow:['流程图','逐个展开节点，用箭头演示操作顺序。','需求→方案→交付'],
 tree:['层级关系图','中心主题先出现，再向下展开三个分支。','团队→设计→开发→运营'],
 timeline:['时间轴','年份依次点亮，里程碑交替出现。','2024 启动→2025 成长→2026 发布'],
 route:['路线示意','用发光弧线串联城市，终点扩散两圈涟漪。','北京→上海→三亚'],
 product:['产品展示 · 立体展台','包装盒从侧面转正，高光扫过。可上传包装正面图作为贴图。'],
 brand:['品牌标志演绎','标志由小到大，双环扩散后定格。'],
 reaction:['动态表情','惊喜表情眨眼弹出，周围小星星闪动。'],
 comic:['漫画气泡','对话气泡弹出，短线向四周迸发。','哇！'],
 hud:['科技 HUD','扫描环逆向旋转，刻度亮起，锁定画面中央。'],
 warp:['三维星空穿梭','星点向四周加速掠过，制造穿梭感。'],
 wipe:['图形转场','斜切色带扫过全屏，最后离开画面。'],
 ambient:['氛围动效与背景','蓝紫光晕缓慢流动，中央留白。'],
 custom:['自由创意','用同心圆、线条与光点构成信号扩散效果，节奏由缓到快。']}
 const cine={
 '隧道穿越':['电影空间穿越','以展馆入口为消失点，沿轴推进，冲出后减速。'],
 '空间标注':['空间 AR 标注','在产品右肩标出关键参数，细线展开，停留读数。'],
 '扫描网格':['科技扫描与透视网格','冰青扫描线从上向下扫过产品，地面网格向远方收束。'],
 '液态金属':['液态金属文字与 Logo','银色金属珠汇聚成品牌标志，末尾保留完整轮廓。'],
 '粒子重组':['粒子汇聚与消散','产品轮廓由金色微粒汇聚，反向播放则消散。'],
 '镜面折射':['镜面反射转场','从左至右分段翻转，镜面高光掠过标志。'],
 '透视景深':['空间景深与视差','背景由远到近分层，主体轻推，前景柔焦。'],
 '水墨显影':['水墨描绘与揭示','米白底墨色笔触，自左向右揭示文字。'],
 '折纸展开':['折纸文字动画','折痕逐段展开，阴影跟随折面变化。'],
 '能量光环':['动态光影与能量特效','电蓝光弧环绕主体，光环缓慢旋转。']}
 const commercial=title?{"极简发布会排版": ["极简发布会排版", "极简留白，缓慢浮现"], "高张力动态文字": ["高张力动态文字", "快速错位切入，短暂模糊"], "关键词重构": ["关键词重构", "末尾关键词放大，可在 Studio 修改关键词"], "逐字弹簧动画": ["逐字弹簧动画", "按字依次回弹"], "遮罩文字揭示": ["遮罩文字揭示", "从左到右揭示文字"], "数字冲击": ["数字冲击", "数字放大并突出色彩，保留单位"], "情绪化文字演绎": ["情绪化文字演绎", "文字先起伏后平稳"]}:{"产品发布演示": ["产品发布演示", "产品亮相后聚焦卖点", "产品名称"], "UI 操作演示": ["UI 操作演示", "展示操作流程，光标落在核心按钮", "登录｜选品｜提交"], "商业卡片展示": ["商业卡片展示", "多张卡片依次弹出", "优势一｜优势二｜优势三"], "电影化产品运镜": ["电影化产品运镜", "绕产品图推进，停稳展示", "上传产品图或输入名称"], "极简科技发布": ["极简科技发布", "简洁大字与品牌线条", "即刻出发"], "SVG 原理演绎": ["SVG 原理演绎", "用曲线依次串联机制节点", "需求 → 方案 → 落地"], "数据叙事动画": ["数据叙事动画", "按原数值展示标签与条形", "上年 120｜本年 180（同单位非负数）"], "品牌揭晓": ["品牌揭晓", "让上传的标志和标题同步揭晓", "品牌名称"], "无缝循环动画": ["无缝循环动画", "环线旋转，首尾归位", "持续创新"], "三维产品分解": ["三维产品分解", "产品图在三层透视平面上展开再合拢", "上传产品图或输入名称"]}
 const interactions=title?{"曲线路径文字": ["曲线路径文字", "文字沿弧线逐字显现"], "搜索框输入": ["搜索框输入", "逐字键入并显示点击反馈"]}:{"桌面多窗口": ["桌面多窗口", "三个工作窗口错开入场，光标点击切换", "多条文案可用 ｜ 分隔"], "消息通知": ["消息通知", "从上方弹入一条通知", "多条文案可用 ｜ 分隔"], "聊天对话": ["聊天对话", "消息左右交替出现，用 ｜ 分隔对话", "多条文案可用 ｜ 分隔"], "软件操作演示": ["软件操作演示", "光标沿曲线减速、点击、展开详情", "多条文案可用 ｜ 分隔"], "光标拖拽": ["光标拖拽", "按下并拖动卡片到目标区", "多条文案可用 ｜ 分隔"], "焦点转移": ["焦点转移", "在前后景两段文字间拉焦", "多条文案可用 ｜ 分隔"], "屏幕质感": ["屏幕质感", "扫描线掠过，呈现细密的像素质感", "多条文案可用 ｜ 分隔"]}
 Object.assign(commercial,title?{'逐词重音':['逐词重音','用 ｜ 分隔重音组，按顺序点亮，末尾留足阅读时间。'],'行间接力':['行间接力','按 ｜ 或换行分层，主副标题错位入场。']}:{'形态接力':['形态接力','以一个圆点贯穿入场和展开，落到产品画面。'],'局部聚焦演示':['局部聚焦演示','上传产品图或界面，选取聚焦位置，推近、停留、还原。'],'声音脉冲':['声音脉冲','选本地音频，从指定秒数读取响度。仅生成无声图形。'],'墨线入画':['墨线入画','微距墨线连缀原图轮廓，横向显影。'],'标志呼吸':['标志呼吸','上传自有 IP 标志或填写品牌名，微弹入场后轻轻呼吸。']})
 Object.assign(options,interactions)
 Object.assign(commercial,interactions)
 Object.assign(options,commercial)
 if(!title)Object.assign(options,cine)
 Object.assign(cine,commercial)
 const type=menu(title?'花字方案':'预设动效动画方案',options)
 hint(title?'花字文案':'画面文字或数据（选填）')
 const copy=title?$('titleCopy'):add(form,'textarea');form.appendChild(copy)
 copy.rows=3;copy.maxLength=title?200:160
 const sub=title?document.createElement('textarea'):add(form,'textarea');sub.rows=1;sub.maxLength=48;sub.placeholder='副标题（选填）'
 hint('创意描述')
 const style=title?$('titleStyle'):add(form,'textarea');form.appendChild(style)
 style.rows=4;style.maxLength=900
 const tags=['自由输入','极简留白','商务蓝白','科技霓虹','黑金质感','磨砂玻璃','清新扁平','复古胶片','手绘漫画','活力弹跳','写实摄影','电影光影']
 const tag=menu('风格标签',Object.fromEntries(tags.map((v,i)=>[i,[v]])))
 let suffix=''
 tag.onchange=()=>{
  let v=style.value
  if(suffix&&v.endsWith(suffix))v=v.slice(0,-suffix.length)
  suffix=+tag.value?(v?'，':'')+tags[tag.value]:''
  if(v.length+suffix.length>style.maxLength){tag.value='0';suffix='';info.textContent='创意描述已接近字数上限，请先精简。';return}
  style.value=v+suffix;style.dispatchEvent(new Event('input',{bubbles:true}))
 }
 const example=hint('');example.style.color='#94c8d8'
 function examples(){
  let [,sample,data]=options[type.value]
  copy.placeholder=title?'输入要呈现的文字，或选择分镜文案制作花字。':data||'可留空，无需文字时直接描述动画'
  style.placeholder='例如，'+sample+(title?' 可指定主标题、副标题和提示小字的分层方式。':' 如选择带背景动画，请输入背景需求。')
  example.textContent='示例 · '+sample+(commercial[type.value]?'　Studio 可编辑源工程。'+(type.value==='三维产品分解'?'透视图层演示，不还原真实零件。':''):cine[type.value]?'　Remotion 可编辑预设，支持图片或文字。转场为独立图层，标注锚点可调，不自动跟踪。':'')
  sub.hidden=title||type.value==='lower'||['gather','disperse'].includes(type.value)
 }
 type.onchange=()=>{examples();reset()};examples()
 acSuggest(type,style,copy,title,example)
 if(!title&&embedded)acMotionMap(form,type)
 const extra=acMotionInputs(form,type,title)
 const modes=[]
 let sync=null
 if(!title){
  sync=crCheck(form,'多场景按播放头处音轨节拍编排',false)
  const toggle=()=>sync.parentNode.hidden=!['compose','imitate','stick','board','strip','actor','teach','idea','book'].includes(type.value)
  type.addEventListener('change',toggle);toggle()
 }
 if(sync)sync.onchange=reset
 if(!title){
  hint('画面输出方式')
  let r=line(form)
  for(const label of ['透明通道动画','带背景动画']){
   let l=add(r,'label'),e=add(l,'input');e.type='radio';e.name='motionOutput';e.style.width='auto';e.checked=!modes.length
   modes.push(e);add(l,'span',' '+label);e.onchange=reset
  }
  hint('如选择带背景动画，请在创意描述中输入背景需求。')
 }
 const files=[]
 function upload(name,asset){
  const r=line(form),input=add(r,'input');input.type='file';input.hidden=true
  input.accept='.jpg,.jpeg,.png,.webp'+(asset?'':',.mp4,.mov,.mkv,.avi,.webm,.m4v')
  const choose=btn(r,'＋ 上传'+name+'（选填）',()=>input.click()),label=hint(asset?'图片将作为动画中的图形素材。':'图片或短视频，仅参考风格与动作。')
  const item={input,key:'',choose}
  item.remove=btn(r,'移除',()=>{input.value='';input.onchange()});item.remove.hidden=true
  input.onchange=()=>{const f=input.files[0];item.key='';item.remove.hidden=!f;label.textContent=f?f.name:'未选择'+name;reset()}
  files.push(item)
 }
 upload('参考效果',false);if(!title)upload('设计素材',true)
 effortUI(form,title?8:6)
 const bar=title?$('makeTitle').parentNode:line(form)
 const sec=title?$('titleSeconds'):add(bar,'input')
 if(!title){sec.type='text';sec.value='00:00:03:00';sec.title='时:分:秒:帧';sec.style.cssText='width:132px;font:15px Consolas';hint('时:分:秒:帧 · 最长 15 秒。采用时写入当前播放头上方空轨。')}
 const render=title?$('makeTitle'):btn(bar,'生成预览',null)
 bar.classList.add('acRenderBar');render.textContent='生成预览';render.className='primary'
 const foley=crCheck(form,'采用时匹配本地动画音效（有对应事件时）',true)
 const preview=add(box,'video');preview.controls=true;preview.loop=true;preview.hidden=true;preview.style.cssText='width:100%;max-height:34vh;background:#222934;margin-top:6px'
 const info=add(box,'p','');info.setAttribute('role','status');info.style.cssText='color:#83e7c6;overflow-wrap:anywhere'
 const actions=line(box);actions.hidden=true
 const again=btn(actions,'重新生成',()=>execute(false)),apply=btn(actions,'采用',()=>execute(true));apply.className='primary'
 let saved=null
 function reset(){saved=null;actions.hidden=true;render.hidden=false;preview.pause();preview.hidden=true;info.textContent=''}
 for(let e of [copy,sub,style,sec])e.addEventListener('input',reset)
 const useRemotion=title?null:crCheck(form,'Remotion 带背景标题卡（仅画面文字和副标题，使用品牌配色）',false)
 if(useRemotion)type.addEventListener('change',()=>{useRemotion.parentNode.hidden=!!cine[type.value];if(cine[type.value])useRemotion.checked=false})
 if(useRemotion)useRemotion.onchange=()=>{if(useRemotion.checked)modes[1].checked=true;reset()}
 const payload=()=>({remotion:!!useRemotion?.checked,version:s.version,op:'render',sync:!!sync?.checked,title,kind:type.value,copy:copy.value.trim(),style:style.value.trim(),sub:sub.hidden?'':sub.value.trim(),ref:files[0].key,asset:files[1]?.key||'',opaque:!!modes[1]?.checked,frames:title?Math.floor(+sec.value*fps()+.0001):cutFrames(sec.value)})
 function execute(placing){
  run(async()=>{
   let controls=[...extra.fields,...(sync?[sync]:[]),again,render,apply,type,copy,style,sub,sec,tag,...modes,...files.flatMap(o=>[o.choose,o.remove])]
   controls.forEach(e=>e.disabled=true)
   let timer
   try{
    if(placing){
     if(!saved||saved.fingerprint!==JSON.stringify(payload()))throw Error('参数已更改，请重新生成预览')
     info.textContent='正在读取当前播放头和上层轨道…'
     let r=await api('/motion',{version:s.version,op:'apply',key:saved.key,foley:foley.checked})
     info.textContent=r.message;apply.hidden=true;saved=null;return
    }
    await studioFlush()
    const x=payload()
    if(cine[x.kind]){
     const addition=extra.values()
     if(title&&(!x.copy||x.frames>Math.floor(fps()*5)))throw Error('请填写花字文案，花字时长最多 5 秒')
     if(!(x.frames>=5&&x.frames<=Math.floor(fps()*15)))throw Error('动画时长须在 5 帧至 15 秒之间')
     if(x.style||files[0].input.files[0]){if(!await studioConfirm('发送创意、画面文字、品牌风格及已选参考和设计素材缩略图给 Agent，按轻度推理设计预设参数。继续？'))return}
     for(const [i,o] of files.entries()){
      const f=o.input.files[0]
      if(f&&!o.key)o.key=(await api('/motion-ref',f,{'X-Name':encodeURIComponent(f.name),'X-Motion-Role':i?'asset':'reference'})).key
     }
     info.textContent='正在创建可编辑动画并打开 Studio…'
     let openDesign=window.openEditable
     if(title){
      const slot=$('titleDesignHost')||add(box,'div')
      slot.id='titleDesignHost';slot.textContent=''
      openDesign=editablePanel(slot,line(slot),true)
     }
     await openDesign('new',{...addition,cine:x.kind,text:x.copy,sub:x.sub,seconds:x.frames/fps(),style:x.style,opaque:x.opaque,ref:files[0].key,asset:files[1]?.key,foley:foley.checked})
     if(openDesign.setFoley)openDesign.setFoley(foley.checked)
     info.textContent='已打开实时预览 · 确认渲染后可采用到空轨';if(!title)document.querySelector('#studio [data-ac=code]')?.scrollIntoView({block:'start'});return
    }
    if(x.remotion){await window.openEditable('new',{text:x.copy,sub:x.sub,seconds:x.frames/fps()});info.textContent='已打开代码视频源工程，请在上方确认渲染。';return}
    if(title&&!x.copy)throw Error('请填写花字文案')
    if(['gather','disperse'].includes(x.kind)&&Array.from(x.copy).length>20)throw Error('粒子文字最多 20 字')
    if(['gather','disperse','card','counter'].includes(x.kind)&&!x.copy&&!x.style)throw Error('请填写要呈现的画面文字或数据')
    if(!(x.frames>=5&&x.frames<=Math.floor(fps()*(title?5:15))))throw Error('时长至少 5 帧，花字上限 5 秒，动画上限 15 秒')
    if(files.some(o=>o.input.files[0]?.size>512*1024*1024))throw Error('请将参考素材控制在 512 MB 以内')
    const local=x.remotion||['flow','tree'].includes(x.kind)&&x.copy&&!x.opaque&&!x.style&&files.every(o=>!o.input.files.length)
    if(!local&&!await studioConfirm('通过本机 Agent 账号发送创意、分镜和可用的画面及参考缩略图，由 Agent 设计动画。'+(x.opaque?'如需写实背景，将调用 Agent 生图 生成 1 张背景图，消耗图片额度。':'')+'完整素材留在本机。继续生成预览？'))return
    for(const [i,o] of files.entries()){
     let f=o.input.files[0]
     if(f&&!o.key){info.textContent='本地读取'+f.name+'…';o.key=(await api('/motion-ref',f,{'X-Name':encodeURIComponent(f.name),'X-Motion-Role':i?'asset':'reference'})).key}
    }
    const start=Date.now()
    let polling=false,step=local?'本地绘制图解':'准备动画'
    const show=()=>{info.textContent=step+' · 已用 '+Math.floor((Date.now()-start)/1000)+' 秒'}
    show();timer=setInterval(async()=>{
     show()
     if(polling)return
     polling=true
     try{const status=await api('/motion-progress');if(status.step)step=status.step}catch(_){}finally{polling=false}
    },1500)
    const req=payload(),r=await api('/motion',req)
    saved={...r,fingerprint:JSON.stringify(req)}
    preview.src=r.url;preview.hidden=false;preview.muted=true;preview.play().catch(()=>{})
    info.textContent=r.sequence+' · '+(options[r.kind]?.[0]||r.kind)+' · '+r.output+(r.note?' · '+r.note:'')
    render.hidden=true;apply.hidden=false;actions.hidden=false
   }catch(e){info.textContent=e.message+(saved?' · 已保留上次预览':'')}
   finally{clearInterval(timer);controls.forEach(e=>e.disabled=false)}
  })
 }
 render.onclick=()=>execute(false)
}
motionForm($('titleRef').parentNode,true)
