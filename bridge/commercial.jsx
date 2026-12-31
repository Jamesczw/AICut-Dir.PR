import React from 'react'
import {AbsoluteFill,Img,useCurrentFrame,useVideoConfig} from 'remotion'
import spec from './commercial.json'
const clamp=v=>Math.min(1,Math.max(0,v)), smooth=x=>clamp(x)**2*(3-2*clamp(x))
const spring=x=>x<=0?0:1-Math.exp(-7*x)*(Math.cos(11*x)+.55*Math.sin(11*x))
const lines=s=>s.split(/[|｜\n]+/).map(v=>v.trim()).filter(Boolean)
const digits=/[+-]?\d[\d,]*(?:\.\d+)?[%万亿+]?/
const fit=(s,width,height,limit)=>Math.min(limit,Math.sqrt(width*height/Math.max(1,Array.from(s).length)/1.65),width/Math.min(4,Math.max(1,s.length)))
const list=['极简发布会排版','高张力动态文字','关键词重构','逐字弹簧动画','遮罩文字揭示','数字冲击','情绪化文字演绎']
function Type({kind,text,u,a,w,h,p}){
 const chars=Array.from(text),id=list.indexOf(kind),key=p.关键词||'',start=key?text.indexOf(key):-1
 const size=fit(text,w*.78,h*.42,p.主标题字号||Math.min(w,h)*.174)
 return <div style={{width:'84%',fontSize:size,fontWeight:800,textAlign:'center',lineHeight:1.22,letterSpacing:id===0?'.055em':0,whiteSpace:'pre-wrap',clipPath:id===4?'inset(0 '+100*(1-smooth(u/.65))+'% 0 0)':undefined,transform:'scale('+(id===1?1.14-.14*smooth(u*2):1)+')'}}>
 {chars.map((ch,i)=>{
  const x=clamp((u-i/chars.length*.40)*2.6),q=spring(x),on=(id===2&&start>=0&&i>=start&&i<start+key.length)||(id===5&&/\d|%|\+/.test(ch))
  const rise=id===6?Math.sin(i*.8+u*8)*.13*(1-smooth(u)):0
  const y=(id===3?(1-q):id===1?(i%2?1:-1)*(1-smooth(x)):id===4?0:.24*(1-smooth(x)))+rise
  const scale=on?1+.16*spring((u-.34)*2):id===3?.55+.45*q:1
  return <span key={i} style={{display:ch==='\n'?'inline':'inline-block',color:on?a:undefined,opacity:id===4?1:smooth(x*2),transform:'translateY('+y+'em) scale('+scale+')',filter:(id===1||id===6)&&x<.65?'blur('+size*.07*(1-x/.65)+'px)':undefined}}>{ch}</span>
 })}
 </div>
}
export default function Design(p){
 const {width:w,height:h,durationInFrames:n}=useVideoConfig(),frame=useCurrentFrame()
 const k=spec.kind,m=Math.min(w,h),a=p.强调色,b=p.背景色,fg=p.文字色,portrait=h>w*1.15
 const r=frame/Math.max(1,n-1),t=p.循环?Math.sin(Math.PI*r)**2:r
 const stages=Object.entries(p).filter(([key,v])=>/^\d+·/.test(key)&&(v.trim()||spec.asset?.[key[0]]&&typeof spec.asset==='object')).sort()
 const scenes=stages.length?stages:[['',p.主文案]]
 const weights=scenes.map(([k])=>Math.max(.01,Number(p['权重'+k[0]])||1))
 const sum=weights.reduce((a,b)=>a+b,0)
 let idx=0,rem=t*sum
 while(idx<scenes.length-1&&rem>=weights[idx])rem-=weights[idx++]
 const raw=rem/weights[idx]
 const u=clamp((p.反向?1-raw:raw)*p.动画速度),e=smooth(u*2.3),z=spring(u*1.9)
 const [label,text]=scenes[idx],name=label.slice(2),parts=lines(text)
 const src=typeof spec.asset==='object'?spec.asset[label[0]]:spec.asset
 const isType=list.includes(k),isLoop=k==='无缝循环动画',hasData=!src&&(k==='数据叙事动画'||name==='数据'||(name==='规模'&&digits.test(text)))
 const flow=k==='SVG 原理演绎'||!src&&(name==='机制'||name==='业务')
 const screen=k==='UI 操作演示'||name==='操作'||name==='入口'
 const deck=k==='商业卡片展示'||!src&&(name==='看点'||name==='成果')
 const product=['电影化产品运镜','产品发布演示','三维产品分解'].includes(k)||['产品揭晓','功能实证','揭晓'].includes(name)
 const look=studioLooks.includes(k)?k:k==='工艺品牌短片'?(name==='落款'?'标志呼吸':'墨线入画'):k==='连续揭晓发布片'&&['悬念','产品揭晓'].includes(name)?'形态接力':k==='操作实证短片'&&name==='操作'?'局部聚焦演示':''
 const graphic=!look&&(flow||screen||deck||product||hasData)
 const mid={display:'flex',justifyContent:'center',alignItems:'center'}
 const pos=(x,y)=>({position:'absolute',left:x,top:y})
 const sw=w*(.75+.01*(p.设计变化??5)),sh=h*.53
 const title=(s,max=m*.13)=> <div style={{fontSize:fit(s,sw,h*.4,max),fontWeight:800,lineHeight:1.18,textAlign:'center',overflowWrap:'anywhere',whiteSpace:'pre-wrap',maxWidth:sw}}>{s}</div>
 const card={...mid,borderRadius:m*.024,border:'1px solid '+a+'99',background:b,boxShadow:'0 15px 55px #0003',overflow:'hidden',boxSizing:'border-box'}
 const image=src?<Img src={src} style={{width:'100%',height:'100%',objectFit:'contain'}}/>:null
 const nodes=parts.length>1?parts:text.split(/\s*→\s*/).filter(Boolean)
 const data=parts.map(s=>({s,value:Math.abs(parseFloat((s.match(digits)||['0'])[0].replaceAll(',','')))||0}))
 const comparable=data.every(d=>{const xs=d.s.match(/[+-]?\d[\d,]*(?:\.\d+)?/g);return xs?.length===1&&!xs[0].startsWith('-')})&&new Set(data.map(d=>d.s.split(/[+-]?\d[\d,]*(?:\.\d+)?/)[1]?.trim())).size===1
 const peak=Math.max(.000001,...data.map(d=>d.value))
 const base={...mid,width:sw,height:sh,position:'relative',perspective:m*1.6}
 const accent=stages.length&&idx===scenes.length-1
 const labelIndex=String(idx+1).padStart(2,'0')
 return <AbsoluteFill style={{...mid,overflow:'hidden',color:fg,fontFamily:p.字体+', sans-serif',background:p.透明通道?'transparent':'radial-gradient(ellipse at 73% 15%, '+a+'23, transparent 68%)'}}>
 {!p.透明通道&&<div style={{...pos(0,0),width:w,height:h,opacity:.018*(p.信息密度??5),backgroundImage:'linear-gradient('+a+'44 1px,transparent 1px),linear-gradient(90deg,'+a+'44 1px,transparent 1px)',backgroundSize:m*.09+'px '+m*.09+'px'}}/>}
 {stages.length>0&&<div style={{...pos(w*.085,h*.085),display:'flex',alignItems:'center',gap:m*.018,fontSize:m*.029,fontWeight:600}}>
 <b style={{color:a}}>{labelIndex}</b><span>{name}</span><span style={{opacity:.6,maxWidth:w*.5,whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>{p.主文案}</span></div>}
 <div style={{...mid,flexDirection:'column',gap:m*.035,opacity:stages.length?smooth(raw*7)*(idx<scenes.length-1?smooth((1-raw)*7):1):1,transform:'translateY('+((1-e)*m*.007*(p.运动强度??5))+'px)'}}>
 {look?<StudioLook {...{k:look,text,parts,u,r,w,h,m,a,b,fg,p,image}}/>:interactions.includes(k)?<Interaction {...{k,text,parts,u,w,h,m,a,b,fg,p,image}}/>:isType?<Type {...{kind:k,text,u,a,w,h,p}}/>:
 hasData?<div style={{width:sw,display:'grid',gap:m*.016}}>{data.map(({s,value},i)=><div key={i} style={{fontSize:fit(s,sw,sh/data.length*.65,Math.min(m*.078,sh/data.length*.58)),fontWeight:700,overflowWrap:'anywhere'}}>{s}<div style={{marginTop:m*.009,borderRadius:20,height:m*.012,background:a,width:100*(comparable?value/peak:.13)*smooth(u*2-i/data.length*.8)+'%'}}/></div>)}</div>:
 flow?<div style={base}>
 <svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none" style={pos(0,0)}>
 {nodes.slice(1).map((_,i)=>{let x=(i+.5)*100/nodes.length,y=(i+1.5)*100/nodes.length;return <path key={i} d={portrait?'M50 '+x+' C80 '+x+' 20 '+y+' 50 '+y:'M'+x+' 50 C'+x+' 15 '+y+' 85 '+y+' 50'} fill="none" stroke={a} pathLength="1" strokeWidth=".6" strokeDasharray="1" strokeDashoffset={1-smooth(u*nodes.length*1.3-i)}/>})}</svg>
 {nodes.map((s,i)=>{let x=(i+.5)*100/nodes.length+'%',cw=portrait?sw*.78:sw/nodes.length*.89,ch=portrait?sh/nodes.length*.8:sh*.39
 return <div key={i} style={{...card,...pos(portrait?'50%':x,portrait?x:'50%'),padding:m*.01,width:cw,height:ch,fontSize:fit(s,cw*.83,ch*.74,m*.052),textAlign:'center',overflowWrap:'anywhere',transform:'translate(-50%,-50%) scale('+spring(u*nodes.length*1.3-i)+')'}}>{s}</div>})}</div>:
 deck?<div style={base}>{parts.map((s,i)=>{let q=spring(u*2.3-i/parts.length),d=i-(parts.length-1)/2
 return <div key={i} style={{...card,position:'absolute',width:sw*.86/(portrait?1:parts.length),height:sh*.82/(portrait?parts.length:1),padding:m*.018,textAlign:'center',fontSize:fit(s,sw*.69/(portrait?1:parts.length),sh*.55/(portrait?parts.length:1),m*.06),overflowWrap:'anywhere',opacity:clamp(q),transform:'translate('+(portrait?0:d*sw*.95/parts.length*q)+'px,'+((portrait?d*sh*.96/parts.length*q:0)+sh*(1-q))+'px) rotate('+d*2*q+'deg)'}}>{image&&i===0?<div style={{...mid,flexDirection:'column',height:'100%'}}><div style={{height:'55%'}}>{image}</div>{s}</div>:s}</div>})}</div>:
 screen?<div style={{...base,...card,transform:'scale('+( .86+.14*e )+')'}}>
 {image||<div style={{width:'84%'}}>
 <div style={{display:'flex',gap:m*.012,borderBottom:'1px solid '+a+'55',paddingBottom:m*.023,marginBottom:m*.026}}>{[1,.7,.4].map(v=><div key={v} style={{width:m*.019,height:m*.019,opacity:v,borderRadius:'50%',background:a}}/>)}</div>{parts.map((s,i)=><div key={i} style={{display:'flex',alignItems:'center',padding:m*.014,gap:m*.02,fontSize:fit(s,sw*.68,sh*.68/parts.length,Math.min(m*.052,sh*.62/parts.length)),background:i===Math.min(parts.length-1,Math.floor(u*parts.length))?a+'35':'transparent'}}><b style={{color:a}}>{i+1}</b>{s}</div>)}
 {[.88,.56,.73].map((v,i)=><div key={i} style={{height:m*.015,marginTop:m*.027,width:100*v*e+'%',background:fg+'22',borderRadius:m*.012}}/>)}</div>}
 <div style={{...pos((15+((p.锚点X||65)-15)*e)+'%',(82+((p.锚点Y||48)-82)*e)+'%'),width:m*.035,height:m*.035,borderRadius:'50%',background:a,boxShadow:'0 0 0 '+m*.035*(1-smooth((u-.46)*5))+'px '+a+'50'}}/></div>:
 product?<div style={base}><div style={{width:Math.min(sw*.74,sh*1.5),height:Math.min(sh*.78,sw*.65),transformStyle:'preserve-3d',transform:'rotateX('+(-13+10*e)+'deg) rotateY('+(-38+48*smooth(u))+'deg) scale('+( .72+.28*z )+')'}}>
 {[0,1,2].map(i=><div key={i} style={{...card,...pos(0,0),width:'100%',height:'100%',background:i===2?b:a+(i?'73':'28'),transform:'translateZ('+((i-2)*(k==='三维产品分解'?m*(.025+.16*Math.sin(Math.PI*u)):m*.025))+'px) translateY('+((i-2)*(k==='三维产品分解'?-m*.068*Math.sin(Math.PI*u):0))+'px)'}}>{i===2&&(image||<div style={{width:'86%',fontWeight:800,textAlign:'center',fontSize:fit(text,Math.min(sw*.57,sh*1.25),Math.min(sh*.52,sw*.44),m*.078),overflowWrap:'anywhere'}}>{text}</div>)}</div>)}
 </div></div>:
 <div style={{...mid,position:'relative',flexDirection:'column',gap:m*.04,opacity:isLoop?1:e,transform:'scale('+(isLoop?1+.05*t:.84+.16*z)+')'}}>
 {isLoop&&[0,1,2].map(i=><div key={i} style={{position:'absolute',width:m*(.58+i*.1),height:m*(.58+i*.1),borderRadius:'50%',border:'2px dashed '+a,opacity:.48,transform:'rotate('+(r*360*(i%2?-1:1))+'deg)'}}/>)}
 {image&&<div style={{width:sw*.7,height:sh*.56}}>{image}</div>}
 {accent&&<div style={{fontSize:m*.043,border:'1px solid '+a+'99',padding:m*.012+'px '+m*.036+'px',borderRadius:m*.05,color:a,maxWidth:sw,overflowWrap:'anywhere'}}>{p.主文案}</div>}
 {title(text,p.主标题字号||m*.13)}
 <div style={{height:m*.006,width:m*(isLoop?.24:.28*e),background:a}}/></div>}
 {(graphic&&image&&!deck&&text)&&title(text,m*.052)}
 {p.副标题&&title(p.副标题,m*.04)}
 </div>
 <div style={{...pos(w*.085,h*.905),fontSize:m*.027,color:fg,opacity:.85}}>{p.品牌署名}</div>
 {k==='连续揭晓发布片'&&<div style={{...pos(w*(.085+.83*t),h*.957),width:m*.018,height:m*.018,background:a,borderRadius:'50%',transform:'translate(-50%,-50%)',boxShadow:'0 0 '+m*.014+'px '+a+'73'}}/>}
 {stages.length>0&&<div style={{...pos(w*.085,h*.955),height:m*.004,width:w*.83,background:fg+'30'}}/>}
 {k==='连续揭晓发布片'&&<div style={{...pos(w*(.085+.83*t),h*.957),width:m*.018,height:m*.018,background:a,borderRadius:'50%',transform:'translate(-50%,-50%)',boxShadow:'0 0 '+m*.014+'px '+a+'73'}}/>}
 {stages.length>0&&<div style={{...pos(w*.085,h*.955),height:m*.004,width:w*.83*t,background:a}}/>}
 </AbsoluteFill>
}


// Frame-driven designs. All visual state is derived from props and current frame.
const studioLooks=['形态接力','局部聚焦演示','声音脉冲','墨线入画','标志呼吸','逐词重音','行间接力']
function StudioLook({k,text,parts,u,r,w,h,m,a,b,fg,p,image}){
 const W=w*.8,H=h*.63,v=clamp(u),motion=(p.运动强度??5)/10,variation=(p.设计变化??5)/10,density=(p.信息密度??5)/10
 const center={display:'flex',justifyContent:'center',alignItems:'center'}
 const abs={position:'absolute'},frame={...center,position:'relative',width:W,height:H}
 const font=fit(text,W*.93,H*.68,p.主标题字号||m*.127)
 const plain={fontWeight:780,lineHeight:1.18,textAlign:'center',whiteSpace:'pre-wrap',overflowWrap:'anywhere',width:'100%',fontSize:font}
 const hero=image||<div style={plain}>{text}</div>
 const caption=image&&text?<div style={{...plain,fontSize:fit(text,W*.96,h*.14,m*.051),marginTop:m*.02}}>{text}</div>:null
 if(k==='逐词重音'||k==='行间接力'){
  const word=k==='逐词重音'
  const groups=parts.length>1?parts:word?(text.match(/[A-Za-z0-9]+(?:[.,][0-9]+)*|[^A-Za-z0-9]/gu)||[]):[text]
  const size=word?font:Math.min(font,H*.82/(groups.length*1.24),...groups.map(g=>fit(g,W*.85,H/groups.length,m*.164)))
  return <div style={{...plain,width:W,fontSize:size,display:'flex',justifyContent:'center',alignItems:'center',flexDirection:word?'row':'column',flexWrap:'wrap',gap:word?(parts.length>1?'.23em':'0'):'.1em'}}>
   {groups.map((str,i)=>{
    const t=clamp(v*groups.length*1.15-i),q=smooth((v-i/groups.length*.52)*3.4),lit=Math.sin(t*Math.PI)
    return <div key={i} style={{maxWidth:W,display:'inline-block',whiteSpace:'pre-wrap',color:word?t>0?a:fg:i===groups.length-1?a:fg,
      opacity:word?(.72+.28*t):q,transform:word?'translateY('+(-.09*lit)+'em) scale('+(1+lit*.12*motion)+')':'translateX('+((i%2?-1:1)*(1-q)*(.25+variation))+'em)',
      clipPath:word?'none':'inset(0 0 '+(100*(1-q))+'% 0)'}}>{str}</div>
   })}
  </div>
 }
 if(k==='声音脉冲'){
  const samples=spec.asset?.envelope||[],index=Math.round(r*(samples.length-1)),count=2*Math.round(20+42*density)+1
  const space=W/count
  return <div style={{...frame,flexDirection:'column',gap:m*.05}}>
   {text&&<div style={{...plain,fontSize:Math.min(font,m*.094)}}>{text}</div>}
   <div style={{...center,width:W,height:H*.4,position:'relative'}}>
    {Array.from({length:count},(_,i)=>{
     const delta=(i-(count-1)/2),level=samples[index+delta]||0,accent=delta===0
     return <div key={i} style={{width:space*.64,marginInline:space*.18,borderRadius:space,height:Math.max(2,H*.38*level/255*(.6+.4*motion)),background:accent?fg:a,opacity:accent?1:.34+.64*(1-Math.abs(delta)*2/count)}}/>
    })}
    <div style={{...abs,width:1,height:H*.46,background:fg,opacity:.7}}/>
   </div>
  </div>
 }
 if(k==='局部聚焦演示'){
  const q=smooth((v-.08)/.36)*(1-smooth((v-.77)/.23)),scale=1+q*(.35+motion*.83)
  const x=p.锚点X??50,y=p.锚点Y??50
  const offset=t=>Math.max(1-scale,Math.min(0, .5-t/100*scale))*q
  return <><div style={{...frame,overflow:'hidden',borderRadius:m*.025,outline:'1px solid '+a+'66'}}>
   <div style={{...center,width:W,height:H,transformOrigin:'0 0',transform:'translate('+offset(x)*100+'%,'+offset(y)*100+'%) scale('+scale+')'}}>{hero}</div>
   <div style={{...abs,left:(x*scale+offset(x)*100)+'%',top:(y*scale+offset(y)*100)+'%',width:m*.09,height:m*.09,transform:'translate(-50%,-50%) scale('+(1+.55*Math.sin(v*6))+')',border:'2px solid '+a,borderRadius:'50%',opacity:Math.sin(Math.PI*clamp(v*2))}}/>
  </div>{caption}</>
 }
 if(k==='墨线入画'){
  const t=smooth(v*1.6)
  return <><div style={frame}>
   <svg viewBox="0 0 800 480" preserveAspectRatio="none" width="100%" height="100%" style={abs}>
    {Array.from({length:18},(_,i)=><path key={i} d={'M20 '+(355+i*1.3)+' C 130 '+(390-i*3)+' 220 '+(50+i*5)+' 400 '+(221+i*2)+' S 640 '+(370-i*6)+' 780 '+(83+i*2)} stroke={a} strokeWidth={i%4===0?3:1} strokeOpacity={.18+variation*.27} fill="none" pathLength="1" strokeDasharray="1" strokeDashoffset={1-smooth((v-i*.006)*1.8)}/>)}
   </svg>
   <div style={{...center,width:'93%',height:'83%',clipPath:'polygon(0 0,'+(t*115-8)+'% 0,'+(t*115)+'% 50%,'+(t*115-12)+'% 100%,0 100%)',opacity:t,transform:'scale('+(1.06-.06*t)+')'}}>{hero}</div>
  </div>{caption}</>
 }
 if(k==='标志呼吸'){
  const t=spring(v*2.1),radius=m*(.32+.22*variation),pulse=Math.sin(2*Math.PI*v)
  return <><div style={frame}>
   {[0,1].map(i=><div key={i} style={{...abs,width:radius,height:radius,borderRadius:'50%',border:'1px solid '+a,transform:'scale('+(.7+v*1.35+i*.18)+')',opacity:.8*Math.sin(v*Math.PI)*(1-i*.5)}}/>)}
   <div style={{...center,width:'78%',height:'80%',opacity:smooth(v*5),transform:'scale('+(.73+.27*t+motion*.032*pulse)+')'}}>{hero}</div>
  </div>{caption}</>
 }
 const t=smooth(v*2.9),reveal=smooth((v-.22)*2.6),settle=smooth((v-.42)*2.35),size=m*.066
 return <><div style={frame}>
  <div style={{...abs,width:size+(W-size)*reveal,height:size+(H-size)*reveal,borderRadius:size*(.5-.25*reveal),background:a,opacity:1-.91*settle,transform:'translateX('+(-W*.38*(1-t))+'px) rotate('+((1-t)*90)+'deg)'}}/>
  <div style={{...center,width:'94%',height:'90%',opacity:settle,transform:'scale('+(.84+.16*settle)+')'}}>{hero}</div>
 </div>{caption}</>
}

const interactions=['桌面多窗口','消息通知','聊天对话','软件操作演示','光标拖拽','焦点转移','屏幕质感','曲线路径文字','搜索框输入']
function Interaction({k,text,parts,u,w,h,m,a,b,fg,p,image}){
 const mode=interactions.indexOf(k),W=.82*w,H=.61*h,scale=Math.min(W,H),dens=clamp((p.信息密度??5)/10),power=clamp((p.运动强度??5)/10),vary=clamp((p.设计变化??5)/10)
 const plate={background:b,border:'1px solid '+a+'66',borderRadius:scale*.047,boxShadow:'0 20px 60px #0004',overflow:'hidden',boxSizing:'border-box',overflowWrap:'anywhere'}
 const abs=(x,y)=>({position:'absolute',left:x+'%',top:y+'%'})
 const group=parts.length?parts:['']
 const size=fit(text,W*.7,H*.5,scale*.094)
 const tick=mode===0?.56:mode===4?.2:mode===8?.8:.35
 const q=smooth((u-.02)/(tick-.065)),drag=mode===4?smooth((u-.24)/.46):0
 const x=8+q*(mode===4?16:58)+drag*49,y=86-q*(mode===4?28:39)-Math.sin(q*Math.PI)*22*power-drag*12-Math.sin(drag*Math.PI)*11
 const after=u-tick,press=clamp(1-Math.abs(after)/.05),ripple=clamp(after*5)
 const cursor=<div style={{...abs(x,y),zIndex:9,transform:'scale('+(1-.2*press)+')',transformOrigin:'top left'}}>
 <div style={{...abs(0,0),width:scale*.14,height:scale*.14,borderRadius:'50%',border:'3px solid '+a,opacity:after<0?0:1-ripple,transform:'translate(-50%,-50%) scale('+ripple+')'}}/>
 <svg viewBox="0 0 30 36" width={scale*.081} style={{filter:'drop-shadow(2px 3px 3px #0005)'}}><path d="M2 2L26 18L15 19L20 31L14 34L9 22L2 29Z" stroke="#141e28" strokeWidth="1.5" fill="white"/></svg></div>
 const topbar=<div style={{display:'flex',gap:scale*.012,padding:scale*.024,borderBottom:'1px solid '+fg+'22'}}>{[1,.6,.3].map(v=><div key={v} style={{background:a,opacity:v,width:.018*scale,height:.018*scale,borderRadius:'100%'}}/>)}</div>
 const progress=smooth((u-.36)*2.8)
 return <div style={{position:'relative',width:W,height:H,fontSize:size,display:'grid',alignItems:'center'}}>
 {mode===7?<svg viewBox="0 0 1000 520" width="100%" height="100%">
 <defs><path id="arcText" d="M45 405 Q500 -110 955 405"/></defs>
 <text fontWeight="800" fontSize={Math.min(118,880/Math.max(1,Array.from(text).length))} fill={a}><textPath href="#arcText" startOffset={(106-56*smooth(u*1.4))+'%'} textAnchor="middle">{text}</textPath></text></svg>:
 mode===8?<div style={{...plate,padding:'4%',display:'flex',gap:scale*.04,alignItems:'center'}}><span style={{color:a}}>⌕</span><div style={{flex:1,fontSize:fit(text,W*.68,H*.37,scale*.09)}}>{Array.from(text).slice(0,Math.ceil(text.length*smooth((u-.1)/.63))).join('')}<span style={{color:a,opacity:.5+.5*Math.cos(u*42)}}>▏</span></div><b style={{color:a}}>↵</b></div>:
 mode===2||mode===1?<div style={{display:'flex',flexDirection:'column',gap:scale*.028}}>{group.map((v,i)=>{
 const t=mode===1?.18+i*.45/group.length:.16+i*.72/group.length,g=spring((u-t+.05)*4)
 return <div key={i} style={{...plate,padding:scale*.032,maxWidth:'85%',alignSelf:mode===2&&i%2===0?'flex-start':'flex-end',background:i%2?a:b,color:i%2?b:fg,opacity:clamp(g),transform:'translateY('+(1-g)*scale*.13+'px)',fontSize:fit(v,W*.64,H*.5/group.length,Math.min(scale*.068,H*.6/group.length))}}>{mode===1&&<b style={{color:a}}>●　</b>}{v}</div>
 })}</div>:
 mode===4?<><div style={{...abs(51,30),width:'44%',height:'36%',border:'2px dashed '+a,borderRadius:scale*.04,background:u>.74?a+'28':'transparent'}}/>
 <div style={{...plate,...abs(24+49*drag,58-12*drag-Math.sin(drag*Math.PI)*11),width:'42%',padding:scale*.045,transform:'translate(-50%,-50%) rotate('+Math.sin(drag*Math.PI)*-6+'deg)',textAlign:'center',fontSize:fit(text,W*.33,H*.35,scale*.074)}}>{image||text}</div></>:
 mode===5||mode===6?<div style={{textAlign:'center',position:'relative',overflow:'hidden'}}>
 {image&&<div style={{height:H*.56,filter:'blur('+(mode===5?progress*scale*.015:0)+'px)'}}>{image}</div>}
 {group.map((v,i)=><div key={i} style={{fontWeight:750,margin:'0.3em',filter:'blur('+(mode===6?0:(i%2?1-progress:group.length===1?1-progress:progress)*scale*.016)+'px)',color:i%2?a:fg,transform:'scale('+(1+.04*Math.sin(u*3.14))+')'}}>{v}</div>)}
 {mode===6&&<div style={{...abs(0,0),width:'100%',height:'100%',background:'repeating-linear-gradient(0deg,transparent 0px 3px,#0005 3px 4px),linear-gradient(transparent '+(u*130-25)+'%, '+a+'77 '+u*130+'%, transparent '+(u*130+3)+'%)'}}/>}</div>:
 Array.from({length:mode===3?1:3},(_,i)=>{
 const t=mode===3?1:spring((u-.1*i)*3.3)
 return <div key={i} style={{...plate,...abs(mode===3?5:3+i*(4+vary*4),mode===3?8:5+i*10),width:mode===3?'90%':'78%',height:mode===3?'84%':'70%',opacity:clamp(t),transform:'translateY('+(1-t)*H*.26+'px) scale('+(1-.04*press)+')'}}>{topbar}
 {image?<div style={{height:'82%'}}>{image}</div>:<div style={{padding:'5%',fontSize:fit(text,W*.58,H*.25,scale*.075)}}>{text}
 <div style={{background:a,height:scale*.012,width:18+58*progress+'%',margin:'4% 0'}}/>
 {Array.from({length:Math.ceil(2+dens*4)},(_,j)=><div key={j} style={{background:fg+'25',height:.014*scale,marginBottom:.021*scale,width:87-j*9+'%'}}/>)}</div>}
 </div>})}
 {mode===3&&<div style={{...plate,...abs(46,50),padding:scale*.05,opacity:smooth((u-.66)*10),color:a}}>✓</div>}
 {[0,3,4,8].includes(mode)&&cursor}
 </div>
}
