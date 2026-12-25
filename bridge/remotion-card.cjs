const fs=require('fs'),path=require('path'),req=require('module').createRequire(path.resolve('package.json'))
const {bundle}=req('@remotion/bundler'),{selectComposition,renderMedia}=req('@remotion/renderer')
async function render(){
 const inputProps=JSON.parse(fs.readFileSync(process.argv[2],'utf8'))
 const dir=fs.mkdtempSync(path.resolve('tmp','card-'))
 try{
 const entry=inputProps.studioRecipe?path.resolve('AI-Cut-Templates.tsx'):path.join(dir,'index.jsx')
 if(!inputProps.studioRecipe) fs.writeFileSync(entry,`import React from 'react'
import {registerRoot,Composition,AbsoluteFill,useCurrentFrame} from 'remotion'
function Card(p){
 const t=useCurrentFrame()/p.frames,q=1-Math.pow(1-Math.min(1,t*4),4)
 return <AbsoluteFill style={{background:'radial-gradient(ellipse at '+(15+t*60)+'% 10%,'+p.accent+'66,'+p.base+' 70%),'+p.base,color:p.ink,fontFamily:p.font||'Microsoft YaHei',justifyContent:'center',alignItems:'center'}}>
 <div style={{width:'80%',opacity:q,transform:'translateY('+(1-q)*40+'px)',fontSize:Math.min(p.height*.095,p.width*.72/Math.max(5,p.text.length*.55)),fontWeight:800,overflowWrap:'anywhere',whiteSpace:'pre-wrap'}}><div style={{background:p.accent,width:q*28+'%',height:p.height*.009,marginBottom:'4%'}}/>{p.text}<div style={{fontSize:'52%',marginTop:'3%',color:p.accent}}>{p.sub}</div></div></AbsoluteFill>
}
registerRoot(()=> <Composition id="Card" component={Card} width={320} height={180} fps={25} durationInFrames={10} calculateMetadata={({props:p})=>({width:p.width,height:p.height,fps:p.fps,durationInFrames:p.frames})}/>)`)
 const serveUrl=await bundle({entryPoint:entry,outDir:path.join(dir,'dist'),enableCaching:false})
 const opts={serveUrl,inputProps}
 const composition=await selectComposition({...opts,id:'Card'})
 await renderMedia({...opts,composition,codec:'h264',outputLocation:process.argv[3],concurrency:2})
 }finally{fs.rmSync(dir,{recursive:true,force:true})}
}
render().catch(e=>{console.error(e);process.exitCode=1})