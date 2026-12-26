// Agent owns the full web sign-in flow. No URL, secret or identity is returned here.
let serviceFailures=0
let loginReady=false,loginCheck=null,checkedAt=0,loginTimer=0
function lockPanel(){
 loginReady=false
 $('accountGate').hidden=false
 for(const e of document.querySelectorAll('body>header,body>main,body>footer,#modal'))e.inert=true
}
function showAccount(info){
 $('pickCli').hidden=!!info.external
 const wasReady=loginReady,ok=info.ok===true
 const state=info.state,waiting=state==='pending'
 const btn=$('chatLogin')
 btn.textContent=ok?'Agent 已连接':'重新检测登录'
 btn.style.color=ok?'var(--mint)':'#ffb888'
 btn.title=info.external?'已接入能力 · '+(info.capabilities||[]).join(' / ')+'。点击重新检测。':'使用本机 Agent 登录。点击重新检测。'
 $('chatHelp').hidden=true
 if(ok){
  loginReady=true;$('accountGate').hidden=true
  for(const e of document.querySelectorAll('body>header,body>main,body>footer,#modal'))e.inert=false
  if(!wasReady)setTimeout(()=>run(observe),0)
 }else{
  lockPanel()
  text('accountTitle',waiting?'等待浏览器授权':state==='missing'?'未找到本机 Agent':state==='error'?'暂时无法检测登录':'请先登录 Agent')
  text('accountNote',info.message)
  $('signIn').hidden=!['signed_out','pending','retry'].includes(state)
  $('signIn').textContent=waiting||state==='retry'?'重新打开登录网页':'打开登录网页'
  $('recheckLogin').hidden=false
 }
 checkedAt=Date.now();clearTimeout(loginTimer)
 loginTimer=setTimeout(()=>checkLogin(),ok?30000:waiting?2200:10000)
 return info
}
function checkLogin(retry=false){
 if(loginCheck)return loginCheck
 const controls=[$('chatLogin'),$('signIn'),$('recheckLogin')]
 controls.forEach(e=>e.disabled=true)
 loginCheck=(async()=>{
  let info=await responseJSON(await fetch('/account',{cache:'no-store',headers:{'X-Director':'panel'}}))
  if(!info.ok&&(info.state==='signed_out'||(retry&&['pending','retry'].includes(info.state)))){
   info=await api('/account/login',{action:retry?'retry':'auto'},{'X-Director':'panel'})
  }
  serviceFailures=0;return showAccount(info)
 })().catch(async()=>{
  let offline=false
  try{await fetch('/health',{cache:'no-store'})}catch(_){offline=true}
  if(offline&&embedded&&++serviceFailures<=3)window.parent.postMessage('recover-service','*')
  return showAccount({ok:false,state:'error',message:offline&&embedded&&serviceFailures<=3?'正在恢复后台服务，第 '+serviceFailures+' 次。保留当前输入。':'请双击扩展顶部的启动，或检查本机运行环境。'})
 })
 .finally(()=>{controls.forEach(e=>e.disabled=false);loginCheck=null})
 return loginCheck
}
async function inspectDesk(action){
 if(loginCheck)await loginCheck
 clearTimeout(loginTimer)
 const locked=!loginReady
 if(locked){text('accountTitle','正在恢复 Agent 连接');text('envNote','验证当前 Agent 连接并检查本机组件…')}
 $('pickCli').disabled=$('recheckLogin').disabled=true
 loginCheck=(async()=>{
  try{
   const r=await api('/environment',{action},{'X-Director':'panel'})
   const summary=[r.ok?'✓ Agent · '+r.source+(r.capabilities?' · '+r.capabilities.join(' / '):''):'Agent · '+r.message,...Object.entries(r.components).map(([k,v])=>(v?'✓ ':'需检查 · ')+k)].join('\n')
   showAccount(r)
   if(!r.ok)text('envNote',summary)
   else if(!locked){const box=openBox('本机环境自检');el(box,'p',summary).style.whiteSpace='pre-wrap'}
  }catch(e){if(locked)text('envNote',e.message);else say(e.message);loginTimer=setTimeout(()=>checkLogin(),3000)}
  finally{loginCheck=null;$('pickCli').disabled=$('recheckLogin').disabled=false}
 })()
 return loginCheck
}
$('pickCli').onclick=()=>inspectDesk('choose')
$('recheckLogin').onclick=()=>inspectDesk('scan')
const inspectButton=el($('chatLogin').parentNode,'button','环境自检')
inspectButton.style.cssText='font-size:12px;padding:4px 8px'
$('head').style.flexWrap='wrap'
inspectButton.onclick=()=>{if(!work&&$('modal').hidden)inspectDesk('scan');else say('请先完成当前操作再自检')}
$('chatLogin').onclick=()=>checkLogin()
$('signIn').onclick=()=>checkLogin(true)
window.addEventListener('focus',()=>{if(!loginReady||Date.now()-checkedAt>10000)checkLogin()})
lockPanel()
if(embedded)window.parent.postMessage('director-ready','*')
checkLogin()
