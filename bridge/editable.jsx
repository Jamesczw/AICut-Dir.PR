import React from 'react'
import {registerRoot,Composition,AbsoluteFill,getRemotionEnvironment} from 'remotion'
import {createPortal} from 'react-dom'
import {writeStaticFile} from '@remotion/studio'
import {z} from 'zod'
import Design from './Design'
import defaults from './params.json'
import cfg from './format.json'
const templates=['品牌标题','数字增长','人物名条','数据柱图','流程节点','产品卖点','章节开场','光环标志','节拍波形','划屏转场']
const options={模板:z.enum(templates),动效:z.enum(['自动','上浮','滑入','弹入','淡入']),时长秒:z.number().min(.1).max(3600),缩放百分比:z.number().min(1).max(1000),动画速度:z.number().min(.05).max(20)}
const field=v=>Array.isArray(v)?z.array(v.length?field(v[0]):z.string()):v&&typeof v==='object'?z.object(Object.fromEntries(Object.entries(v).map(([k,x])=>[k,field(x)]))):typeof v==='number'?z.number():typeof v==='boolean'?z.boolean():z.string()
const schema=z.object(Object.fromEntries(Object.entries(defaults).map(([k,v])=>[k,options[k]||field(v)])))
let draft={}
const watchers=new Set()
function listen(fn){watchers.add(fn);return ()=>watchers.delete(fn)}
function change(key,value){draft={...draft,[key]:value};watchers.forEach(fn=>fn())}
function Save({p}){
 const [show,toggle]=React.useState(false)
 const [msg,set]=React.useState('保存参数 · 不渲染')
 const btn={borderRadius:6,padding:'8px 10px',border:0,cursor:'pointer',fontSize:13,color:'#142534',background:'#7fe8c4'}
 function edit(k,v){
  const css={width:'100%',boxSizing:'border-box',padding:5,borderRadius:4,border:'1px solid #465365',color:'white',background:'#242e39',fontSize:13}
  const update=x=>{change(k,x);set('保存参数 · 不渲染')}
  if(k==='模板'||k==='动效')return <select style={css} value={v} onChange={e=>update(e.target.value)}>{(k==='模板'?templates:['自动','上浮','滑入','弹入','淡入']).map(s=><option key={s}>{s}</option>)}</select>
  if(typeof v==='number')return <input style={css} type="number" step="any" defaultValue={v} onChange={e=>{const x=e.target.valueAsNumber;if(Number.isFinite(x)&&(!options[k]||options[k].safeParse(x).success))update(x)}} onBlur={e=>e.target.value=v}/>
  if(typeof v==='boolean')return <input type="checkbox" checked={v} onChange={e=>update(e.target.checked)}/>
  if(typeof v==='object')return <textarea style={css} rows={4} defaultValue={JSON.stringify(v)} onBlur={e=>{try{update(field(defaults[k]).parse(JSON.parse(e.target.value)))}catch{e.target.value=JSON.stringify(v);set('格式错误，已恢复')}}}/>
  if(k.endsWith('色')&&/^#[a-f0-9]{6}$/i.test(v))return <input style={{...css,height:32}} type="color" value={v} onChange={e=>update(e.target.value)}/>
  return <textarea style={css} rows={k==='主文案'?3:1} value={v} onChange={e=>update(e.target.value)}/>
 }
 const save=async()=>{try{
  await writeStaticFile({filePath:'edit-'+Date.now()+'.json',contents:JSON.stringify(p)})
  set('已保存 · 可返回确认渲染')
 }catch(e){set('保存失败 '+e.message)}}
 return createPortal(<div style={{position:'fixed',bottom:26,right:12,zIndex:99999,padding:9,background:'#161d25',border:'1px solid #3b4958',borderRadius:10,color:'#fff',font:'13px Microsoft YaHei'}} onKeyDown={e=>e.stopPropagation()}>
 {show&&<div style={{width:255,maxHeight:'65vh',overflowY:'auto',padding:5}}>
 {Object.entries(p).map(([k,v])=><label style={{display:'block',marginBottom:9}} key={k}>{k}{k==='主标题字号'?'（0 自动）':''}{edit(k,v)}</label>)}
 </div>}
 <button style={{...btn,background:'#dde7ff',marginRight:6}} onClick={()=>toggle(!show)}>{show?'收起':'编辑内容'}</button>
 <button style={btn} onClick={save}>{msg}</button></div>,document.body)
}
function Video(p){
 const edits=React.useSyncExternalStore(listen,()=>draft)
 p={...p,...edits}
 const env=getRemotionEnvironment()
 const safe=Math.min(18,Math.max(0,p.精修留白||0)),shift=Math.max(-8,Math.min(8,p.视觉重心||0))
 return <AbsoluteFill style={{background:p.透明通道?"transparent":p.背景色}}>
 <AbsoluteFill style={{transform:'translate('+p.水平偏移+'px,'+p.垂直偏移+'px) scale('+p.缩放百分比/100*(1-safe/100)+') translateX('+shift+'%)'}}><Design {...p}/></AbsoluteFill>
 {env.isStudio&&!env.isRendering&&<Save p={p}/>}</AbsoluteFill>
}
function Root(){
 const seconds=React.useSyncExternalStore(listen,()=>draft.时长秒??defaults.时长秒)
 return <Composition id="Film" component={Video} schema={schema} defaultProps={defaults} width={cfg.width} height={cfg.height} fps={cfg.fps} durationInFrames={Math.max(1,Math.round(seconds*cfg.fps))}/>
}
registerRoot(Root)
