// Only local, decoded images and bounded drawing primitives are used on this canvas.
window.installArtwork=async function(images){
 const load=async src=>{if(!src)return null;const im=new Image();im.src=src;await im.decode();return im}
 const plate=await load(images.plate),asset=await load(images.asset)
 window.drawBackdrop=(g,p,q)=>{
  if(!p.studio||!p.opaque)return
  const {width:w,height:h,base,accent}=p
  g.save();g.fillStyle=base;g.fillRect(0,0,w,h)
  if(plate){
   const scale=Math.max(w/plate.width,h/plate.height)*(1+.045*q)
   const W=plate.width*scale,H=plate.height*scale
   g.drawImage(plate,(w-W)/2,(h-H)/2,W,H)
  }else if(p.pattern!=='solid'){
   const r=Math.max(w,h)*.85
   const gradient=g.createRadialGradient(w*(.2+.6*q),.25*h,0,w*(.2+.6*q),.25*h,r)
   gradient.addColorStop(0,accent+'75');gradient.addColorStop(.5,accent+'19');gradient.addColorStop(1,base)
   g.fillStyle=gradient;g.fillRect(0,0,w,h)
   g.strokeStyle=accent+'38';g.lineWidth=Math.max(1,w/1100)
   if(p.pattern==='grid'){
    const u=Math.max(w,h)/18
    for(let i=-1;i<34;i++){g.beginPath();g.moveTo((i+q)*u,0);g.lineTo((i+q)*u,h);g.moveTo(0,(i-q)*u);g.lineTo(w,(i-q)*u);g.stroke()}
   }else if(p.pattern==='rings'){
    for(let i=1;i<=14;i++){g.beginPath();g.arc(w*.83,h*.84,(i+q)*r/14,0,Math.PI*2);g.stroke()}
   }
  }
  g.restore()
 }
 window.drawArt=({g,p,q,a,unit,panel,text,main,sub,clamp})=>{
  const k=p.kind,col=p.accent,ink=p.ink,pi=Math.PI,tau=2*pi
  const curve=v=>1-(1-clamp(v))**3
  function line(x,y,u,v,c=col,w=5){g.beginPath();g.lineCap='round';g.strokeStyle=c;g.lineWidth=w;g.moveTo(x,y);g.lineTo(u,v);g.stroke()}
  function arc(x,y,r,c=col,w=5,start=0,end=tau){g.beginPath();g.strokeStyle=c;g.lineWidth=w;g.arc(x,y,r,start,end);g.stroke()}
  function dot(x,y,r,c){g.beginPath();g.fillStyle=c;g.arc(x,y,r,0,tau);g.fill()}
  function logo(x,y,w,h){
   if(!asset)return
   const s=Math.min(w/asset.width,h/asset.height),W=asset.width*s,H=asset.height*s
   g.drawImage(asset,x-W/2,y-H/2,W,H)
  }
  const dark='rgba(9,19,34,.92)',labs=p.labels||[],n=labs.length
  g.save();g.shadowBlur=0;g.shadowOffsetY=0
  if(asset&&!['product','brand','custom'].includes(k))logo(360,-355,174,125)
  if(k==='lower'&&p.identity){
   const [name,...info]=p.identity
   const step=Math.min(74,560/Math.max(1,info.length)),h=156+step*info.length
   panel(-454,-h/2,908,h,21,dark);panel(-454,-h/2,12,h,6,col)
   text(name,-408,-h/2+76,79,808,ink,'left')
   info.forEach((v,i)=>{g.save();g.globalAlpha*=curve(q*6-.5*i/Math.max(info.length,1));text(v,-405,130-h/2+step*(i+.5),Math.min(44,step*.74),798,col,'left');g.restore()})
  }else if(k==='caption'||k==='emotion'||k==='comic'){
   g.rotate(k==='caption'?0:-.045+Math.sin(q*40)*.027*(1-q))
   if(k==='comic'||k==='caption'){
    panel(-427,-138,854,276,k==='comic'?83:20,dark)
    if(k==='comic'){g.beginPath();g.fillStyle=dark;g.moveTo(-215,135);g.lineTo(-230,214);g.lineTo(-119,135);g.fill()}
    else text('“',-375,-108,144,110,col)
   }
   if(k!=='caption')for(let i=0;i<14;i++){
    const t=i*tau/14,r=1+.065*Math.sin(i+q*12)
    line(Math.cos(t)*440,Math.sin(t)*169,Math.cos(t)*495*r,Math.sin(t)*255*r,col,12)
   }
   text(main,0,0,k==='caption'?75:117,742,k==='emotion'?col:ink,'center',9)
   if(sub)text(sub,k==='caption'?360:0,199,43,720,ink,k==='caption'?'right':'center',4)
  }else if(k==='bars'||k==='trend'){
   panel(-469,-305,938,610,32,dark)
   const v=p.values,lo=Math.min(0,...v),hi=Math.max(0,...v),y=z=>180-380*(z-lo)/(hi-lo||1)
   const x=i=>(i-(n-1)/2)*850/n
   for(let j=0;j<=4;j++)line(-418,180-j*95,418,180-j*95,'#ffffff26',2)
   line(-418,y(0),418,y(0),'#ffffff85',3)
   let prev
   labs.forEach((l,i)=>{
    const r=curve(q*2.6-i*.95/n),Y=y(v[i]*r),X=x(i)
    if(k==='bars'){
     const w=480/n
     panel(X-w/2,Math.min(Y,y(0)),w,Math.abs(Y-y(0)),8,v[i]===hi?col:col+'b5')
    }else{
     if(prev)line(...prev,X,Y,col,7)
     dot(X,Y,13,col);dot(X,Y,6,'#fff');prev=[X,Y]
    }
    text(l,X,241,37,795/n,ink)
   })
  }else if(k==='timeline'||k==='route'){
   panel(-477,-240,954,480,30,dark)
   const x=i=>-378+i*756/(n-1),y=i=>k==='route'?(i%2?60:-60):0
   for(let i=1;i<n;i++){
    const r=clamp(q*(n-1)*1.7-i+1)
    for(let j=0;j<36*r;j++){
     const pt=t=>[x(i-1+t),y(i-1)*(1-t)+y(i)*t-(k==='route'?90*Math.sin(pi*t):0)]
     line(...pt(j/36),...pt((j+1)/36),col)
    }
   }
   labs.forEach((v,i)=>{
    if(q*1.7<i/(n-1))return
    const X=x(i),Y=y(i)
    arc(X,Y,19+8*Math.sin(q*14-i),col+'88',4);dot(X,Y,11,col)
    text(v,X,i%2?149:-163,36,Math.min(184,774/(n-1)),ink)
   })
  }else if(k==='product'||k==='brand'){
   g.save()
   if(k==='product')window.drawProduct(g,q,a)
   else{
    g.translate(0,-18+Math.sin(q*tau)*16)
    logo(0,0,350,340)
    arc(0,0,220+68*a,col+'88',5,q*tau,q*tau+4.5);arc(0,0,240,col,9,-q*tau,3.7-q*tau)
    if(!asset&&!main){g.rotate(q*1.2);for(let i=0;i<4;i++){g.rotate(pi/2);panel(14,14,115,115,26,col)}}
   }
   g.restore()
   if(main)text(main,0,asset||k==='product'?355:0,63,740,ink,'center',6)
  }else if(k==='reaction'){
   g.rotate(.13*Math.sin(q*12))
   dot(0,0,226,'#ffd25b');arc(0,0,225,'#472020',10)
   const blink=Math.abs(q-.52)<.028,angry=p.mood==='angry',sad=p.mood==='sad'
   for(const i of [-1,1]){
    if(blink)line(i*85-24,-32,i*85+24,-32,'#301c30',14)
    else{dot(i*85,-32,27,'#301c30');dot(i*85+6,-40,8,'white')}
    if(angry||sad)line(i*121,angry?-106:-80,i*48,angry?-80:-106,'#301c30',14)
    dot(i*142,39,24,'#ff9261')
   }
   if(angry||sad)arc(0,157,82,'#301c30',15,3.64,5.78)
   else if(p.mood==='happy')arc(0,35,90,'#301c30',16,.23,2.91)
   else dot(0,93,40+7*Math.sin(q*18),'#301c30')
   if(main)text(main,0,314,70,780,ink,'center',6)
  }else if(k==='hud'||k==='custom'){
   if(k==='custom'&&p.shape==='tiles'){
    for(let i=0;i<16;i++){g.save();g.translate((i%4-1.5)*123,(Math.floor(i/4)-1.5)*123);g.rotate(q*pi+Math.sin(i)*.3);panel(-47,-47,94,94,15,i%3?col:ink);g.restore()}
   }else if(k==='custom'&&p.shape==='wave'){
    for(let i=0;i<60;i++){const h=15+136*Math.sin(i*.19+q*tau)**2;line((i-30)*14,h,(i-30)*14,-h,i%4?col:ink,7)}
   }else if(k==='custom'&&p.shape==='ripple'){
    for(let i=0;i<5;i++){let v=(i/5+q)%1;arc(0,0,40+275*v,col,12-9*v)}
   }else{
    for(let j=1;j<=4;j++){const angle=q*tau*(j%2?-1:1)+j;arc(0,0,160+j*34,col,j%2?4:12,angle,angle+4.2);dot(Math.cos(angle)*(160+j*34),Math.sin(angle)*(160+j*34),10,ink)}
    for(let j=0;j<60;j++){const r=j%5?340:360;const t=j*tau/60;line(325*Math.cos(t),325*Math.sin(t),r*Math.cos(t),r*Math.sin(t),col,5)}
   }
   if(k==='custom')logo(0,0,265,240)
   if(main)text(main,0,asset?398:0,62,651,ink,'center',6)
  }else if(k==='wipe'){
   const W=p.width/unit,H=p.height/unit
   g.transform(1,0,-.31,1,0,0)
   for(let j=2;j>=0;j--)panel((q-.5)*(W*3+H)-W*.45+j*61,-H,W*.9,2*H,0,[col,ink,'#0d1829'][j])
  }else if(k==='ambient'){
   for(let j=0;j<5;j++){
    const x=312*Math.sin(j*1.7+q*4),y=234*Math.cos(q*3+j*1.4)
    const grad=g.createRadialGradient(x,y,0,x,y,293)
    grad.addColorStop(0,(j%2?col:ink)+'a0');grad.addColorStop(1,col+'00');dot(x,y,293,grad)
   }
   if(main)text(main,0,0,80,815,ink,'center',5)
  }else{g.restore();return false}
  if(sub&&!['lower','caption','emotion','comic'].includes(k))text(sub,0,430,43,822,ink,'center',4)
  g.restore();return true
 }
 window.paintSequence=({g,p,panel,text,t})=>{
  const seq=p.sequence,W=p.width,H=p.height
  const idx=seq.reduce((a,s,i)=>t>=s.start?i:a,0)
  const current=seq[idx],q=(t-current.start)/((seq[idx+1]?.start??1)-current.start)
  function paint(s,u,opacity){
   const a=1-(1-Math.min(1,u*3))**3,z=s.move==='zoom'?.78+.22*a:1
   const unit=Math.min(W/1050,H/1080,W*Math.min(s.x,1-s.x)/510,H*Math.min(s.y,1-s.y)/522)
   g.save();g.globalAlpha=opacity
   g.translate(s.x*W+(1-a)*unit*(s.move==='left'?260:s.move==='right'?-260:0),s.y*H+(1-a)*unit*(s.move==='up'?180:0));g.scale(z*unit,z*unit)
   const k=s.visual,col=p.accent,ink=p.ink
   if(['stick','board','strip','actor','teach','idea','book'].includes(k)){
    window.storyArt({g,p,s,u,panel,col,ink,asset})
   }else if(k==='ui'||k==='chart'){
    panel(-430,-278,860,511,34,'#102036');panel(-396,-235,792,43,13,'#34455a')
    for(let i=0;i<3;i++)panel(-369+i*24,-219,12,12,6,i===0?col:ink)
    if(k==='ui'){
     panel(-388,-158,224,327,18,'#203d56')
     for(let i=0;i<4;i++)panel(-363,-117+i*67,161,16,8,i===1?col:'#a5b8cb')
     if(asset){const ratio=Math.min(449/asset.width,180/asset.height);g.drawImage(asset,118-asset.width*ratio/2,-144,asset.width*ratio,asset.height*ratio)}
     else for(let i=0;i<3;i++)panel(-112,-116+53*i,418-i*68,23,10,'#adc9d7')
     panel(-36,78,304,77,25,u>.59?ink:col)
     g.save();g.translate(121+170*Math.max(0,1-u/.58),115+123*Math.max(0,1-u/.58))
     if(u>.58){g.strokeStyle=col;g.lineWidth=6;g.beginPath();g.arc(0,0,(u-.58)*156,0,Math.PI*2);g.stroke()}
     g.fillStyle='white';g.strokeStyle='#142134';g.lineWidth=4;g.beginPath();g.moveTo(0,0);g.lineTo(8,64);g.lineTo(23,44);g.lineTo(55,42);g.closePath();g.fill();g.stroke();g.restore()
    }else for(let i=0;i<8;i++){let h=(85+29*i)*Math.min(1,Math.max(0,u*3-i*.15));panel(-376+i*96,182-h,65,h,8,i===7?ink:col)}
   }else if(k==='product')window.drawProduct(g,u,a)
   else if(k!=='reveal'){
    window.drawArt({g,p:{...p,kind:({reaction:'reaction',scan:'hud',badge:'brand'})[k]||'custom',shape:k},q:u,a,unit,panel,text,main:'',sub:'',clamp:v=>Math.max(0,Math.min(1,v))})
   }else panel(-270*a,88,540*a,7,3,col)
   if(s.label)text(s.label,0,k==='reveal'?0:370,k==='reveal'?108:62,877,ink,'center',6)
   if(p.sub)text(p.sub,0,k==='reveal'?167:450,38,850,col,'center',4)
   g.restore()
  }
  const mix=Math.min(1,q*6)
  if(idx&&mix<1)paint(seq[idx-1],1,1-mix)
  paint(current,q,idx?mix:1)
 }
 window.assetBadge=(g,p)=>{if(asset){const s=Math.min(p.width*.18/asset.width,p.height*.14/asset.height);g.drawImage(asset,p.width*.06,p.height*.06,asset.width*s,asset.height*s)}}
}

