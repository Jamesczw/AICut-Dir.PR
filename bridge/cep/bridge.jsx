function aiCutTick(){
 var dir=Folder.userData.fsName+"/AIcutDirector/", req=new File(dir+"request.txt"),id="";
 function write(n,s){var f=new File(dir+n);f.encoding="UTF-8";if(f.open("w")){f.write(s);f.close();}}
 function read(f){f.encoding="UTF-8";if(!f.open("r"))return "";var a=f.read();f.close();return a.replace(/^\uFEFF/,"");}
 var status="Premiere "+app.version+"  ·  本机已连接";
 try{
 if(!new Folder(dir).exists)new Folder(dir).create();
 var currentProject=app.project,live=currentProject&&currentProject.activeSequence;
 var valid=live&&currentProject.path&&new File(currentProject.path).exists;
 function clean(v){return String(v).replace(/[\t\r\n]/g," ");}
 write("active.tsv",valid?["AC2",currentProject.path,live.sequenceID,live.timebase,clean(live.name)].join("\t"):"NONE");
 if(valid)status=new File(currentProject.path).displayName+"  /  "+live.name+"  ·  "+Math.round(254016000000000/Number(live.timebase))/1000+" fps";
 else status="请保存工程，并打开目标序列";
 write("heartbeat.txt",app.version);
 if(!req.exists)return status;
 var args=read(req).split("\n");id=args[0];if(!/^[a-f0-9]{32}$/.test(id))return status;
 if(!req.remove())return status;
 if(Math.abs(new Date().getTime()-Number(args[2]))>90000)throw Error("expired");
 var root=read(new File(dir+"root.txt")).replace(/[\r\n]+$/,""),cmd=args[1],path=root+"\\Director.prproj",xml=root+"\\timeline.xml";
 if(!root||!new Folder(root).exists)throw Error("Invalid project");
 if(cmd=="create"){
 if(new File(path).exists)throw Error("Project already exists");
 if(!new File(xml).exists)throw Error("Missing XML");
 app.newProject(path);
 }
 var pr=app.project;
 var timelineMode=cmd!='create'&&cmd!='import';
 if(timelineMode){
 if(!valid||!/[.]prproj$/i.test(pr.path))throw Error('请保存工程并打开目标序列');
 if(args[4]&&(args[4]!=pr.path||args[5]!=String(live.sequenceID)))throw Error('当前工程或序列已切换，请重试');
 }else if(!pr||!pr.path||new File(pr.path).fsName.toLowerCase()!=new File(path).fsName.toLowerCase())throw Error("Open Director.prproj in Premiere first");
 function tracks(a,k){
 var text="";
 for(var i=0;i<a.numTracks;i++){var c=a[i].clips;for(var j=0;j<c.numItems;j++){var x=c[j];text+="\n"+[k+(i+1),x.start.seconds,x.end.seconds,clean(x.name),x.inPoint.seconds,x.projectItem&&x.projectItem.isOffline()?"offline":"online",x.projectItem?x.projectItem.getMediaPath():"",x.nodeId].join("\t");}}
 return text;
 }
 function snapshot(q){return tracks(q.videoTracks,"V")+tracks(q.audioTracks,"A");}
 if(cmd=='inventory'){
 var active=pr.activeSequence;
 if(!active||!active.videoTracks.numTracks||!active.videoTracks[0].clips.numItems)throw Error('请打开已剪辑的目标序列');
 var refs=[],countSeq=pr.sequences.numSequences;
 function keepItem(item){
  if(!item)throw Error('无法确认素材引用');
  if(item.type==ProjectItemType.BIN||item.type==ProjectItemType.ROOT){
   for(var ch=0;ch<item.children.numItems;ch++)keepItem(item.children[ch]);
   return;
  }
  var mediaPath=item.getMediaPath();
  if(mediaPath)refs.push(encodeURIComponent(mediaPath));
  if(item.hasProxy&&item.hasProxy()){
   var proxy=item.getProxyPath();if(!proxy)throw Error('代理引用不完整');refs.push(encodeURIComponent(proxy));
  }
 }
 for(var ri=0;ri<pr.rootItem.children.numItems;ri++)keepItem(pr.rootItem.children[ri]);
 function keepTracks(ts){
  for(var ti=0;ti<ts.numTracks;ti++){
   var cs=ts[ti].clips;
   for(var ci=0;ci<cs.numItems;ci++)keepItem(cs[ci].projectItem);
  }
 }
 for(var si=0;si<countSeq;si++){var sq=pr.sequences[si];keepTracks(sq.videoTracks);keepTracks(sq.audioTracks);}
 if(!refs.length||!countSeq)throw Error('无法核验工程引用');
 write(id+'.txt',['INVENTORY2',active.sequenceID,encodeURIComponent(active.name),countSeq,refs.length,encodeURIComponent(pr.path)].join('\t')+'\n'+refs.join('\n')+'\nEND');
 return status;
 }
 if(cmd=="create"||cmd=="import"){
 if(pr.sequences.numSequences>0)throw Error("Refusing non-empty project");
 if(!pr.importFiles([xml],true,pr.rootItem,false))throw Error("XML import failed");
 if(pr.sequences.numSequences>0)pr.openSequence(pr.sequences[0].sequenceID);
 pr.save();
 }
 if(cmd=='install'||cmd=='timeline-write'){
 var key=args[3],q=pr.activeSequence;
 if(!q||!/^[a-f0-9]{32}$/.test(key))throw Error('Invalid job');
 if(!args[4])throw Error('请更新本机服务');
 var jobFile=new File(root+'/jobs/'+key+'.tsv'),task=[];
 if(jobFile.readln){
  jobFile.encoding='UTF-8';
  if(!jobFile.open('r'))throw Error('无法读取任务文件');
  try{while(!jobFile.eof){
   var line=jobFile.readln().replace(/^\uFEFF/,'').replace(/\r$/,'');
   if(line.length)task.push(line);
  }}finally{jobFile.close();}
 }else task=read(jobFile).replace(/\r/g,'').split('\n');
 if(task.shift()!=='PROJECT\t'+pr.path)throw Error('目标工程已切换');
 if(String(q.sequenceID)!=task.shift()||task.shift()!=String(q.timebase)+' '+q.frameSizeHorizontal+'x'+q.frameSizeVertical)throw Error('序列已切换或帧率不符');
 var fps=254016000000/Number(q.timebase),before=task.shift();
 function guard(){
 if(!app.project.activeSequence||app.project.path!=args[4]||String(app.project.activeSequence.sequenceID)!=args[5]||before!=="SNAP\t"+encodeURIComponent(snapshot(q)))throw Error("工程或轨道已更改，请重试");
 }
 guard();
 if(task[0].indexOf('VARIANT1\t')===0){
  return (function(){
   var spec=task.shift().split('\t'),nw=+spec[1],nh=+spec[2],left=+spec[4],right=+spec[5],trim=left>0||right<+spec[6];
   var old={},child=null,count=0,i,j,k,p,looks={},warn=0,ow=+q.frameSizeHorizontal,oh=+q.frameSizeVertical;
   if(!(nw>0&&nh>0&&left>=0&&right>left))throw Error('版本参数无效');
   for(i=0;i<task.length;i++){p=task[i].split('\t');looks[p[0]]=p;}
   for(i=0;i<pr.sequences.numSequences;i++)old['s'+pr.sequences[i].sequenceID]=1;
   guard();q.clone();
   for(i=0;i<pr.sequences.numSequences;i++)if(!old['s'+pr.sequences[i].sequenceID]){child=pr.sequences[i];count++;}
   if(count!=1||!child||String(child.sequenceID)==String(q.sequenceID))throw Error('未识别唯一新序列，请检查工程');
   pr.openSequence(child.sequenceID);
   if(String(pr.activeSequence.sequenceID)!=String(child.sequenceID))throw Error('请检查新序列，未能激活');
   child.name=decodeURIComponent(spec[3]);
   if(nw!=ow||nh!=oh){
    var settings=child.getSettings();settings.videoFrameWidth=nw;settings.videoFrameHeight=nh;child.setSettings(settings);
    if(+child.frameSizeHorizontal!=nw||+child.frameSizeVertical!=nh)throw Error('已复制序列，画幅设置未生效，请检查新序列');
    warn++;
   }
   function clock(fr){var t=new Time();t.seconds=fr/fps;return t;}
   function adapt(c,layer,look){
    if(!look&&nw==ow&&nh==oh)return;
    var m=null;
    for(var l=0;l<c.components.numItems;l++){var obj=c.components[l];if(obj.matchName=='AE.ADBE Motion'||obj.displayName=='运动'||obj.displayName=='Motion'){m=obj;break;}}
    if(!m){warn++;return;}
    var pos=m.properties[0],scale=m.properties[1];
    if(scale.isTimeVarying()||pos.isTimeVarying()){warn++;return;}
    var factor=(layer?Math.min(nw/ow,nh/oh):Math.max(nw/ow,nh/oh))*(look?Number(look[1]):1);
    var xy=pos.getValue(),s=Number(scale.getValue()),dx=0,dy=0;
    if(look){dx=Math.max(-.5*(factor-1),Math.min(.5*(factor-1),(.5-Number(look[2]))*factor));dy=Math.max(-.5*(factor-1),Math.min(.5*(factor-1),(.5-Number(look[3]))*factor));}
    scale.setValue(s*factor,1);
    pos.setValue([.5+(xy[0]-.5)*factor*ow/nw+dx,.5+(xy[1]-.5)*factor*oh/nh+dy],1);
   }
   var sets=[child.videoTracks,child.audioTracks];
   for(k=0;k<2;k++)for(i=0;i<sets[k].numTracks;i++){
    var lane=sets[k][i],clips=lane.clips;
    if(!clips.numItems)continue;
    if(lane.isLocked()){warn++;continue;}
    var list=[];
    for(j=0;j<clips.numItems;j++)list.push(clips[j]);
    for(j=0;j<list.length;j++){
     var c=list[j];
     try{
      if(trim){
       var a=Math.round(c.start.seconds*fps),b=Math.round(c.end.seconds*fps);
       if(a>=right||b<=left){c.remove(0,0);continue;}
       if(b>right)c.end=clock(right);
       if(a<left)c.start=clock(left);
       if(left)c.move(clock(-left));
       if(Math.abs(c.start.seconds*fps-Math.max(a-left,0))>1)warn++;
      }
      if(!k)adapt(c,i,i?null:looks[j]);
     }catch(e){warn++;}
    }
   }
   write("active.tsv",["AC2",pr.path,child.sequenceID,child.timebase,clean(child.name)].join("\t"));
   write(id+'.txt',['VARIANT1',child.sequenceID,warn].join('\t'));return '已新建 '+child.name;
  })();
 }
 if(task[0].indexOf('RECOVER_AUDIO_ONLY\t')===0){
 var expectedAudio=task.shift().split('\t'),badLane=q.audioTracks[0];
 if(task.length||q.videoTracks[0].clips.numItems||!badLane||badLane.isLocked()||badLane.clips.numItems!=1)throw Error('轨道发生变化，未处理音频');
 var badClip=badLane.clips[0];
 if(badClip.nodeId!=expectedAudio[1]||badClip.start.seconds!=0||Math.round(badClip.end.seconds*fps)!=Number(expectedAudio[2])||badClip.projectItem.getMediaPath()!=expectedAudio[3]||!/^AC 1 /.test(badClip.name))throw Error('未识别到指定的误写片段');
 guard();badClip.remove(0,0);
 if(badLane.clips.numItems)throw Error('未能移除误写片段');
 }else if(task[0].indexOf('FX\t')===0){
 var argsFx=task[0].split('\t'),v=q.videoTracks[0],clipFx=null;
 if(v.isLocked())throw Error('V1 已锁定');
 for(var mFx=0;mFx<v.clips.numItems;mFx++){
 var partFx=v.clips[mFx];
 if(Math.round(partFx.start.seconds*fps)==Number(argsFx[1])&&Math.round(partFx.end.seconds*fps)==Number(argsFx[2]))clipFx=partFx;
 }
 if(!clipFx)throw Error('镜头剪点已变动');
 var mapped={},pendingFx=[];
 for(var ci=0;ci<clipFx.components.numItems;ci++){
 var comp=clipFx.components[ci];
 for(var pi=0;pi<comp.properties.numItems;pi++){
 var prop=comp.properties[pi],label=prop.displayName;
 if(/^(缩放|缩放比例|Scale)$/.test(label)&&!mapped.scale)mapped.scale=prop;
 if(/^(不透明度|Opacity)$/.test(label)&&!mapped.alpha)mapped.alpha=prop;
 if(/^(旋转|Rotation)$/.test(label)&&!mapped.angle)mapped.angle=prop;
 }}
 function keyPair(param,delta,fade){
 if(!param||!param.areKeyframesSupported())throw Error('NO_NATIVE');
 if(param.isTimeVarying&&param.isTimeVarying())throw Error('已有关键帧，保留原动画。请先检查对应参数');
 var start=clipFx.inPoint.seconds,duration=clipFx.end.seconds-clipFx.start.seconds;
 var p0=new Time(),p1=new Time();p0.seconds=start;p1.seconds=start+(fade?Math.min(.32,duration-1/fps):duration-1/fps);
 var val=param.getValueAtTime(p0);
 pendingFx.push([param,p0,p1,fade?0:val+Math.max(-delta,0),val+Math.max(delta,0)]);
 }
 if(Number(argsFx[3]))keyPair(mapped.scale,Number(argsFx[3])*10,false);
 if(Number(argsFx[4]))keyPair(mapped.alpha,0,true);
 if(Number(argsFx[5]))keyPair(mapped.angle,2,false);
 guard();
 for(var ki=0;ki<pendingFx.length;ki++){
 var pair=pendingFx[ki],paramFx=pair[0];paramFx.setTimeVarying(true);
 for(var zf=1;zf<=2;zf++){paramFx.addKey(pair[zf]);paramFx.setValueAtKey(pair[zf],pair[zf+2],true);
 if(Math.abs(paramFx.getValueAtTime(pair[zf])-pair[zf+2])>.1)throw Error('关键帧回读不符');}
 }
 }else{
 var dialogue=task[0]=='DIALOG1';
 if(dialogue){task.shift();if(task.length!=1||task[0].indexOf('A1\t')!==0)throw Error('单句任务无效');}
 var nativeEdit=task[0]=='NATIVE1';
 var patch=task[0]=='PATCH1'||task[0].indexOf('PATCH1\t')===0,ptr=patch?task[0].split('\t')[1]:null;
 var codeNode=ptr==='CODE1'?task[0].split('\t')[2]:null,codeHit=false;
 function checkPtr(){
 if(codeNode){
 var selected=q.getSelection();
 if(selected.length!==1||String(selected[0].nodeId)!==codeNode)throw Error('请重新单选需要更新的代码视频');
 }else if(ptr!=null&&Math.round(q.getPlayerPosition().seconds*fps)!=Number(ptr))throw Error('播放头位置已改变，请重新采用');
 }
 if(patch)checkPtr();
 var sourceMode=nativeEdit||patch||task[0]=='SOURCE';if(sourceMode)task.shift();
 var fullLane=task[0].indexOf('FULL\t')===0?task.shift().split('\t')[1]:'';
 if(fullLane&&fullLane!='A1'&&fullLane!='V1')throw Error('轨道不符');
 var dual=nativeEdit&&fullLane=='V1'&&task[0]=='WITH_A1';if(dual)task.shift();
 var ends={V1:0,A1:0};
 if(patch&&fullLane)throw Error('单镜禁止整轨覆盖');
 if(sourceMode&&!patch&&fullLane!='V1')throw Error('原片任务仅支持 V1');
 var jobs=[],paths=[],i,j,x,c,track,file,items,job;
 function matchClip(t,o){
 for(var z=0;z<t.clips.numItems;z++){
 var u=t.clips[z];
 if(Math.round(u.start.seconds*fps)==o.a&&Math.round(u.end.seconds*fps)==o.b&&u.projectItem.nodeId==o.media.nodeId)return true;
 }return false;
 }
 for(i=0;i<task.length;i++){
 var row=task[i].split('\t'),lane=row[0];
 if(!/^([AV][1-9][0-9]*|S)$/.test(lane))throw Error('轨道不符');
 file=new File(row[3]);if(!file.exists)throw Error('素材已移动');
 if(!nativeEdit&&!fullLane&&lane!='S'&&task.length==1&&Number(lane.substr(1))>1){
 var videoLane=lane.charAt(0)=='V',group=videoLane?q.videoTracks:q.audioTracks,idx=Number(lane.substr(1)),prior=group.numTracks;
 if(idx>prior){
 guard();if(patch)checkPtr();
 if(idx!=prior+1||!(Number(row[2])>Number(row[1])&&Number(row[1])>=0))throw Error('新增轨道参数无效');
 var nv=q.videoTracks.numTracks,na=q.audioTracks.numTracks;
 try{
 if(videoLane&&typeof q.insertVideoTrackAt=='function')q.insertVideoTrackAt(nv,1);
 else if(!videoLane&&typeof q.insertAudioTrackAt=='function')q.insertAudioTrackAt(na,1);
 else{
 app.enableQE();
 var activeQE=qe.project.getActiveSequence();
 if(!activeQE||activeQE.name!=q.name)throw Error('当前序列不匹配');
 if(videoLane)activeQE.addTracks(1,nv,0);
 else activeQE.addTracks(0,nv,1,1,na);
 }
 }catch(growError){throw Error('无法自动新增 '+lane+'，请在序列末尾手动添加后重试 · '+growError);}
 guard();
 if(q.videoTracks.numTracks!=nv+(videoLane?1:0)||q.audioTracks.numTracks!=na+(videoLane?0:1))throw Error('新增轨道回读不一致，请核对 '+lane);
 }
 }
 track=lane=='S'?null:(lane.charAt(0)=='A'?q.audioTracks:q.videoTracks)[Number(lane.substr(1))-1];
 if(nativeEdit){
 var expected=lane==='V1'?ends.V1:ends.A1,firstFrame=parseInt(row[1],10),lastFrame=parseInt(row[2],10);
 if(!(lane==='V1'||(dual&&lane==='A1'))||row.length!==6||String(firstFrame)!==row[1]||String(lastFrame)!==row[2]||(lane==='A1'&&track&&!track.clips.numItems?firstFrame<expected:firstFrame!==expected)||lastFrame<=firstFrame)throw Error('原片剪点不连续 '+lane+' #'+(i+1)+' 要求 '+ends[lane]+' 实际 '+row[1]+' 到 '+row[2]+' 字段 '+row.length+' 双轨 '+dual);
 if(lane=='A1'?!/^audio$/.test(row[5])||!/^\d+$/.test(row[4]):!/^(video|still)$/.test(row[5])||!/^\d+$/.test(row[4]))throw Error('原片轨道或入点无效');
 if(lane==='V1')ends.V1=lastFrame;else ends.A1=lastFrame;
 }else if((lane=='A1'&&!dialogue&&fullLane!='A1')||(fullLane&&lane!=fullLane))throw Error('轨道校验失败');
 if(lane!='S'&&(!track||track.isLocked()))throw Error('请检查或解锁 '+lane);
 if(dialogue){
 if(!/^\d+$/.test(row[1])||!/^\d+$/.test(row[2])||Number(row[1])>=Number(row[2])||! /\.wav$/i.test(row[3]))throw Error('单句参数无效');
 for(j=0;j<track.clips.numItems;j++){
 c=track.clips[j];var da=Math.round(c.start.seconds*fps),db=Math.round(c.end.seconds*fps);
 if(da<Number(row[2])&&db>Number(row[1])&&(da!=Number(row[1])||db!=Number(row[2])))throw Error('请先切分目标台词，已保留候选');
 }
 }
 if(codeNode){
 if(task.length!=1||!/^V\d+$/.test(lane))throw Error('仅允许更新单段视频');
 for(j=0;j<track.clips.numItems;j++){
 c=track.clips[j];var startCode=Math.round(c.start.seconds*fps),endCode=Math.round(c.end.seconds*fps);
 if(startCode>=Number(row[2])||endCode<=Number(row[1]))continue;
 if(codeHit||String(c.nodeId)!==codeNode||startCode!=Number(row[1])||endCode!=Number(row[2])||c.inPoint.seconds!=0||(c.getSpeed&&c.getSpeed()!=1)||(c.isSpeedReversed&&c.isSpeedReversed()))throw Error('选中片段剪点或速度已变化');
 codeHit=true;
 }
 if(!codeHit)throw Error('找不到原片段');
 }
 if(!codeNode&&track&&lane!='V1'&&lane.charAt(0)=='V')for(j=0;j<track.clips.numItems;j++){
 c=track.clips[j];if(Math.round(c.start.seconds*fps)<Number(row[2])&&Math.round(c.end.seconds*fps)>Number(row[1]))throw Error('花字目标位置已占用');
 }
 if(patch){
 if(!/^V[1-9][0-9]*$/.test(lane)||!/^\d+$/.test(row[1])||!/^\d+$/.test(row[2])||!/^\d+$/.test(row[6])||(lane=='V1'?(Number(row[6])<1||task.length!=1):row[6]!='0'))throw Error('单镜参数无效');
 if(lane=='V1')for(j=0;j<track.clips.numItems;j++){
 c=track.clips[j];var ca=Math.round(c.start.seconds*fps),cb=Math.round(c.end.seconds*fps);
 if(ca<Number(row[2])&&cb>Number(row[1])&&(ca!=Number(row[1])||cb!=Number(row[2])))throw Error('剪点与 V1 镜头不一致');
 }
 for(j=0;j<jobs.length;j++)if(jobs[j].lane==lane&&jobs[j].b>Number(row[1])&&jobs[j].a<Number(row[2]))throw Error('补充素材之间存在重叠');
 }
 if(sourceMode&&!nativeEdit&&(row.length!=(patch?7:6)||!/^\d+$/.test(row[4])||!/^(video|still)$/.test(row[5])||Number(row[2])<=Number(row[1])))throw Error('无效的原片剪点');
 jobs.push({ordinal:patch&&Number(row[6])?Number(row[6]):i+1,off:Number(row[4]),kind:row[5],lane:lane,t:track,a:Number(row[1]),b:Number(row[2]),file:file.fsName});
 items=pr.rootItem.findItemsMatchingMediaPath(file.fsName,1);
 if(!items||!items.length){
 var seenPath=false;for(var pi=0;pi<paths.length;pi++)if(paths[pi]==file.fsName)seenPath=true;
 if(!seenPath)paths.push(file.fsName);
 }
 }
 if(nativeEdit&&(!ends.V1||dual&&(!ends.A1||ends.A1>ends.V1||(q.audioTracks[0].clips.numItems&&ends.V1!=ends.A1))))throw Error('音画总时长不符');
 if(paths.length&&!pr.importFiles(paths,true,pr.rootItem,false))throw Error('导入失败');
 for(i=0;i<jobs.length;i++){
 job=jobs[i];items=pr.rootItem.findItemsMatchingMediaPath(job.file,1);
 if(!items||!items.length||items[0].isOffline())throw Error('找不到已导入素材 '+job.file);
 job.media=items[0];
 if(sourceMode&&(job.kind=='video'||job.kind=='audio')){
 // Premiere 25.2 uses (hardBoundaries, takeVideo, takeAudio).
 // Multiple project items can resolve to the same path after a failed import.
 for(var mi=0;mi<items.length;mi++){
 if(!items[mi].isOffline()&&!/^AC \d+ /.test(items[mi].name)){job.media=items[mi];break;}
 }
 var isAudio=job.kind=='audio';
 var startTicks=isAudio?job.off:job.off*Number(q.timebase);
 var stopTicks=startTicks+(job.b-job.a)*Number(q.timebase);
 if(/^AC \d+ /.test(job.media.name))throw Error('未找到主素材，请将原文件重新导入 '+job.file);
 var sub=job.media.createSubClip('AC '+job.ordinal+' '+job.media.name,String(startTicks),String(stopTicks),0,isAudio?0:1,isAudio?1:0);
 if(!sub||new File(sub.getMediaPath()).fsName.toLowerCase()!=job.file.toLowerCase())throw Error('无法引用原视频 '+job.file);
 job.media=sub;
 if((nativeEdit||patch)&&!isAudio&&sub.setScaleToFrameSize)sub.setScaleToFrameSize();
 }
 if(job.lane.charAt(0)=='A'){
 // Some 25.2 hosts throw inside getAudioChannelMapping on ordinary PCM.
 var map=null;
 try{map=job.media.getAudioChannelMapping();}catch(mappingError){}
 if(map&&map.audioClipsNumber>1)throw Error('音频会跨轨，请改用单声道文件');
 if(!map&&!(nativeEdit&&job.kind=="audio")){
 var pcm=new File(job.file);pcm.encoding='BINARY';
 if(!pcm.open('r'))throw Error('无法验证音频声道');
 var header=pcm.read(36);pcm.close();
 if(header.length!=36||header.slice(0,4)!='RIFF'||header.slice(8,16)!='WAVEfmt '||header.charCodeAt(20)!=1||header.charCodeAt(21)!=0||header.charCodeAt(23)!=0||!(header.charCodeAt(22)==1||header.charCodeAt(22)==2))throw Error('无法验证音轨，请使用单声道或立体声 PCM WAV');
 }
 }
 }
 var lockedByUs=[];
 function protect(at){
 if(!at.isLocked()){lockedByUs.push(at);at.setLocked(1);if(!at.isLocked())throw Error('无法保护非目标轨道');}
 }
 function releaseLocks(){
 for(var idx=lockedByUs.length-1;idx>=0;idx--)lockedByUs[idx].setLocked(0);
 lockedByUs=[];
 }
 try{
 if(dialogue){
 guard();
 for(var av=0;av<q.videoTracks.numTracks;av++)protect(q.videoTracks[av]);
 for(var ax=1;ax<q.audioTracks.numTracks;ax++)protect(q.audioTracks[ax]);
 }
 if(sourceMode||fullLane=='A1'){
 guard();
 for(var ai=0;ai<q.audioTracks.numTracks;ai++){
 if(fullLane=='A1'&&ai===0)continue;
 var at=q.audioTracks[ai];
 if(!at.isLocked()){
 lockedByUs.push(at);at.setLocked(1);
 if(!at.isLocked())throw Error('无法保护音轨 A'+(ai+1)+'，停止写入');
 }
 }
 }
 if(nativeEdit)for(var vi=1;vi<q.videoTracks.numTracks;vi++)protect(q.videoTracks[vi]);
 for(i=0;i<jobs.length;i++){
 job=jobs[i];
 if(i===0){guard();if(patch)checkPtr();}
 if(nativeEdit&&job.lane=='A1'&&jobs[i-1].lane=='V1'){
 releaseLocks();
 for(var va=0;va<q.videoTracks.numTracks;va++)protect(q.videoTracks[va]);
 for(var aa=1;aa<q.audioTracks.numTracks;aa++)protect(q.audioTracks[aa]);
 }

 if(job.lane=='S'){
 if(!q.createCaptionTrack(job.media,0))throw Error('无法建立字幕轨');
 }else{
 if(!matchClip(job.t,job)){
 var tm=new Time();tm.seconds=job.a/fps;
 if(sourceMode&&job.kind=='still'){
 var ip=job.media.getInPoint(),op=job.media.getOutPoint();
 try{
 job.media.setInPoint('0',1);job.media.setOutPoint(String((job.b-job.a)*Number(q.timebase)),1);
 job.t.overwriteClip(job.media,tm.ticks);
 }finally{job.media.setOutPoint(op.ticks,1);job.media.setInPoint(ip.ticks,1);}
 }else job.t.overwriteClip(job.media,tm.ticks);
 if(sourceMode&&!matchClip(job.t,job)){
 for(var ix=0;ix<job.t.clips.numItems;ix++){
 var tc=job.t.clips[ix];
 if(tc.projectItem.nodeId==job.media.nodeId&&Math.round(tc.start.seconds*fps)==job.a){var stop=new Time();stop.seconds=job.b/fps;tc.end=stop;break;}
 }
 }
 if(!matchClip(job.t,job))throw Error(job.lane+' 第 '+(i+1)+' 镜写入未通过 · '+job.a+'–'+job.b+' 帧 · '+job.file+'。已停止，请检查已写入片段');
 }
 }
 }
 }finally{
 releaseLocks();
 }
 if(fullLane&&jobs.length){
 if(dual){
 var videoTail=q.videoTracks[0].clips;
 for(var lv=videoTail.numItems-1;lv>=0;lv--)if(Math.round(videoTail[lv].start.seconds*fps)>=ends.V1)videoTail[lv].remove(0,0);
 }
 var tail=jobs[jobs.length-1],all=tail.t.clips;
 for(var left=all.numItems-1;left>=0;left--)if(Math.round(all[left].start.seconds*fps)>=tail.b)all[left].remove(0,0);
 }
 }
 }
 var seq=pr.activeSequence;
 if(!seq&&pr.sequences.numSequences){pr.openSequence(pr.sequences[0].sequenceID);seq=pr.activeSequence;}
 if(!seq)throw Error("No active sequence");
 if(cmd=="seek"&&Number(args[3])>=0&&Number(args[3])<=Number(seq.end)/254016000000)seq.setPlayerPosition(String(Math.round(Number(args[3])*254016000000)));
 var msg=app.version+"\t"+pr.path+"\t"+clean(seq.name)+"\t"+seq.getPlayerPosition().seconds+"\t"+seq.frameSizeHorizontal+"x"+seq.frameSizeVertical+"\t"+seq.sequenceID+"\t"+seq.audioTracks.numTracks+"\t"+seq.videoTracks.numTracks+"\t"+seq.timebase;
 if(timelineMode)msg+='\tTIMELINE2\t'+(seq.audioTracks.numTracks&&seq.audioTracks[0].isLocked()?'locked':'free')+'\t'+(seq.videoTracks.numTracks&&seq.videoTracks[0].isLocked()?'locked':'free')+'\tVONLY1\tPCM1';
 if(timelineMode){
 var doc='';try{if(pr.documentID)doc=clean(pr.documentID);}catch(docErr){}
 var blocked=[];
 for(var bl=0;bl<seq.videoTracks.numTracks;bl++)if(seq.videoTracks[bl].isLocked())blocked.push(bl+1);
 var ablocked=[];
 for(var ai2=0;ai2<seq.audioTracks.numTracks;ai2++)if(seq.audioTracks[ai2].isLocked())ablocked.push(ai2+1);
 msg+='\tNATIVE1\tDOC:'+doc+'\tCUT2\tSPARSE1\tGROW1\tPATCH1:'+blocked.join(',')+'\tDIALOG1\tALOCK:'+ablocked.join(',')+'\tVARIANT1\tCODE1';
 }
 msg+=snapshot(seq);
 write(id+".txt",msg);return status+" · "+seq.name;
 }catch(e){if(id)write(id+".txt","ERROR "+e);return String(e);}
}
