// Use local HyperFrames runtime, Motion Graphics' time functions and Lower Thirds' canvas helpers.
const fs=require('fs'),path=require('path'),{once}=require('events')
const base=process.cwd(),mods=path.join(base,'node_modules'),skills=path.dirname(__dirname)
const {chromium}=require(path.join(mods,'playwright-core'))
const read=f=>fs.readFileSync(f,'utf8')
const skillRoot=fs.existsSync(path.join(skills,'motion-graphics'))?skills:path.join(process.env.CODEX_HOME||path.join(require('os').homedir(),'.codex'),'skills')
async function render(){
 const p=JSON.parse(read(process.argv[2]).replace(/^\uFEFF/,''))
 const browser=await chromium.launch({executablePath:p.edge,headless:true,args:['--disable-background-networking','--disable-extensions','--no-first-run']})
 try{
 const page=await browser.newPage({viewport:{width:p.width,height:p.height},offline:true})
 page.on('pageerror',e=>console.error(e.message))
 const duration=p.frames/p.fps
 await page.setContent('<!doctype html><html lang="zh-CN"><head><style>*{margin:0}body{background:transparent}</style></head><body><div id="composition" data-composition-id="main" data-fps="'+p.fps+'" data-width="'+p.width+'" data-height="'+p.height+'" data-start="0" data-duration="'+duration+'"><canvas width="'+p.width+'" height="'+p.height+'" id="scene"></canvas></div></body></html>')
 await page.addScriptTag({path:path.join(mods,'gsap/dist/gsap.min.js')})
 const mg=read(path.join(skillRoot,'motion-graphics/assets/template/js/engine.js'))
 const lower=read(path.join(skillRoot,'lower-thirds/templates/lower-third.html'))
 const helpers=lower.slice(lower.indexOf('const clamp ='),lower.indexOf('const tIn ='))
 if(!helpers.includes('function fit'))throw Error('Lower Thirds template incompatible')
 await page.addScriptTag({content:'window.mg=(()=>{'+mg.replace(/^export /gm,'')+';return {spring,ease,hash}})();window.lt=(()=>{const ctx=document.querySelector("canvas").getContext("2d");'+helpers+';return {move,fit,ease}})()'})
 let productModule
 if(['gather','disperse','warp','photo3d','product'].includes(p.kind)||p.sequence?.some(s=>s.visual==='product')){
  const lib=path.resolve(base,'../particles/node_modules/three/build')
  const uri=t=>'data:text/javascript;base64,'+Buffer.from(t).toString('base64')
  const core=uri(read(path.join(lib,'three.core.min.js')))
  const src=uri(read(path.join(lib,'three.module.min.js')).replaceAll('./three.core.min.js',core))
  if(p.kind==='product'||p.sequence)productModule=src
  else if(p.kind==='photo3d'){
   const photo='data:image/png;base64,'+fs.readFileSync(p.texture).toString('base64')
   await page.addScriptTag({path:path.join(__dirname,'scene3d.js')})
   await page.evaluate(async ({p,src,photo})=>window.installPhotoScene(p,src,photo),{p,src,photo})
  }else{
   await page.addScriptTag({path:path.join(__dirname,'particles.js')})
   await page.evaluate(async ({p,src})=>window.installParticles(p,src),{p,src})
  }
 }
 await page.addScriptTag({path:path.join(__dirname,'motion_art.js')})
 const images={}
 for(const [key,file] of [['plate',p.plate&&'plate.bin'],['asset',p.hasAsset&&'asset.png']]){
  if(!file)continue
  const b=fs.readFileSync(path.join(path.dirname(process.argv[2]),file))
  const mime=b[0]===255?'jpeg':b[0]===82?'webp':'png'
  images[key]='data:image/'+mime+';base64,'+b.toString('base64')
 }
 await page.evaluate(img=>window.installArtwork(img),images)
 if(productModule)await page.evaluate(({p,src,img})=>window.installProduct(p,src,img),{p,src:productModule,img:images.asset})
 await page.evaluate(({p,duration})=>{
  const clock={s:0}
  const tl=gsap.timeline({paused:true}).to(clock,{s:duration,duration,ease:'none'},0)
  window.__timelines={main:tl}
  const c=document.getElementById('scene'),g=c.getContext('2d'),family=p.font||'Microsoft YaHei'
  const {fit,move}=lt, clamp=x=>Math.min(1,Math.max(0,x))
  const color=p.accent,ink=p.ink,main=p.text.trim(),sub=p.sub.trim()
  function panel(x,y,w,h,r,fill){g.fillStyle=fill;g.beginPath();g.roundRect(x,y,w,h,r);g.fill()}
  function text(str,x,y,size,w,col,align='center',stroke=0){
   const px=fit(str,700,family,size,w);g.font='700 '+px+'px "'+family+'"';g.textAlign=align;g.textBaseline='middle'
   if(stroke){g.strokeStyle='#081124';g.lineJoin='round';g.lineWidth=stroke;g.strokeText(str,x,y)}
   g.fillStyle=col;g.fillText(str,x,y)
  }
  function lines(str,n=11){let a=Array.from(str),k=Math.ceil(a.length/n);return Array.from({length:k},(_,i)=>a.slice(i*n,(i+1)*n).join(''))}
  window.drawFrame=async frame=>{
   const t=frame/p.fps
   await window.__player.renderSeek(t)
   if(Math.abs(clock.s-t)>.045)throw Error('HyperFrames seek mismatch '+clock.s+'/'+t)
   const q=p.motion==='static'?0.7:clock.s/(duration-1/p.fps),a=move(q,0,p.tempo),end=1-move(q,.81,.19,lt.ease.in),z=mg.spring(q*2.5,3,.63)
   const opacity=p.motion==='static'?1:Math.min(a,end)
   const rows=lines(main),height=p.identity?156+Math.min(560,74*(p.identity.length-1)):rows.length*108+(sub?80:0)+92
   const y=p.labels?960:Math.max(height/2+115,Math.min(1720-height/2,1920*p.y))
   g.resetTransform();g.clearRect(0,0,p.width,p.height)
   window.drawBackdrop(g,p,frame/(p.frames-1))
   if(p.sequence){
    window.paintSequence({g,p,panel,text,t:frame/p.frames})
    return c.toDataURL('image/png').split(',')[1]
   }
   if(window.paintScene){window.paintScene(g,frame);return c.toDataURL('image/png').split(',')[1]}
   if(window.paintParticles){
    window.paintParticles(g,frame);window.assetBadge(g,p)
    if(p.kind!=='warp'||!main)return c.toDataURL('image/png').split(',')[1]
   }
   g.save();g.globalAlpha=opacity
   const fullArt=['bars','trend','route','timeline','custom','ambient','hud','reaction','brand','product','wipe','comic','emotion','caption'].includes(p.kind)
   const unit=Math.min(p.width/1080,p.height/Math.max(1050,fullArt||p.labels?1050:height+215))
   g.translate(p.width/2,p.labels||fullArt?p.height/2:Math.max((height/2+(p.fine?160:52))*unit,Math.min(p.height-(height/2+(p.fine?160:52))*unit,p.height*y/1920)))
   g.scale(unit,unit)
   if(p.opaque&&!p.studio){
    g.fillStyle='#0c1929';g.fillRect(-p.width/unit,-p.height/unit,2*p.width/unit,2*p.height/unit)
    let zoom=1+.09*(p.push?frame/p.frames:1-frame/p.frames);g.scale(zoom,zoom)
    g.strokeStyle=color;g.lineWidth=2
    for(let i=0;i<9;i++){g.beginPath();g.ellipse(120,-80,700+i*22,620+i*16,0,2.62,5.59);g.stroke()}
   }
   if(p.kind==='wipe')g.globalAlpha=1
   else if(p.motion==='slide')g.translate(-185*(1-a)+90*(1-end),0)
   if(p.kind!=='wipe'&&p.motion==='rise')g.translate(0,125*(1-a)-48*(1-end))
   if(p.kind!=='wipe'&&p.motion==='pop'){let scale=.7+.3*z;g.scale(scale,scale)}
   g.shadowColor='#02091870';g.shadowBlur=15;g.shadowOffsetY=6
   if(p.sparks){
    for(let i=0;i<28;i++){
     let angle=2.4*i,r=100+mg.hash(i+8)*310+110*q
     g.save();g.globalAlpha*=.55;g.translate(Math.cos(angle)*r,Math.sin(angle)*r*.67)
     g.rotate(angle);panel(-7,-2,6+14*mg.hash(i),4,2,color);g.restore()
    }
   }
   if(window.drawArt({g,p,q,a,unit,panel,text,main,sub,clamp})){
    // Specialized illustration or nameplate.
   }else if(p.kind==='flow'||p.kind==='tree'){
    const tree=p.kind==='tree',n=p.labels.length
    const pos=i=>tree?(i===0?[0,-140]:[(i-n/2)*900/(n-1),110]):[0,(i-(n-1)/2)*148]
    g.shadowBlur=0;g.shadowOffsetY=0
    p.labels.forEach((label,i)=>{
     const k=Math.max(0,Math.min(1,q*n*1.5-i))
     if(!k)return
     const [x,y]=pos(i),w=tree&&i?850/(n-1):650
     g.save();g.globalAlpha*=k
     if(i){
      const [u,v]=pos(tree?0:i-1)
      g.strokeStyle=color;g.lineWidth=6;g.beginPath();g.moveTo(u,v+48);g.lineTo(u,(y+v)/2);g.lineTo(x,(y+v)/2);g.lineTo(x,y-54);g.stroke()
      g.fillStyle=color;g.beginPath();g.moveTo(x-12,y-66);g.lineTo(x+12,y-66);g.lineTo(x,y-48);g.fill()
     }
     g.translate(x,y+16*(1-k));panel(-w/2,-48,w,96,22,i?'#142941':color)
     text(label,0,0,43,w-30,i?ink:'#102338','center',1);g.restore()
    })
    if(sub)text(sub,0,tree?222:((n-1)*74+112),35,890,ink,'center',1)
   }else if(p.kind==='lower'){
    const left=-460,h=height-15,top=-h/2
    panel(left,top,920,h,18,'rgba(9,19,34,.92)')
    panel(left,top,12,h,6,color)
    rows.forEach((s,i)=>text(s,left+45,top+92+i*108,88,830,ink,'left'))
    if(sub)text(sub,left+48,h/2-55,44,815,color,'left')
   }else if(p.kind==='counter'){
    let m=main.match(/\d[\d,]*(?:\.\d+)?/),str=main
    if(m&&q<.63){const v=m[0].replaceAll(',','');str=main.replace(m[0],(Number(v)*mg.ease.outCubic(clamp(q/.63))).toFixed((v.split('.')[1]||'').length))}
    text(str,0,-25,184,910,color,'center',9)
    panel(-360*a,90,720*a,6,3,color)
    if(sub)text(sub,0,156,56,850,ink,'center',5)
   }else if(p.kind==='card'){
    let h=height+36;panel(-454,-h/2,908,h,32,'rgba(9,19,34,.94)')
    g.strokeStyle=color;g.lineWidth=3;g.stroke();panel(-55,-h/2+30,110,8,4,color)
    rows.forEach((s,i)=>text(s,0,-h/2+120+i*108,90,825,ink))
    if(sub)text(sub,0,h/2-68,48,810,color)
   }else{
    let idx=0
    rows.forEach((s,j)=>{
     let size=fit(s,700,family,117,890),chars=Array.from(s),width=g.measureText(s).width
     let x=-width/2
     chars.forEach(ch=>{
      g.save();let progress=p.kind==='kinetic'&&p.motion!=='static'?move(q,.34*idx/main.length,.16,lt.ease.back):1
      let w=g.measureText(ch).width
      g.globalAlpha*=clamp(progress);g.translate(x+w/2,(j-(rows.length-1)/2)*124+68*(1-progress));g.scale(1,progress)
      g.strokeStyle='#07152c';g.lineWidth=11;g.lineJoin='round';g.textBaseline='middle';g.textAlign='center';g.strokeText(ch,0,0)
      g.fillStyle=p.kind==='kinetic'&&idx<main.length-2?ink:color;g.fillText(ch,0,0)
      x+=w;idx++;g.restore()
     })
    })
    if(sub)text(sub,0,rows.length*62+52,46,825,ink,'center',5)
   }
   if(p.fine){
    const bottom=p.kind==='card'?height/2+62:p.kind==='kinetic'||p.kind==='title'?rows.length*62+125:272
    text(p.fine,0,bottom,31,816,ink,'center',4)
   }
   g.restore()
   return c.toDataURL('image/png').split(',')[1]
  }
 },{p,duration})
 await page.addScriptTag({path:path.join(mods,'hyperframes/dist/hyperframe.runtime.iife.js')})
 await page.waitForFunction(()=>window.__playerReady&&window.__player?.renderSeek!==undefined,null,{timeout:12000})
 await page.evaluate(()=>document.fonts.ready.then(()=>true))
 for(let i=0;i<p.frames;i++){
  let png=await page.evaluate(i=>window.drawFrame(i),i)
  if(!process.stdout.write(Buffer.from(png,'base64')))await once(process.stdout,'drain')
 }
 }finally{await browser.close()}
}
render().catch(e=>{console.error(e);process.exitCode=1})