// Procedural display stand and real mesh with the optional design mapped onto its face.
window.installProduct=async(p,src,img)=>{
 const T=await import(src),scene=new T.Scene()
 const gl=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true})
 const edge=Math.max(384,Math.ceil(Math.min(p.width,p.height)*.76))
 gl.setSize(edge,edge,false);gl.setClearColor(0,0)
 const cam=new T.PerspectiveCamera(33,1,.1,20)
 cam.position.set(0,.38,6.4);cam.lookAt(0,0,0)
 const rig=new T.Group();scene.add(rig)
 const mat=(color,metalness=.25)=>new T.MeshStandardMaterial({color,roughness:.29,metalness})
 const mesh=(parent,geometry,material,y=0)=>{
  const obj=new T.Mesh(geometry,material);obj.position.y=y;parent.add(obj);return obj
 }
 const color=new T.Color(p.accent)
 const key=new T.DirectionalLight(0xffffff,3.4);key.position.set(-2,4,4);scene.add(key)
 const rim=new T.DirectionalLight(color,3.8);rim.position.set(3,1,-3);scene.add(rim)
 scene.add(new T.HemisphereLight(0xffffff,0x597598,1.55))
 mesh(scene,new T.CylinderGeometry(1.25,1.29,.13,80),mat(0x192d49),-1.22)
 mesh(scene,new T.CylinderGeometry(1.28,1.28,.018,80),new T.MeshBasicMaterial({color}),-1.23)
 let tex
 if(img){tex=await new T.TextureLoader().loadAsync(img);tex.colorSpace=T.SRGBColorSpace}
 const ratio=tex?tex.image.width/tex.image.height:.68
 const W=Math.min(2.16,ratio*2.08),H=W/ratio
 const side=mat(color,.45),body=mat(0x1a2c46,.18)
 const front=tex?new T.MeshStandardMaterial({map:tex,roughness:.56,transparent:true}):body
 mesh(rig,new T.BoxGeometry(W,H,.37),[side,side,side,side,front,body])
 if(!tex){
  const ring=mesh(rig,new T.TorusGeometry(.35,.028,16,64),side);ring.position.z=.20
  for(let i=0;i<3;i++)mesh(rig,new T.BoxGeometry(.85-i*.15,.018,.018),side,-.56-.08*i).position.z=.19
 }
 window.drawProduct=(g,q,a)=>{
  rig.rotation.y=(1-a)*1.3+.28*Math.sin(q*2*Math.PI)
  rig.position.y=.045+.06*Math.sin(q*Math.PI*2)
  key.position.x=4*Math.sin(q*Math.PI*2)
  gl.render(scene,cam);g.drawImage(gl.domElement,-376,-376,752,752)
 }
}
window.storyArt=({g,p,s,u,panel,col,ink,asset})=>{
 const k=s.visual,T=2*Math.PI,t=T*u,action=s.action||'wave',face=s.face||'happy'
 const dark='#182638',paper='#fff5d9',accent='#ef875b'
 function stroke(c,w,...pt){g.beginPath();g.strokeStyle=c;g.lineWidth=w;g.lineCap='round';g.lineJoin='round';g.moveTo(...pt[0]);for(const a of pt.slice(1))g.lineTo(...a);g.stroke()}
 function dot(x,y,r,c){g.beginPath();g.arc(x,y,r,0,T);g.fillStyle=c;g.fill()}
 function figure(x,y,z,dir,skin,mood,act){
  g.save()
  const walk=act==='walk',jump=act==='jump',stick=k==='stick'
  const lift=jump?105*Math.sin(Math.PI*u)**2:walk?8*Math.abs(Math.sin(t*2)):0
  g.translate(x+(walk?dir*100*(u-.5):0),y-z*lift);g.scale(dir*z,z)
  const limb=stick?ink:dark
  for(const i of [-1,1]){
   const step=walk?i*53*Math.sin(t*2):0
   const foot=[i*38+step,177-(walk?Math.max(0,i*Math.cos(t*2))*30:jump?lift*.32:0)]
   stroke(limb,stick?13:22,[0,30],[i*24+step*.55+lift*.25,106],foot,[foot[0]+19,foot[1]])
   let hand=[i*91,17]
   if(walk)hand[0]-=step
   if(jump)hand=[i*124,-159]
   if(i===1){
    if(act==='point')hand=[166,-76+10*Math.sin(t)]
    if(act==='wave')hand=[104+32*Math.sin(3*t),-173+9*Math.cos(3*t)]
    if(act==='think')hand=[26,-104]
   }
   stroke(limb,stick?12:18,[0,-64],[i*82,(hand[1]-43)/2+28],hand)
   dot(...hand,13,limb)
  }
  if(stick)stroke(ink,15,[0,-91],[0,32])
  else{panel(-49,-89,98,137,32,dark);panel(-42,-80,84,119,26,skin)}
  g.translate(0,-152);g.rotate(.06*Math.sin(t)+(act==='think'?.2:0))
  dot(0,0,76,limb);dot(0,0,68,paper)
  if(!stick){panel(-61,-68,122,39,19,skin);panel(-45,-38,126,11,5,dark)}
  for(const i of [-1,1]){
   if(Math.abs(u-.65)<.04)stroke(dark,6,[i*25-7,-4],[i*25+7,-4])
   else dot(i*25,-4,7,dark)
   if(mood==='angry')stroke(dark,6,[i*41,-28],[i*14,-16])
  }
  if(mood==='surprise')dot(0,29,12,dark)
  else{g.beginPath();g.moveTo(-22,24);g.quadraticCurveTo(0,mood==='happy'?52:3,22,24);g.lineWidth=6;g.strokeStyle=dark;g.stroke()}
  g.restore()
 }
 if(k==='board'){
  panel(-445,-294,890,584,26,paper)
  const pts=[]
  for(let j=0;j<=68;j++){const a=.78+j*(T-1.56)/68;pts.push([137*Math.sin(a),-55+137*Math.cos(a)])}
  pts.push([-55,117],[55,117],[96,42],[55,117],[55,160],[-55,160],[-55,195],[55,195])
  const i=Math.min(pts.length-1,Math.floor(u*1.45*pts.length))
  stroke(dark,11,...pts.slice(0,i+1));dot(...pts[i],12,accent)
  for(let j=0;j<9*u-5;j++){let a=j*1.25-.3;stroke(accent,10,[173*Math.cos(a),-55+173*Math.sin(a)],[209*Math.cos(a),-55+209*Math.sin(a)])}
 }else if(k==='idea'){
  for(let j=0;j<9;j++){
   const r=185+105*(1-u),a=j*T/9+t*.12,X=Math.cos(a)*r,Y=Math.sin(a)*r
   stroke(col,6,[0,0],[X*u,Y*u]);dot(X,Y,24+4*Math.cos(j+t),ink)
  }
  dot(0,0,59,col)
 }else if(k==='strip'){
  for(const i of [-1,1]){
   g.save();g.translate(i*217,0);g.rotate(i*.045)
   panel(-202,-272,404,544,18,dark);panel(-192,-262,384,524,14,i<0?paper:'#cce5fa')
   figure(0,43,.87,-i,i<0?accent:col,i<0?'surprise':face,i<0?'think':action)
   g.restore()
  }
 }else if(k==='teach'){
  panel(-53,-238,484,385,24,dark)
  for(let j=0;j<3;j++){
   const a=Math.max(0,Math.min(1,4*u-j))
   dot(17,-157+110*j,20,col);panel(62,-171+110*j,309*a,28,12,ink)
  }
  if(asset){panel(-45,-230,468,366,17,dark);const r=Math.min(420/asset.width,310/asset.height);g.drawImage(asset,190-asset.width*r/2,-50-asset.height*r/2,asset.width*r,asset.height*r)}
  figure(-258,28,1,1,col,face,'point')
 }else{
  if(k==='book'){
   panel(-455,-298,910,584,32,paper);dot(235-u*48,-157,76,'#ffb740')
   for(let i=0;i<2;i++){g.beginPath();g.moveTo(-450,120);g.quadraticCurveTo((i?254:-265)-u*60,-250+i*195,450,130);g.lineTo(450,255);g.lineTo(-450,255);g.fillStyle=i?'#66ab97':'#9ccacc';g.fill()}
  }
  figure(0,15,1,1,col,face,action)
 }
}
