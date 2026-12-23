// Run the actual ExtendScript command interpreter against an in-memory Premiere mock.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const code=fs.readFileSync('bridge/cep/bridge.jsx','utf8')
function trial(body){
 const id='a'.repeat(32),project='mock.prproj',key='b'.repeat(32)
 let files={'request.txt':[id,'timeline-write',Date.now(),key,project,'seq'].join('\n'),'root.txt':'work'}
 files[key+'.tsv']=['PROJECT\t'+project,'seq','10160640000 160x160','SNAP\t','NATIVE1','FULL\tV1',...body].join('\n')
 class File{
  constructor(path){this.fsName=path;this.name=path.split('/').pop();this.exists=true}
  open(){return true}close(){}remove(){return true}
  write(t){files[this.name]=t}read(){return files[this.name]}
 }
 class Folder{static userData={fsName:'mem'};exists=true}
 class Time{get ticks(){return Math.round(this.seconds*254016000000)}}
 let num=0
 function media(path,duration=0){return {name:path,getMediaPath:()=>path,nodeId:++num,isOffline:()=>false,duration,
  createSubClip:(name,a,b,hard,v,s)=>media(path,(b-a)/254016000000)}}
 function track(){
  let clips=[];clips.numItems=0
  return {clips,locked:false,isLocked(){return this.locked},setLocked(x){this.locked=!!x},
   overwriteClip(m,ticks){
    assert(!this.locked)
    const begin=ticks/254016000000
    clips.push({name:m.name,projectItem:m,nodeId:m.nodeId,start:{seconds:begin},end:{seconds:begin+m.duration},inPoint:{seconds:0}})
    clips.numItems=clips.length
   }}
 }
 let tracks=()=>Object.assign([track(),track(),track()],{numTracks:3})
 const seq={sequenceID:'seq',timebase:10160640000,videoTracks:tracks(),audioTracks:tracks(),frameSizeHorizontal:160,frameSizeVertical:160,getPlayerPosition:()=>({seconds:0})}
 const app={version:25,project:{path:project,activeSequence:seq,rootItem:{findItemsMatchingMediaPath:path=>[media(path)]}}}
 vm.runInNewContext(code+';aiCutTick()', {app,File,Folder,Time})
 return files[id+'.txt']
}
const v='V1\t0\t150\tclip.mp4\t0\tvideo'
const a='A1\t20\t50\tvoice.wav\t0\taudio'
let result=trial(['WITH_A1',v,a,'A1\t70\t100\tvoice.wav\t0\taudio'])
assert(!result.startsWith('ERROR'),result)
assert.match(result,/A1\t0\.8\t2\t/)
assert.match(result,/A1\t2\.8\t4\t/)
assert.match(result,/SPARSE1/)
assert(!trial([v]).startsWith('ERROR'))
assert.match(trial(['WITH_A1',v,a,a]),/^ERROR/)
assert.match(trial(['WITH_A1',v,'A1\t100\t151\tvoice.wav\t0\taudio']),/^ERROR/)
assert.match(trial(['V1\t10\t150\tclip.mp4\t0\tvideo']),/^ERROR/)
console.log('PASS CEP sparse A1, silent V1, rejection of overlap, excess, and V1 gap')
