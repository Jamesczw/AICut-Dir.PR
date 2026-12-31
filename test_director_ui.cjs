// No network or Premiere: exercise directorPanel with a tiny CEP DOM.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
let all=[],map={},io=[],timer=[],work=false,choice=0
class Element{
 constructor(tag,text){Object.assign(this,{tag,textContent:text,style:{},dataset:{},value:'',isConnected:true,options:[]});all.push(this)}
 set id(v){map[v]=this}
 setAttribute(){}
 insertBefore(child,anchor){assert(child instanceof Element && anchor instanceof Element);return child}
 scrollIntoView(){}
 addEventListener(){}
 querySelectorAll(){return []}
}
const el=(p,t,a)=>{let e=new Element(t,a);if(t==='option')p.options.push(e);return e}
for(const id of ['bar','modal','body'])new Element('div').id=id
map.modal.hidden=true
const ctx={console,scope:'one',el,$:id=>map[id],work:false,loginReady:true,studioResolve:null,astraAllowed:true,
 sessionStorage:{getItem(){},setItem(){}},s:{directorMode:'first',project:'test'},effortUI(){},fpsLabel:()=>25,
 cutTimecode:x=>String(x),cutFrames:Number,levels:{low:'轻度'},strength:()=>'low',studioFlush:async()=>{},
 run:async f=>{if(ctx.work)return;ctx.work=true;try{await f()}finally{ctx.work=false}},
 openBox:()=>{map.modal.hidden=false;return map.body},close:()=>{map.modal.hidden=true;ctx.studioResolve?.(false)},
 setTimeout:f=>timer.push(f),clearTimeout(){},setInterval(){},clearInterval(){},document:{querySelector:()=>({})},say(){},load:async()=>{},
 creation:async(op,x)=>{
  io.push([op,x])
  if(op==='directorHistory')return {tasks:io.find(([op])=>op==='directorStart')?[{key:'task',state:'ready'}]:[]}
  if(op==='directorProposal')return {estimate:100,token:'proposal'+(++choice),sig:'sig',label:'PR',video:0,audio:0}
  if(op==='directorStart')return {key:'task'}
  if(op==='directorGet')return {native:true,state:'ready',key:'task',adaptive:true,issues:['缺镜'],hold:'核听'}
  if(op==='directorApply')return {message:'ok'}
  throw Error(op)
 }}
vm.createContext(ctx)
for(const f of ['creative.js','director_ui.js']){
 let code=fs.readFileSync('bridge/'+f,'utf8')
 if(f==='creative.js')code=code.slice(0,code.indexOf('function creation('))
 vm.runInContext(code,ctx)
}
const tick=()=>new Promise(resolve=>setImmediate(resolve))
const find=t=>all.findLast(e=>e.textContent===t)
async function main(){
 ctx.directorPanel(new Element('div'),{shots:[{id:'S01',dur:2}],sourceFolder:'media'},()=>new Element('button'))
 await tick()
 assert(all.some(e=>e.dataset.ac==='brand'))
 assert(all.some(e=>e.dataset.ac==='reference'))
 assert(all.some(e=>String(e.textContent).startsWith('视觉建议')))
 let pending=map.directorProposal.onclick()
 await tick()
 assert(!map.modal.hidden)
 assert(!io.some(([op])=>op==='directorStart'))
 ctx.close();await pending
 assert(!io.some(([op])=>op==='directorStart'))
 pending=map.directorProposal.onclick()
 await tick()
 let input=all.findLast(e=>e.tag==='textarea')
 input.value='中段改为纯音乐';input.oninput()
 assert(find('确认开始剪辑').disabled)
 find('重新调整方案').onclick()
 await tick()
 assert.equal(io.at(-1)[1].revision,'中段改为纯音乐')
 assert(!find('确认开始剪辑').disabled)
 find('确认开始剪辑').onclick()
 await pending
 while(timer.length)await timer.shift()()
 await tick()
 const starts=io.filter(([op])=>op==='directorStart')
 assert.equal(starts.length,1)
 assert.equal(starts[0][1].proposal,'proposal3')
 assert.equal(starts[0][1].confirmed,true)
 assert.equal(io.filter(([op])=>op==='directorApply').length,1)
 console.log('PASS close, revise, confirm latest, apply once despite gaps')
}
main().catch(e=>{console.error(e);process.exitCode=1})
