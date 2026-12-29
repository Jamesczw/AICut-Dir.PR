import React from 'react'
import {useCurrentFrame,useVideoConfig,delayRender,continueRender,cancelRender} from 'remotion'
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>clamp(x)**2*(3-2*clamp(x))
const rand=i=>Math.abs(Math.sin(i*47.127+19)*5543.739)%1
const pi=Math.PI
export default function Design(p){
 const f=useCurrentFrame(),{width:w,height:h,durationInFrames:n}=useVideoConfig()
 const canvas=React.useRef(null)
 const [img,set]=React.useState(null)
 const [handle]=React.useState(()=>p.有图?delayRender('Design asset'):null)
 React.useEffect(()=>{
  if(handle===null)return
  const im=new Image();let alive=true
  im.onload=()=>{if(alive)set(im)}
  im.onerror=()=>{if(alive)cancelRender(new Error('素材无法读取'))}
  im.src=ASSET
  return ()=>{alive=false}
 },[handle])
 React.useLayoutEffect(()=>{
  if(handle!==null&&!img)return
  const c=canvas.current.getContext('2d'),t=1-(1-clamp(f/Math.max(1,n-1)))**p.动画速度
  paint(c,p,w,h,t,img)
  if(handle!==null&& !canvas.current.dataset.ready){canvas.current.dataset.ready='1';continueRender(handle)}
 },[p,f,w,h,img,handle])
 return <canvas width={w} height={h} ref={canvas}/>
}
function paint(c,p,w,h,t,img){
 const u=Math.min(w,h),x=w/2,y=h/2,A=p.强调色,I=p.文字色,K=p.镜头,move=ease(t),d=p.反向?-1:1
 c.resetTransform();c.clearRect(0,0,w,h);c.save()
 if(!p.透明通道){
  const g=c.createRadialGradient(x+d*u*(t-.5)*.28,y,0,x,y,Math.hypot(x,y))
  g.addColorStop(0,A+'48');g.addColorStop(1,p.背景色);c.fillStyle=g;c.fillRect(0,0,w,h)
 }
 c.translate(x,y)
 const line=(pts,color=A,width=.002,alpha=1)=>{c.save();c.globalAlpha*=clamp(alpha);c.strokeStyle=color;c.lineWidth=u*width;c.beginPath();pts.forEach(([a,b],i)=>i?c.lineTo(a,b):c.moveTo(a,b));c.stroke();c.restore()}
 const ring=(a,b,r,color=A,alpha=1,arc=2*pi)=>{c.save();c.globalAlpha*=clamp(alpha);c.strokeStyle=color;c.lineWidth=.003*u;c.beginPath();c.arc(a,b,r,0,arc);c.stroke();c.restore()}
 const text=(s,size,yy,col=I,ctx=c)=>{ctx.fillStyle=col;ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='800 '+size+'px "'+p.字体+'",sans-serif';ctx.fillText(s,0,yy,.84*w)}
 const image=(ctx,scale)=>{let q=Math.min(.72*w/img.width,.62*h/img.height)*scale;ctx.drawImage(img,-img.width*q/2,-img.height*q/2,img.width*q,img.height*q)}
 const title=p.主文案,sz=p.主标题字号||Math.min(u*.185,w*.76/Math.max(2,Array.from(title).length))
 const plate=(ctx,scale=1)=>{if(img)image(ctx,scale);else text(title,sz*scale,0,I,ctx)}
 if(K==='隧道穿越'||K==='透视景深'){
  const warp=K==='隧道穿越'
  c.save();c.rotate(d*(warp?.22:.025)*(1-move))
  for(let i=0;i<52;i++){
   let z=(i/52+(warp?t*t*.88:t*.07))%1,r=.025/(1.015-z)
   c.save();c.translate(d*(1-z)*w*(t-.5)*.24,0)
   if(warp){
    const a=r*w,b=r*h
    line([[-a,-b],[a,-b],[a,b],[-a,b],[-a,-b]],i%7?A:I,.0007+.003*z,Math.pow(z,4))
    for(let j=0;j<4;j++){const k=j*pi/2+.785;line([[Math.cos(k)*a,Math.sin(k)*b],[Math.cos(k)*a*1.24,Math.sin(k)*b*1.24]],I,.002,z*z*.55)}
   }else{
    const a=(rand(i)-.5)*w*1.4,b=(rand(i+80)-.5)*h*1.25
    c.translate(a+d*(t-.5)*z*w*.29,b);c.rotate(rand(i+5)*1.4);c.fillStyle=i%3?A:I;c.globalAlpha=.06+.19*z
    if(z>.78)c.filter='blur('+u*.012+'px)'
    c.fillRect(0,0,u*(.02+.17*z*z),u*(.02+.11*z*z))
   }
   c.restore()
  }
  c.restore();c.save();c.translate(d*(1-move)*u*.08,0);c.globalAlpha=ease(t*4);plate(c,warp?.15+.85*ease(t*1.35):.85+.22*move);c.restore()
 }else if(K==='空间标注'||K==='扫描网格'){
  const scan=K==='扫描网格',v=d*(move-.5)*h
  if(img)image(c,.78)
  if(scan){
   for(let i=-14;i<=14;i++)line([[i*w/40,-h*.26],[i*w*.13,y]],A,.001,.45)
   for(let i=0;i<22;i++){let b=-h*.26+h*.8*((i+t)/22)**2;line([[-x,b],[x,b]],A,.001,.43)}
   const g=c.createLinearGradient(0,v-u*.12,0,v+u*.12);[0,.5,1].forEach((k,i)=>g.addColorStop(k,A+(i===1?'99':'00')));c.fillStyle=g;c.fillRect(-x,v-u*.12,w,u*.24);line([[-x,v],[x,v]],I,.003)
  }
  const ax=w*(p.锚点X/100-.5),ay=h*(p.锚点Y/100-.5),b=ay>0?-u*.24:u*.24
  ring(ax,ay,u*.023);ring(ax,ay,u*(.04+t% .33*.12),A,1-t%.33/.33)
  line([[ax,ay],[ax+(0-ax)*ease(t*4),ay+(b-ay)*ease(t*4)],[w*.33*ease((t-.22)*4),ay+(b-ay)*ease(t*4)]],A)
  c.globalAlpha=ease((t-.22)*4);text(title,Math.min(sz,u*.061),b-u*.06)
 }else if(K==='液态金属'||K==='粒子重组'){
  const mask=document.createElement('canvas');mask.width=w;mask.height=h
  const m=mask.getContext('2d');m.translate(x,y);plate(m)
  if(K==='液态金属'){
   const g=m.createLinearGradient(-x+w*(t-.5)*.35,-u*.2,x+w*(t-.5)*.35,u*.2)
   for(let j=0;j<=56;j++)g.addColorStop(j/56,['#334455',I,A,'#142439','#effaff','#657487','#ffffff'][j%7])
   m.globalCompositeOperation='source-in';m.fillStyle=g;m.fillRect(-x,-y,w,h)
   const q=ease(t*1.5)
   c.save();c.beginPath()
   for(let i=-1;i<=1;i++){let a=i*w*(.41-.2*q),b=u*Math.sin(i*4+t*7)*.15*(1-q),r=u*.055+q*q*Math.hypot(x,y);c.moveTo(a+r,b);c.arc(a,b,r,0,pi*2)
    if(q<.96){c.save();c.fillStyle=g;c.globalAlpha=1-q;const bead=new Path2D();bead.arc(a,b,u*.055*(1-q),0,pi*2);c.fill(bead);c.restore()}}
   c.globalAlpha=1;c.clip();c.drawImage(mask,-x,-y);c.restore()
  }else{
   const q=ease((p.反向?1-t:t)*1.38),pixels=m.getImageData(0,0,w,h).data,step=Math.max(2,Math.ceil(Math.sqrt(w*h/42000)))
   c.fillStyle=A;c.globalAlpha=1-ease((q-.9)*10)
   for(let a=0;a<w;a+=step)for(let b=0;b<h;b+=step){
    const k=(b*w+a)*4;if(pixels[k+3]<90)continue
    const phi=rand(k)*pi*2+q*4,r=(1-q)*u*(.1+rand(k+1)*.61)
    c.fillRect(a-x+r*Math.cos(phi),b-y+r*Math.sin(phi),step*.82,step*.82)
   }
   c.globalAlpha=ease((q-.75)*4);c.drawImage(mask,-x,-y)
  }
 }else if(K==='镜面折射'||K==='折纸展开'||K==='水墨显影'){
  const fold=K==='折纸展开',ink=K==='水墨显影',N=ink?84:12
  for(let i=0;i<N;i++){
   const j=d>0?i:N-i-1,q=ease((t-.41*j/N)*2.05),a=-x+i*w/N
   if(!q)continue
   c.save();c.beginPath();c.rect(a,-y,w/N+1,ink?h*clamp(q*1.35-rand(i)*.28):h);c.clip()
   if(fold){c.translate(a,0);c.transform(q,Math.sin(q*pi)*(i%2?1:-1)*.65,0,1,-a*q,0)}
   if(!fold&&!ink){c.translate(0,(1-q)*u*.22);c.scale(1,-Math.cos(q*pi))}
   c.globalAlpha=q;plate(c)
   if(fold){c.fillStyle='rgba(0,0,0,'+(1-q)*(i%2?.35:.13)+')';c.fillRect(-x,-y,w,h)}
   c.restore()
  }
  if(ink){for(let i=0;i<80;i++){c.fillStyle=A;c.globalAlpha=rand(i)*Math.sin(pi*t)*.6;c.beginPath();c.arc(w*(rand(i)-.5),u*(rand(i+84)-.5)*.5,u*.01*rand(i+7),0,pi*2);c.fill()}}
  else if(!fold){let a=d*w*(move-.5);line([[a,-y],[a,y]],I,.012,Math.sin(pi*t));line([[a-u*.01,-y],[a-u*.01,y]],A,.05,.35*Math.sin(pi*t))}
 }else{
  c.save();c.rotate(d*t*pi);c.shadowBlur=u*.018;c.shadowColor=A
  for(let j=0;j<6;j++){c.rotate(1.04);let points=[];for(let i=0;i<=70;i++){let a=i/70*1.65,r=u*(.28+.045*Math.sin(i*.17+t*11)+.035*rand(i+j+Math.floor(25*t)));points.push([r*Math.cos(a),r*Math.sin(a)])}line(points,j%2?A:I,.0025,.86)}
  c.restore();plate(c,.65+.18*ease(t*3))
 }
 c.restore()
 if(p.副标题){c.save();c.translate(x,y);c.globalAlpha=ease((t-.42)*4);text(p.副标题,.037*u,.38*u);c.restore()}
}
const ASSET=__IMAGE_DATA__
