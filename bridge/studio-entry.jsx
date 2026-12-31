import React from 'react'
import {createPortal} from 'react-dom'
import {registerRoot,Composition,AbsoluteFill,useCurrentFrame,useVideoConfig,getRemotionEnvironment} from 'remotion'
import {writeStaticFile} from '@remotion/studio'
import {z} from 'zod'
const names=['品牌标题','数字增长','人物名条','数据柱图','流程节点','产品卖点','章节开场','光环标志','节拍波形','划屏转场']
const ids=['Card','Counter','LowerThird','Bars','Steps','Product','Chapter','Orbit','Wave','Wipe']
const catalog=__INDEX__
const schema=z.object({模板:z.enum(names),主文案:z.string().max(160),副标题:z.string().max(48),强调色:z.string(),背景色:z.string(),文字色:z.string(),时长秒:z.number().min(.5).max(15),宽度:z.number().int().min(240).max(4096),高度:z.number().int().min(240).max(4096),动效:z.enum(['自动','上浮','滑入','弹入','淡入'])})
const defaults={模板:names[0],主文案:'AiDir.Cut studioPR',副标题:'让每一帧讲好故事',强调色:'#74efc8',背景色:'#102338',文字色:'#ffffff',时长秒:4,宽度:1920,高度:1080,动效:'自动'}
const samples=['AiDir.Cut studioPR','50000+','林晓','华东 38 → 华南 52 → 华北 75','策划 → 拍摄 → 交付','轻盈设计','第一章','AiDir.Cut','声音设计','']
const categories={camera:0,data:3,effects:7,interaction:5,opening:6,outro:7,rhythm:8,transition:9,typography:2,'ui-entrance':4}
function Dock({p}){
 const [status,set]=React.useState(''),[open,toggle]=React.useState(false)
 const [filter,search]=React.useState('')
 const save=async()=>{
  try{
   const scope=new URLSearchParams(location.search).get('aicut')||sessionStorage.getItem('acscope')
   if(!/^[a-f0-9]{32}$/.test(scope))throw Error('请从 Premiere 当前序列打开 Studio')
   if(![p.强调色,p.背景色,p.文字色].every(x=>/^#[a-f0-9]{6}$/i.test(x)))throw Error('请用 #RRGGBB 色值')
   await writeStaticFile({filePath:'ac-'+scope+'-'+Date.now()+'.json',contents:JSON.stringify(p)})
   set('已回传，请在扩展点「读取 Studio 并预览」')
  }catch(e){set(e.message)}
 }
 const btn={background:'#254843',color:'white',border:'none',padding:'7px 10px',borderRadius:5,cursor:'pointer'}
 return createPortal(<div style={{position:'fixed',bottom:32,right:14,zIndex:800,font:'13px Microsoft YaHei',color:'white',background:'#17202b',padding:6,borderRadius:8,maxWidth:355}}>
 {open&&<div style={{padding:8,maxHeight:'50vh',overflow:'auto'}}>
 <b>动画库 · {names.length} 个模板</b><p>点选切换，右侧参数可改文案与颜色。切换前请先回传当前版本。</p>
 {names.map((n,i)=><button style={{...btn,margin:2}} key={n} onClick={()=>location.assign('/'+ids[i]+location.search)}>{n}</button>)}
 <p>动效名称索引 · {catalog.length} 条，点击打开适配模板</p>
 <input value={filter} placeholder="搜索名称或模板" onChange={e=>search(e.target.value)} style={{width:'95%',padding:5}}/>
 {catalog.map((v,i)=>{const j=categories[v.split('/')[1]]||0;const label=names[j]+' · '+v.split('/').pop().slice(0,-4);return label.toLowerCase().includes(filter.toLowerCase())?<div key={v}><button style={{...btn,background:'transparent',textAlign:'left'}} onClick={()=>{const u=new URL(location.href);u.pathname='/'+ids[j];u.searchParams.set('effect',i);location.assign(u)}}>{label}</button></div>:null})}
 </div>}
 <button style={btn} onClick={()=>toggle(!open)}>{open?'关闭目录':'动效与模板库'}</button> <button style={{...btn,background:'#7de5c5',color:'#122530'}} onClick={save}>回传到 Premiere</button>
 {status&&<div style={{padding:6}}>{status}</div>}</div>,document.body)
}
function Scene(props){
 const p={...props}
 if(getRemotionEnvironment().isStudio&&p.动效==='自动'){
  const k=new URLSearchParams(location.search).get('effect')
  if(k!==null&&catalog[k])p.动效=/zoom|slam|snap|impact/i.test(catalog[k])?'弹入':/slide|wipe|fly|scroll/i.test(catalog[k])?'滑入':/blur|fade|glow/i.test(catalog[k])?'淡入':'上浮'
 }
 const {width:w,height:h,durationInFrames:n}=useVideoConfig(),f=useCurrentFrame(),t=f/n,q=1-Math.pow(1-Math.min(1,t*4),4),s=Math.min(w,h),a=p.强调色,b=p.背景色,c=p.文字色,m=p.主文案,j=names.indexOf(p.模板)
 const items=m.split(/→|\n/).slice(0,6),vs=items.map(x=>Number(x.match(/[\d.]+/)?.[0])||0)
 const move=p.动效==='自动'?['上浮','滑入','弹入','淡入'][j%4]:p.动效
 const tf=move==='上浮'?'translateY('+(1-q)*s*.08+'px)':move==='滑入'?'translateX('+(q-1)*w*.25+'px)':move==='弹入'?'scale('+(q+.08*Math.sin(q*Math.PI))+')':'none'
 const face={fontWeight:800,fontSize:Math.min(s*.108,w*.8/Math.max(4,m.length*.75)),overflowWrap:'anywhere',whiteSpace:'pre-wrap'}
 return <AbsoluteFill className="ac-frame" style={{background:'radial-gradient(ellipse at '+(15+t*60)+'% 10%,'+a+'44,'+b+' 70%),'+b,color:c,fontFamily:p.font||'Microsoft YaHei',justifyContent:'center',alignItems:'center'}}>
 {getRemotionEnvironment().isStudio&&!getRemotionEnvironment().isRendering&&<Dock p={p}/>}
 {j===7&&[0,1,2].map(i=><div key={i} style={{position:'absolute',width:s*.7,height:s*(.4+i*.09),borderRadius:'50%',border:'3px solid '+a,opacity:.55,transform:'rotate('+(i*55+t*120)+'deg)'}}/>)}
 <div style={{width:'82%',opacity:q,transform:tf,position:j===2?'absolute':'relative',bottom:j===2?'10%':'auto',textAlign:[1,7,8].includes(j)?'center':'left'}}>
 {j===8&&<div style={{display:'flex',height:s*.36,alignItems:'center',justifyContent:'center'}}>{Array.from({length:48},(_,i)=><i key={i} style={{width:'1%',margin:'0 .4%',background:a,borderRadius:50,height:(10+85*Math.abs(Math.sin(t*20+i*.2)*Math.cos(t*9-i*.15)))+'%'}}/>)}</div>}
 {j===3||j===4?items.map((v,i)=><div key={i} style={{fontSize:s*.044,marginBottom:s*.024,opacity:Math.min(1,Math.max(0,t*8-i*.45))}}>{j===4?'0'+(i+1)+'   ':''}{v}<div style={{height:s*.014,background:a,width:100*q*(j===3?vs[i]/Math.max(1,...vs):1)+'%'}}/></div>):<div style={{...face,color:j===1?a:c,borderLeft:[2,5,6].includes(j)?s*.013+'px solid '+a:'none',paddingLeft:j===2?'3%':0}}>{j===1?m.replace(/\d+/,x=>Math.round(+x*q)):m}</div>}
 {[0,5,6].includes(j)&&<div style={{background:a,width:q*(j===6?90:30)+'%',height:s*.008,margin:'2% 0'}}/>}
 <div style={{fontSize:s*.04,color:a,marginTop:s*.025}}>{p.副标题}</div></div>
 {j===9&&[0,1].map(i=><div key={i} style={{position:'absolute',inset:'-40%',background:i?b:a,transform:'translateX('+((t*2-1-i*.16)*150)+'%) skew(-18deg)'}}/>)}
 </AbsoluteFill>
}
const metadata=({props:p})=>({width:p.width||p.宽度,height:p.height||p.高度,fps:p.fps||25,durationInFrames:p.frames||Math.round(p.时长秒*25)})
function Root(){return <>
<Composition id="Card" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"品牌标题","主文案":"AiDir.Cut studioPR","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Counter" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"数字增长","主文案":"50000+","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="LowerThird" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"人物名条","主文案":"林晓","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Bars" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"数据柱图","主文案":"华东 38 → 华南 52 → 华北 75","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Steps" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"流程节点","主文案":"策划 → 拍摄 → 交付","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Product" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"产品卖点","主文案":"轻盈设计","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Chapter" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"章节开场","主文案":"第一章","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Orbit" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"光环标志","主文案":"AiDir.Cut","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Wave" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"节拍波形","主文案":"声音设计","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
<Composition id="Wipe" component={Scene} schema={schema} width={1920} height={1080} fps={25} durationInFrames={100} defaultProps={{"模板":"划屏转场","主文案":"","副标题":"让每一帧讲好故事","强调色":"#74efc8","背景色":"#102338","文字色":"#ffffff","时长秒":4,"宽度":1920,"高度":1080,"动效":"自动"}} calculateMetadata={metadata}/>
</>}
registerRoot(Root)
if(typeof window!=='undefined'&&window.remotion_isStudio){
 const key=new URLSearchParams(location.search).get('aicut')
 if(key)sessionStorage.setItem('acscope',key)
 const words={'Search...':'搜索…',Jobs:'任务',Config:'配置',Width:'宽度',Height:'高度','Frame Rate':'帧率','Default Props':'默认参数',Actions:'操作','Add Solid':'添加纯色层','Add text':'添加文字','Add asset...':'添加素材…','Add composition...':'添加合成…','Add marker':'添加标记','Generate with agent...':'用智能体生成…','Browse Elements':'浏览元素',Card:'品牌标题',Counter:'数字增长',LowerThird:'人物名条',Bars:'数据柱图',Steps:'流程节点',Product:'产品卖点',Chapter:'章节开场',Orbit:'光环标志',Wave:'节拍波形',Wipe:'划屏转场','Compositions':'合成列表','Composition':'合成','Assets':'素材','Settings':'设置','Render':'渲染','Render video':'渲染视频','Render still':'渲染静帧','Props':'参数','Schema':'结构','Code':'代码','Timeline':'时间轴','Preview':'预览','Help':'帮助','File':'文件','Edit':'编辑','View':'视图','Tools':'工具','Playback':'播放','Window':'窗口','Render Queue':'渲染队列','Open in editor':'在编辑器中打开','Save':'保存','Cancel':'取消','Output name':'输出名称','Quality':'质量','Codec':'编码','Audio':'音频','Video':'视频','Image format':'图片格式','Scale':'缩放','Advanced':'高级','General':'常规','Frames':'帧','Duration':'时长','Search':'搜索','Documentation':'文档','Keyboard shortcuts':'快捷键','Reset':'重置','Play':'播放','Pause':'暂停','Mute':'静音','Unmute':'取消静音','Fit':'适应窗口','Project':'项目','Default props':'默认参数','Duplicate':'复制','Delete':'删除','Close':'关闭','Save changes':'保存修改','Copy':'复制','Cut':'剪切','Paste':'粘贴','Undo':'撤销','Redo':'重做','Still':'静帧','Output location':'输出位置','Add to render queue':'加入渲染队列','Render Media':'渲染媒体','Render Still':'渲染静帧','Render Video':'渲染视频','Folder':'文件夹','Renders':'渲染任务','Explorer':'资源管理器','Quick switcher':'快速切换','Visual mode':'可视化','JSON mode':'JSON 模式'}
 function translate(el){
  if(el.nodeType===3){const k=el.nodeValue.trim();if(Object.hasOwn(words,k)&&!el.parentElement?.closest('input,textarea,pre,code,[contenteditable=true],.ac-frame'))el.nodeValue=el.nodeValue.replace(k,words[k]);return}
  if(el.nodeType===1)for(const c of el.childNodes)translate(c)
 }
 document.documentElement.lang='zh-CN'
 translate(document.body)
 new MutationObserver(records=>{for(const r of records){if(r.type==='characterData')translate(r.target);else for(const el of r.addedNodes)translate(el)}}).observe(document.body,{subtree:true,childList:true,characterData:true})
}
