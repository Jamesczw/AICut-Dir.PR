// Codex owns the full web sign-in flow. No URL, secret or identity is returned here.
let loginReady=false,loginCheck=null,checkedAt=0,loginTimer=0
function lockPanel(){
 loginReady=false
 $('accountGate').hidden=false
 for(const e of document.querySelectorAll('body>header,body>main,body>footer,#modal'))e.inert=true
}
function showAccount(info){
 const wasReady=loginReady,ok=info.ok===true
 const state=info.state,waiting=state==='pending'
 const btn=$('chatLogin')
 btn.textContent=ok?'ChatGPT 已登录':'重新检测登录'
 btn.style.color=ok?'var(--mint)':'#ffb888'
 btn.title='使用本机 Codex 的 ChatGPT 登录。点击重新检测。'
 $('chatHelp').hidden=true
 if(ok){
  loginReady=true;$('accountGate').hidden=true
  for(const e of document.querySelectorAll('body>header,body>main,body>footer,#modal'))e.inert=false
  if(!wasReady)setTimeout(()=>run(observe),0)
 }else{
  lockPanel()
  text('accountTitle',waiting?'等待浏览器授权':state==='missing'?'未找到本机 Codex':state==='error'?'暂时无法检测登录':'请先登录 ChatGPT')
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
  return showAccount(info)
 })().catch(()=>showAccount({ok:false,state:'error',message:'无法连到登录服务。请点击扩展上方的「重连」，再检测账号。'}))
 .finally(()=>{controls.forEach(e=>e.disabled=false);loginCheck=null})
 return loginCheck
}
$('chatLogin').onclick=$('recheckLogin').onclick=()=>checkLogin()
$('signIn').onclick=()=>checkLogin(true)
window.addEventListener('focus',()=>{if(!loginReady||Date.now()-checkedAt>10000)checkLogin()})
lockPanel()
if(embedded)window.parent.postMessage('director-ready','*')
checkLogin()
