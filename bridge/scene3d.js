// Frame-addressable Three.js set. Only decoded local pixels and bounded numeric art direction.
window.installPhotoScene=async function(p,src,photo){
 const T=await import(src),aspect=p.width/p.height
 const renderer=new T.WebGLRenderer({antialias:true,alpha:false,preserveDrawingBuffer:true})
 renderer.setSize(p.width,p.height,false);renderer.outputColorSpace=T.SRGBColorSpace
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(38,aspect,.02,80)
 const tex=await new T.TextureLoader().loadAsync(photo)
 tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy())
 const ratio=tex.image.width/tex.image.height,ink=new T.Color(p.accent)
 const portal=p.style==='portal',drift=p.style==='drift',gallery=p.style==='gallery'
 const H=drift?2.68*Math.max(1,aspect/ratio):Math.min(1.74,2.08*aspect/ratio),W=H*ratio
 const scale=Math.min(1,aspect),unit=Math.min(1,Math.min(H,W)/1.2)
 let seed=72073
 const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 function mesh(parent,geo,mat,x=0,y=0,z=0){
  const m=new T.Mesh(geo,mat);m.position.set(x,y,z);parent.add(m);return m
 }
 const solid=(c,opacity=1)=>new T.MeshBasicMaterial({color:c,transparent:opacity<1,opacity,depthWrite:opacity===1})
 const metal=new T.MeshStandardMaterial({color:0x374550,roughness:.32,metalness:.67})
 const satin=new T.MeshStandardMaterial({color:0x152331,roughness:.4,metalness:.24})
 const glow=solid(ink)
 const glowMap=document.createElement('canvas');glowMap.width=glowMap.height=128
 const ctx=glowMap.getContext('2d'),grad=ctx.createRadialGradient(64,64,0,64,64,64)
 for(const [q,a] of [[0,1],[.08,.85],[.36,.22],[1,0]])grad.addColorStop(q,'rgba(255,255,255,'+a+')')
 ctx.fillStyle=grad;ctx.fillRect(0,0,128,128)
 const spark=new T.CanvasTexture(glowMap)
 scene.background=new T.Color(0x060b13);scene.fog=new T.FogExp2(0x080f19,.041)
 function haze(x,y,z,w,h,opacity){
  const s=new T.Sprite(new T.SpriteMaterial({map:spark,color:ink,opacity,transparent:true,blending:T.AdditiveBlending,depthWrite:false}))
  s.position.set(x,y,z);s.scale.set(w,h,1);scene.add(s);return s
 }
 haze(-1,.48,-3,15,9,.32);haze(2,-.6,-1,8,7,.12)
 scene.add(new T.HemisphereLight(0xd6f1ff,0x445069,1.35))
 const sun=new T.DirectionalLight(0xfffae9,3.7);sun.position.set(-3,6,4);scene.add(sun)
 const rim=new T.PointLight(ink,9,8);rim.position.set(1.4,.7,1.5);scene.add(rim)
 const frame=new T.Group();scene.add(frame)
 const imageMat=new T.MeshBasicMaterial({map:tex,transparent:true,fog:false})
 mesh(frame,new T.PlaneGeometry(W,H),imageMat)
 const rings=[]
 function ring(parent,r,t,mat,z,arc=2*Math.PI){
  return mesh(parent,new T.TorusGeometry(r,t,8,144,arc),mat,0,0,z)
 }
 if(!drift){
  const border=.038*unit
  mesh(frame,new T.BoxGeometry(W+2*border,H+2*border,.084),metal,0,0,-.046)
  mesh(frame,new T.BoxGeometry(W+border,H+border,.01),glow,0,0,-.008)
  const R=Math.hypot(W,H)*.535+.08
  for(let i=0;i<3;i++){
   const holder=new T.Group();scene.add(holder)
   holder.position.z=-.65-i*.24;holder.rotation.y=.12+i*.17
   ring(holder,R+.21*i,.016,metal,0)
   ring(holder,R+.21*i,.008,glow,.018,Math.PI*(.38+i*.21))
   rings.push(holder)
  }
  if(gallery){
   const floor=-H*.5-.105
   mesh(scene,new T.PlaneGeometry(50,50),satin,0,floor-.14,0).rotation.x=-Math.PI/2
   const R=Math.max(.65,W*.61)
   for(const [dy,h,k,mat] of [[-.068,.122,1,metal],[-.008,.014,.975,glow],[.014,.03,.972,satin]]){
    mesh(scene,new T.CylinderGeometry(R*k,R*k,h,112),mat,0,floor+dy,0)
   }
   const trim=ring(scene,R*.89,.005,glow,0);trim.position.y=floor+.031;trim.rotation.x=-Math.PI/2
   for(let i=-11;i<=11;i++){
    const x=i*.36
    mesh(scene,new T.BoxGeometry(.038,5,.1),metal,x,0,-3.3)
    if(i%3===0)mesh(scene,new T.BoxGeometry(.007,1.6,.005),solid(ink,.32),x,rand()*2-1,-3.23)
   }
  }
 }
 const gates=[]
 if(portal){
  for(let j=0;j<15;j++){
   const holder=new T.Group();scene.add(holder)
   holder.position.z=.75+j*.49
   const r=.91*scale
   ring(holder,r,.04,metal,0)
   ring(holder,r-.01,.008,glow,.038,Math.PI*1.29)
   ring(holder,r+.09,.005,solid(ink,.45),0,Math.PI*.75).rotation.z=Math.PI*1.4
   gates.push(holder)
  }
 }
 const dust=new T.Group();scene.add(dust)
 for(let j=0;j<3;j++){
  const points=[]
  for(let k=0;k<(drift?65:270);k++){
   const x=(rand()-.5)*7*aspect,y=(rand()-.5)*5,z=(rand()*1.6-1+j)*1.16
   if(z>0&&Math.abs(x)<W*.46&&Math.abs(y)<H*.46&&!drift)continue
   points.push(x,y,z)
  }
  const geom=new T.BufferGeometry();geom.setAttribute('position',new T.Float32BufferAttribute(points,3))
  const mat=new T.PointsMaterial({map:spark,color:j===2?0xfff4c5:ink,size:[.06,.034,.023][j],transparent:true,opacity:drift?.42:.9,depthWrite:false,blending:T.AdditiveBlending})
  dust.add(new T.Points(geom,mat))
 }
 window.paintScene=(g,idx)=>{
  const t=idx/(p.frames-1),q=t*t*(3-2*t),amp=.66+.34*p.speed
  const spin=(q-.5)*amp
  frame.rotation.y=gallery?-.28*(1-q)*amp:0
  frame.position.y=gallery?.065+.018*Math.sin(q*Math.PI):0
  if(portal){
   const pos=3.58+4.8*Math.pow(1-q,2)
   camera.position.set(.03*Math.sin(q*Math.PI*2)*scale,0,pos)
   camera.lookAt(0,0,0);camera.rotateZ((1-q)*.13*amp)
   for(const [j,gate] of gates.entries()){
    gate.rotation.z=j*.83+(j%2?1:-1)*spin*1.4
    gate.visible=gate.position.z<pos-.03
    gate.scale.setScalar(1+q*q*2.5/scale)
   }
  }else{
   camera.position.set((drift?.36:1.05)*spin*scale,.26-(drift?.21:.065)*q,(drift?3.62-.21*q*amp:3.9-.41*q*amp))
   camera.lookAt(drift?.19*spin*scale:0,drift?.06*spin:0,0)
  }
  for(const [i,r] of rings.entries())r.rotation.z=i*2.1+spin*(i%2?-.87:1.26)
  rim.position.x=2.35*spin;dust.rotation.z=.11*spin;dust.position.y=q*.16
  renderer.render(scene,camera);g.drawImage(renderer.domElement,0,0)
 }
}
