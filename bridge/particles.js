// Seeded Three.js motion. No remote imports, evaluation of model code, or wall-clock animation.
window.installParticles=async function(p,src){
 const T=await import(src)
 const gl=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true})
 gl.setSize(p.width,p.height,false)
 gl.setClearColor(0,0)
 const scene=new T.Scene(),aspect=p.width/p.height
 const cam=new T.PerspectiveCamera(50,aspect,.01,40);cam.position.z=3
 const height=6*Math.tan(25*Math.PI/180),width=height*aspect
 let seed=942637
 const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 const warp=p.kind==='warp',N=warp?3500:15000
 let candidates=[]
 if(!warp){
  let canvas=document.createElement('canvas');canvas.width=1260;canvas.height=720
  const c=canvas.getContext('2d'),lines=Array.from(p.text.match(/.{1,10}/gu)||[])
  let size=Math.min(212,Math.floor(600/lines.length),Math.floor(1180/Math.max(...lines.map(i=>Array.from(i).length))))
  c.textBaseline='middle';c.textAlign='center';c.font='900 '+size+'px "Microsoft YaHei"';c.fillStyle='#fff'
  lines.forEach((t,i)=>c.fillText(t,630,360+(i-(lines.length-1)/2)*size*1.08,1170))
  const alpha=c.getImageData(0,0,1260,720).data
  for(let y=0;y<720;y+=2)for(let x=0;x<1260;x+=2)if(alpha[(y*1260+x)*4+3]>120)candidates.push([x,y])
  if(!candidates.length)throw Error('没有可用文字轮廓')
 }
 const points=new Float32Array(N*3),colors=new Float32Array(N*3),source=[],target=[]
 const ink=new T.Color(p.ink),accent=new T.Color(p.accent)
 for(let i=0;i<N;i++){
  const t=rand()*Math.PI*2,r=.06+rand()**.6*2.5
  source.push([Math.cos(t)*r,Math.sin(t)*r,rand(),rand()])
  if(!warp){
   const [x,y]=candidates[Math.floor(rand()*candidates.length)],s=Math.min(width*.9,height*1.16)/1260
   target.push([(x-630)*s,(360-y)*s+height*(.5-Math.min(.68,Math.max(.32,p.y))),-.08*rand()])
  }
  const color=accent.clone().lerp(ink,rand()**2)
  color.toArray(colors,i*3)
 }
 const geom=new T.BufferGeometry()
 geom.setAttribute('position',new T.BufferAttribute(points,3));geom.setAttribute('color',new T.BufferAttribute(colors,3))
 const texCanvas=document.createElement('canvas');texCanvas.width=texCanvas.height=32
 const ctx=texCanvas.getContext('2d'),grad=ctx.createRadialGradient(16,16,0,16,16,16)
 for(let [v,a] of [[0,1],[.35,.96],[.65,.38],[1,0]])grad.addColorStop(v,'rgba(255,255,255,'+a+')')
 ctx.fillStyle=grad;ctx.fillRect(0,0,32,32)
 const mat=new T.PointsMaterial({size:warp?.024:.014,map:new T.CanvasTexture(texCanvas),vertexColors:true,transparent:true,depthWrite:false,depthTest:false,blending:T.NormalBlending})
 const cloud=new T.Points(geom,mat);cloud.frustumCulled=false;scene.add(cloud)
 const clamp=x=>Math.min(1,Math.max(0,x)),ease=x=>x*x*(3-2*x)
 window.paintParticles=(g,f)=>{
  let q=f/(p.frames-1),u=p.kind==='disperse'?1-q:q
  mat.opacity=clamp(Math.min(q*10,(1-q)*9))
  for(let i=0;i<N;i++){
   const [x,y,z,d]=source[i],j=i*3
   if(warp){
    const t=(z+q*(.55+.8*d)+q*q*.42)%1
    points[j]=x;points[j+1]=y;points[j+2]=2.8-15*(1-t)**1.45
   }else{
    const k=1-ease(clamp((u-.13*d)/(.28+p.tempo*.5))),a=k*(.6+1.2*d),b=target[i]
    points[j]=b[0]+(x*Math.cos(a)-y*Math.sin(a))*k
    points[j+1]=b[1]+(x*Math.sin(a)+y*Math.cos(a))*k
    points[j+2]=b[2]+(4*z-2)*k
   }
  }
  geom.attributes.position.needsUpdate=true;cloud.rotation.z=warp?q*.32:0
  gl.render(scene,cam);g.drawImage(gl.domElement,0,0)
 }
}
