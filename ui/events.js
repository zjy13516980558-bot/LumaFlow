function remember(){
 const snap=copy(rootDoc());
 if(!S.undo.length||!eq(S.undo.at(-1),snap)){
  S.undo.push(snap);if(S.undo.length>65)S.undo.shift()
 }
 S.redo=[];head()
}
function adapt(){
 let {values:v,idle:b}=S.doc;
 v.core=v.gradient_stops[0][1];v.edge=v.gradient_stops.at(-1)[1];
 if(b.follow_profile)b.color=currentPalette()?.color||v.core;
 if(b.brightness)b.last_brightness=b.brightness;
 b.delay_seconds=Math.min(b.delay_seconds,b.period_seconds/2);
 for(let l of S.doc.layers)l.pixels=[...new Set(l.pixels)]
}
function dirty(){
 if(!isMono())adapt();S.dirty=true;S.err=false;S.edits++;
 $('#saveHint').textContent='正在保存…';clearTimeout(S.saveTimer);
 S.saveTimer=setTimeout(()=>flush().catch(explain),150);
 if(other()&&isMade()&&!S.demo)setDemo(true);
}
async function flush(){
 clearTimeout(S.saveTimer);
 if(S.inflight)await S.inflight;
 if(!S.dirty)return true;
 const saved=copy(rootDoc()),rev=S.edits,mono=isMono(),mapped=isMapped();
 const work=async()=>{
  try{
   const output=mapped?await mappedWrite(saved):mono?await rpc('mono',{op:'save',values:saved}):await rpc('save',{version:S.version,doc:saved});
   if(!mono&&!mapped)S.version=output.version;
   if(rev===S.edits){
    $('#saveHint').textContent=isSample()?'仅演示':'已保存';S.dirty=false;S.err=false;
    if(!mono)S.doc=output.scene;else S.mono=output;
    if(!mono&&!mapped&&status().capturing&&!screenLayer())await readStatus()
   }
  }catch(e){S.err=true;$('#saveHint').textContent='保存失败';throw e}
 };
 const pending=work();S.inflight=pending;
 try{await pending}finally{if(S.inflight===pending)S.inflight=null}
 if(S.dirty)return flush();return true
}
function alter(fn,full=true){
 remember();fn();dirty();if(full)render()
}
function restore(back){
 S.layerSource=null;
 const from=back?S.undo:S.redo,to=back?S.redo:S.undo;
 if(!from.length)return;
 to.push(copy(rootDoc()));
 if(isMono())S.mono=from.pop();else S.doc=from.pop();
 dirty();render();showToast(back?'已撤销':'已重做',false,1250)
}
function quick(k){
 const g=isMono(),v=g?S.mono:S.doc.values;
 let [owner,k1,def]=({key:[v,'touch_brightness',100],mouse:[v,'mouse_brightness',95],music:[v,'music_brightness',80],base:g?[v,'idle_brightness',10]:[S.doc.idle,'brightness',14]})[k];
 const isOn=owner[k1]&&(k!=='mouse'||v.mouse_clicks);
 const slot=(isMapped()?S.generic.id:S.device)+'.'+k;
 if(isOn){S.before[slot]=owner[k1];if(k!=='mouse')owner[k1]=0}
 else owner[k1]=owner[k1]||S.before[slot]||(k==='base'&&!g?S.doc.idle.last_brightness:def);
 if(k==='mouse')v.mouse_clicks=!isOn
}
function activateScene(i){
 const g=isMono(),v=g?S.mono:S.doc.values;
 const [brightness,touch_brightness,mouse_clicks,music_brightness,idle]=[[62,85,false,0,4],[100,100,true,0,8],[90,35,false,100,0],[20,52,false,0,2]][i];
 Object.assign(v,{brightness,touch_brightness,mouse_clicks,music_brightness});
 if(g)Object.assign(v,{idle_brightness:idle,extra_leds:'follow'});else v.ambient_brightness=brightness>30?65:15;
 if(mouse_clicks)v.mouse_brightness=95;
 if(music_brightness){
  Object.assign(v,{music_range:95,music_sensitivity:85,music_mode:'spectrum'});
  if(!g)S.doc.audio.style='native'
 }
}
function palette(n,floor=false){
 const p=S.boot.swatches[n];
 if(!floor){S.doc.values.gradient_stops=copy(p.stops);S.stop=0}
 if(floor||S.doc.idle.follow_profile)S.doc.idle.color=p.color;
 if(floor&&!S.doc.idle.brightness)S.doc.idle.brightness=S.doc.idle.last_brightness||14;
}
function adjustStop(remove){
 const stops=S.doc.values.gradient_stops;
 if(remove){if(stops.length>2){stops.splice(S.stop,1);S.stop=Math.max(0,S.stop-1)}return}
 if(stops.length>=8)return;
 let n=1;for(let i=1;i<stops.length;i++)if(stops[i][0]-stops[i-1][0]>stops[n][0]-stops[n-1][0])n=i;
 let q=stops[n],p=stops[n-1];
 if(q[0]-p[0]<=1){if(stops[0][0]>0){stops.unshift([0,stops[0][1]]);S.stop=0}else{stops.push([100,stops.at(-1)[1]]);S.stop=stops.length-1}return}
 const rgb=[1,3,5].map(i=>Math.round((parseInt(p[1].slice(i,i+2),16)+parseInt(q[1].slice(i,i+2),16))/2).toString(16).padStart(2,'0')).join('');
 stops.splice(n,0,[Math.round((p[0]+q[0])/2),'#'+rgb.toUpperCase()]);S.stop=n
}
function paintLED(k,erase){
 let a=currentLayer();
 if(a.mode==='paint'){
   if(erase)delete a.paint[k.id];else a.paint[k.id]=S.paintColor;
   if(a.zone!=='all'&&a.zone!=='custom'&&a.zone!== (k.strip?'ambient':'key'))a.zone='all';
   if(a.zone==='custom'&&!a.pixels.includes(k.id))a.pixels.push(k.id);
   Board.mask(Object.keys(a.paint).map(Number))
 }else{
   a.pixels=erase?a.pixels.filter(i=>i!==k.id):[...new Set([...a.pixels,k.id])];Board.mask(a.pixels)
 }
 a.on=true;if($('#pickedCount'))$('#pickedCount').textContent=a.pixels.length+' 颗已选'
}
function paintDone(){dirty();render()}
function zoneGroup(t){
 const a=currentLayer(),all=S.boot.lamps,old=a.pixels;
 const filter={'WASD':l=>[26,4,22,7].includes(l.usage),'方向键':l=>l.usage>=79&&l.usage<=82,'数字区':l=>l.usage>=83&&l.usage<=99,'功能键':l=>l.usage>=58&&l.usage<=69,'全部':()=>true,'清空':()=>false,'反选':l=>!old.includes(l.id)}[t];
 a.pixels=all.filter(filter).map(l=>l.id);a.on=true
}
function chooseEffect(id,a=currentLayer()){
 a.mode=id;a.on=true;
 if(!a.opacity)a.opacity=74;
 if(!a.amount)a.amount=76;
 const scheme={rainbow:'彩虹',flow:'彩虹',wave:'彩虹',wave2:'彩虹',swirl:'彩虹',rgb:'自定义',holiday:'双色',flame:'熔岩',lava:'熔岩',matrix:'森林',rain:'海洋',cloud:'云彩',aurora:'极光',river:'彩带',prism:'彩虹',heart:'玫瑰',rainbowTap:'彩虹',mood:'彩虹',solid:'单色',breathe:'单色',rush:'彩虹',twinkle:'月白',stars:'月白',vortex:'彩带',jitter:'飞溅',cycle:'彩虹',electric:'海洋',neon:'飞溅',fusion:'彩带'}[id];
 if(scheme)a.scheme=scheme;
 if(id==='rgb')a.colors=['#FF0000','#00FF00','#0000FF'];
 if(id==='holiday')a.colors=['#FF2142','#00DA77','#FFF1D6'];
 if(id==='image'||id==='screen'){a.speed=50;a.opacity=100;a.amount=86;a.blend='normal'}
 if(id==='paint'){a.opacity=100;a.amount=100;a.blend='normal'}
 if(id==='image'&&!a.media&&S.boot.assets.length)a.media=S.boot.assets[0].id;
 if(['bloom','keyRipple','reverseRipple','cross','press','respond','emission','rainbowTap','keyTrail'].includes(id))a.blend='lighten'
}
function gotoPage(p,reset=true){
 hidePop();if(['key','mouse'].includes(p)){S.input=p;p='interact'}
 S.page=p;S.query='';S.find='';S.editGradient=false;S.layerSource=null;
 if(p==='layers')S.group=modeGroup(currentLayer().mode);
 render(reset);requestAnimationFrame(()=>Board.fit())
}
async function openStrip(){
 const layers=S.doc.layers;
 let idx=layers.findIndex(a=>a.on&&a.zone==='ambient');
 if(idx!==-1){S.index=idx;gotoPage('layers');return}
 idx=layers.findIndex(a=>!a.on&&a.zone==='ambient');
 if(idx===-1)idx=layers.findIndex(a=>!a.on);
 if(idx===-1){
  if(!await modal({title:'三层都在使用中',description:'要把「'+layerTitle(S.index)+'」换成独立灯带吗？其他两层保持不变。',ok:'替换本层'}))return;
  idx=S.index
 }
 S.index=idx;
 alter(()=>{const a=currentLayer();if(a.zone!=='ambient')chooseEffect('flow',a);a.zone='ambient';a.on=true;if(!a.opacity)a.opacity=80},false);
 gotoPage('layers')
}
function setMaterial(id){
 const a=currentLayer();
 if(a.mode!==id)chooseEffect(id,a);
 a.on=true;if(!a.opacity)a.opacity=100;if(!a.amount)a.amount=86;
 S.layerSource=null;S.group='基础';S.query=''
}
function useMedia(id){
 alter(()=>{setMaterial('image');currentLayer().media=id})
}
async function profileOp(a,name){
 const g=isMono();
 if(a==='saveProfile'){
   const v=await modal({title:'存为方案',field:'',ok:'保存',description:g?'保存 G610 的当前灯光设置。':'保存配色、底光、键鼠响应、音乐设置和三个灯效层。'});
   if(!v)return;
   await flush();
   const exists=g?S.boot.monoList.includes(v):Object.hasOwn(S.boot.library,v);
   if(exists&&(g||!await modal({title:'替换同名方案？',description:'已存在「'+v+'」。确认后会覆盖原方案。',ok:'替换',warning:true}))){if(g)showToast('名称已存在，请换一个名称',true);return}
   if(g)S.boot.monoList=await rpc('mono',{op:'saveProfile',name:v});else S.boot.library=await rpc('profile',{op:exists?'overwrite':'save',name:v});
   S.lastProfile=v;showToast('已保存「'+v+'」')
 }else if(a==='loadProfile'){
   await flush();remember();
   if(g)S.mono=await rpc('mono',{op:'apply',name});
   else{const x=await rpc('profile',{op:'apply',name});S.doc=x.scene;S.version=x.version}
   S.lastProfile=name;S.stop=0;showToast('已应用「'+name+'」');gotoPage('overview');return
 }else if(a==='rename'){
   const other=await modal({title:'重命名方案',field:name,ok:'完成'});if(!other||name===other)return;
   S.boot.library=await rpc('profile',{op:'rename',name,other});showToast('已重命名')
 }else{
   if(!await modal({title:'删除方案？',description:'将从本软件删除「'+name+'」，当前灯光和耀感的原始方案会保留。',ok:'删除',warning:true}))return;
   if(g)S.boot.monoList=await rpc('mono',{op:'delete',name});else S.boot.library=await rpc('profile',{op:'delete',name});
   showToast('已删除方案')
 }
 render()
}
async function deviceOp(op){
 if(S.busy||status().busy)return;
 await flush();
 S.busy=true;nav();head();
 try{
   if(isMono()){
     await rpc('mono',{op:status().mono.running?'stop':'start'});await readStatus(true);
     setDemo(!!status().mono.running);return
   }
   const result=await rpc('output',{op});
   S.boot.settings=result.status;
   S.demo=!phase();S.seq='';showToast(result.message,false,3400);
 }finally{
   S.busy=false;await readStatus(true);render()
 }
}
async function primary(){
 if(isMono())return deviceOp('mono');
 if(other()){
   const gamer=oldGame(),name=previousName();
   const yes=await modal({title:previous()?'切换到新版灯光控制？':'切换到本软件？',description:gamer?name+'正在使用游戏模式。选择「保持游戏模式」后，请确认 Windows 的 MADE90-Game.exe 授权。取消时原灯效会继续。':'将由新版接管键盘，保留'+name+'的配置和开机设置。',ok:gamer?'保持游戏模式':'切换',extra:gamer?'普通权限':false});
   if(yes)await deviceOp(yes==='extra'||!gamer?'take':'takeGame');
   return
 }
 if(handed())return deviceOp('start');
 if(owned())return deviceOp('stop');
 return deviceOp('start')
}
async function gameMode(){
 if(other()){
   const active=oldGame();
   if(await modal({title:active?'切换到普通权限？':'切换并开启游戏模式？',description:active?'将停止'+previousName()+'的管理员后台，改用新版的普通权限后台。':'将交接灯控。Windows 会请求一次 MADE90-Game.exe 授权。',ok:'切换'}))
     await deviceOp(active?'take':'takeGame');
 }else if(gameOn())await deviceOp('off');
 else if(handed())showToast('请先从 Hive 切回本软件',true);
 else await deviceOp('on')
}
async function handoff(openOnly=false){
 if(!openOnly&&handed())return deviceOp('start');
 if(other()){if(!await modal({title:'当前由'+previousName()+'控制',description:'请先将灯效切换到本软件，再使用官方交接功能。',ok:'开始切换'}))return;await primary();if(other())return}
 if(!openOnly&&!await modal({title:'把灯光控制交给 Hive？',description:'本软件会暂停键鼠联动、音乐分析与屏幕取色，释放键盘并打开官方驱动。用完后点「切回本软件」。'+(gameOn()?'游戏模式的授权会保留。':''),ok:'交给 Hive'}))return;
 await deviceOp('handoff')
}
async function startCapture(){
 if(!await modal({title:'开启屏幕取色？',description:'将读取主屏的低分辨率颜色并实时映射到键盘，可能包含其他应用的颜色。色块只保存在本机内存，不保存截图，不上传。关闭面板后停止。',ok:'允许本次取色'}))return;
 alter(()=>setMaterial('screen'));
 await flush();S.boot.settings=await rpc('capture',{on:true});render();showToast('已开启本次屏幕取色')
}
function showDeviceMenu(){
 const items=[...connectedNative(),{id:'generic',name:'所有键盘',summary:'自动识别 · 配列演示'}];
 pop($('#deviceMenu .deviceBtn'),items.map(({id,name,summary})=>
   '<button class="menuOpt"'+data('switchDevice',id)+'>'+ic('board',21)+
   '<span><strong>'+esc(name)+'</strong><small>'+esc(summary)+'</small></span>'+
   (id===S.device?ic('check',16):'')+'</button>').join(''))
}
async function switchDevice(t){
 if(S.busy)return;
 await flush();if(!await leaveMapped())return;
 S.device=t;S.undo=[];S.redo=[];S.lastProfile=null;S.seq='';S.demo=!phase();S.nextInput=null;S.previewUntil=0;
 S.stop=0;S.autoKey=performance.now()+1250;
 gotoPage(t==='generic'?'generic':'overview');
 if(t==='generic'){await refreshGeneric();return}
 setBoard()
}
async function act(btn,e){
 const {do:a,n,key}=btn.dataset,idx=Number(n);
 if(btn.disabled||S.dialog||S.busy&&!['min','max'].includes(a))return;
 if(a!=='device')hidePop();
 if(['min','max','close'].includes(a)){
   if(a==='close'){
     if(S.busy)return showToast('请先等待切换完成');
     if(isMapped()&&!await abandonDraft())return;
     try{await flush()}catch(e){if(!await modal({title:'仍有未保存的设置',description:'关闭窗口将丢失尚未保存的修改。',ok:'仍然关闭',warning:true}))return}
   }
   return rpc('window',{op:{min:'minimize',max:'maximize',close:'close'}[a]})
 }
 if(a==='nav'){
   if(n==='generic')return switchDevice(n);
   if(isMapped()&&S.page==='alignment'&&n!=='alignment'&&!await abandonDraft())return;
   gotoPage(n);return
 }
 if(a==='mappedPower')return mappedPower();
 if(a==='tryLayout'||a==='tryMore')return mappedOpen('demo:'+(a==='tryMore'?S.generic.sample||'iso100':n));
 if(a==='copyPreset')return copyPreset();
 if(isMapped()&&['lampStep','identify','mapNext','listen','assignKey','resetLamp','resetCalibration','discardCalibration','saveCalibration'].includes(a))return calibrationAction(a,n);
 if(a==='device'){
   if(!$('#popup').hidden)return hidePop();
   showDeviceMenu();return readStatus(true)
 }
 if(a==='switchDevice')return switchDevice(n);
 if(a==='refresh'){await readStatus(true);render();showToast('已重新检测键盘');return}
 if(a==='power')return primary();
 if(a==='game')return gameMode();
 if(a==='hive'||a==='openHive')return handoff(a==='openHive');
 if(a==='startup'){
    const t=S.device,v=S.boot.startup[t].state!=='on';
    S.boot.startup[t]=await rpc('startup',{device:t,on:v});body();return
 }
 if(a==='theme'){S.theme=key;savePrefs();applyAppearance();body();return}
 if(a==='keycap'){
   S.keycap=S.keycap==='dark'?'light':'dark';savePrefs();setBoard();body();return
 }
 if(a==='credits')return modal({title:'光序 · LumaFlow 0.3.0',description:'基于 Yaolo86 的 Yaogan Lighting Studio 2.0.0 和本机灯效扩展开发，采用 GPL-3.0 许可。\\n\\n灯效由本软件实时生成。官方 AI、游戏事件和板载功能通过本机 MelGeek Hive 操作。\\n\\n安装目录包含许可证、第三方库说明和本地控制接口文档。'.replaceAll('\\n','\n'),ok:'知道了'});
 if(a==='testKey')return sample({key:mapKey()});
 if(a==='testMouse')return sample({button:value(vp('mouse_buttons'))==='right'?'right':'left'});
 if(a==='testBeat')return sample({beat:true});
 if(a==='previewTab'){
   if(key==='live'&&!(isMapped()?mapLive():isMono()?status().mono.running:status().owner!=='off'&&!handed()))return showToast('请先启动灯效，或在试播模式下预览');
   setDemo(key==='demo');return
 }
 if(a==='undo'||a==='redo')return restore(a==='undo');
 if(a==='toggle')return alter(()=>assign(rootDoc(),n,!value(n)));
 if(a==='quick')return alter(()=>quick(n));
 if(a==='seg')return alter(()=>assign(rootDoc(),n,key));
 if(a==='scene'){alter(()=>activateScene(idx));showToast(['专注场景已应用','已应用键鼠联动，权限保持不变','已启用音乐律动','已调低夜间亮度'][idx]);return}
 if(a==='palette'||a==='floorPalette'){
   alter(()=>palette(idx,a==='floorPalette'));
   if((!a.startsWith('floor')||S.doc.idle.follow_profile)&&S.demo)sample({key:10});
   return
 }
 if(a==='idleMode')return alter(()=>chooseFloor(key));
 if(a==='resetFloor')return alter(()=>{S.doc.idle=copy(S.boot.default.idle);S.doc.idle.follow_profile=false});
 if(a==='channel'){S.input=key;S.autoKey=performance.now()+650;S.previewUntil=0;S.nextInput=null;head();body();return}
 if(a==='motion'){
   const which=mouseTab()?'mouse':'key';
   if(motionID(which)!==n)alter(()=>applyMotion(which,n));
   await flush();
   if(S.page==='interact'&&S.input===which&&motionID(which)===n)sample(which==='mouse'?{button:value(vp('mouse_buttons'))==='right'?'right':'left'}:{key:10});
   return
 }
 if(a==='jumpLayer'){S.index=idx;gotoPage('layers');return}
 if(a==='editGradient'||a==='toGradient'){
   if(a==='toGradient'){S.page='overview';S.editGradient=true}else S.editGradient=!S.editGradient;
   render(true);return
 }
 if(a==='addStop'||a==='deleteStop')return alter(()=>adjustStop(a==='deleteStop'));
 if(a==='selectStop'){S.stop=idx;body();return}
 if(a==='layer'){S.layerSource=null;S.index=idx;S.group=modeGroup(currentLayer().mode);S.query='';head();body();return}
 if(a==='layerOn'){S.layerSource=null;alter(()=>{const layer=S.doc.layers[idx];layer.on=!layer.on});return}
 if(a==='moveLayer'){
   S.layerSource=null;alter(()=>{const j=idx+S.index,ls=S.doc.layers;[ls[S.index],ls[j]]=[ls[j],ls[S.index]];S.index=j});return
 }
 if(a==='resetLayer'){S.layerSource=null;alter(()=>{S.doc.layers[S.index]=copy(S.boot.default.layers[S.index]);S.group=modeGroup(currentLayer().mode);S.query=''});return}
 if(a==='filter'){S.group=n;S.query='';$('#fxSearch').value='';html('#catalogList',catalogList());return}
 if(a==='source'){
   const current=isAsset(currentLayer())?currentLayer().mode:'effects';
   S.layerSource=key===current?null:key;
   S.group=current==='effects'?modeGroup(currentLayer().mode):'基础';
   S.query='';body();head();return
 }
 if(a==='effect'){
   if(['screen','image'].includes(n)){
     S.layerSource=currentLayer().mode===n?null:n;head();body();return
   }
   alter(()=>{S.layerSource=null;chooseEffect(n);S.group=modeGroup(n);S.query=''});

   if(modeGroup(n)==='指尖'&&S.demo)sample({key:10});
   return
 }
 if(a==='openStrip')return openStrip();
 if(a==='scrollTop'){$('#flow').scrollTo({top:0,behavior:'smooth'});return}
 if(a==='zoneGroup')return alter(()=>zoneGroup(n));
 if(a==='brush'){S.paintColor=n;body();return}
 if(a==='flood'||a==='clearPaint'){
   alter(()=>{let z=currentLayer();z.on=true;
   if(a==='clearPaint')z.paint={};else S.boot.lamps.filter(l=>z.zone==='all'||z.zone===l.zone||(z.zone==='custom'&&z.pixels.includes(l.id))).forEach(l=>z.paint[l.id]=S.paintColor)});
   return
 }
 if(a==='hiveMusic'){
    alter(()=>{Object.assign(S.doc.audio,copy(S.boot.hivePrefs.music));Object.assign(S.doc.values,S.boot.hivePrefs.values)});showToast('已套用 Hive 音乐参数');return
 }
 if(a==='moviePrefs'){
   alter(()=>{const m=S.boot.hivePrefs.movie;currentLayer().amount=m.brightness;S.doc.screen.smooth=100-m.speed});
   showToast('已套用亮度和过渡速度');return
 }
 if(a==='assignTint'&&status().capturing)return alter(()=>setMaterial('screen'));
 if(a==='capture')return startCapture();
 if(a==='stopCapture'){S.boot.settings=await rpc('capture',{on:false});render();return}
 if(a==='addMedia'){
   if(S.picking)return;S.picking=true;try{
   const out=await rpc('media',{op:'choose'});if(!out)return;
   S.boot.assets=out.assets;await useMedia(out.selected.id);
   if(out.selected.cut)showToast('动图过长，仅导入前 '+out.selected.frames+' 帧',true)
   }finally{S.picking=false}return
 }
 if(a==='mediaUse')return useMedia(n);
 if(a==='discardMedia'){
   if(await modal({title:'从素材库移除？',description:'只删除本软件按灯珠分辨率保存的色块，原文件会保留。',ok:'移除',warning:true})){
    await flush();S.boot.assets=await rpc('media',{op:'remove',id:n});body()
   }return
 }
 if(['loadProfile','rename','deleteProfile','saveProfile'].includes(a))return profileOp(a,n);
 if(a==='reload'){
   if(S.dirty&&!await modal({title:'从磁盘重新载入？',description:'将放弃当前未保存的修改。',ok:'重新载入'}))return;
   clearTimeout(S.saveTimer);if(S.inflight)await S.inflight.catch(()=>{});
   const x=await rpc('reload');S.boot.library=await rpc('profile',{op:'list'});S.boot.assets=await rpc('media',{op:'list'});S.doc=x.scene;S.version=x.version;S.err=false;S.dirty=false;S.undo=[];S.redo=[];$('#saveHint').textContent='已载入';render();return
 }
 if(a==='defaults'){
   if(await modal({title:'恢复初始灯效？',description:'当前灯效将切回樱花粉呼吸和键鼠水波，可随时撤销。',ok:'恢复'}))alter(()=>{S.doc=copy(S.boot.default)});return
 }
 if(a==='import'){
   const bundle=await rpc('import');if(!bundle)return;
   S.boot.assets=bundle.assets;alter(()=>{S.doc=bundle.doc});gotoPage('overview');showToast('方案已载入，可存为新的个人方案');return
 }
 if(a==='export'){await flush();const name=await rpc('export');if(name)showToast('已导出 '+name);return}
 if(a==='genericRefresh')return refreshGeneric();
 const gr=S.generic;
 if(a==='genericPick')return mappedOpen(n);
 if(a==='genericStart'||a==='genericStop'){
  const start=a==='genericStart',id=start?gr.id:gr.active.id;
  if(start&&id.startsWith('via:')&&!await modal({title:'使用 VIA 临时灯光？',description:'请确认设备使用 VIA 12 或 13 的标准 RGB Matrix 或 RGBLight 通道，已开启背光，且其他 VIA 客户端已关闭。正常停止时会尝试恢复原灯效。',ok:'开启'}))return;
  const values=start?{...gr.values}:undefined;
  if(values&&id.startsWith('via:'))delete values.speed;
  await rpc('universal',{op:start?'start':'stop',id,values});gr.active=await rpc('universal',{op:'status'});body();return
 }
}
function editField(el,end){
 const {field:p,type:kind,unit}=el.dataset;if(!p)return;
 let v=el.value;
 const range=el.type==='range',hex=el.classList.contains('hex'),color=el.type==='color';
 if(hex||color){
   v=(v.startsWith('#')?v:'#'+v).toUpperCase();const valid=/^#[A-F0-9]{6}$/.test(v);
   el.classList.toggle('error',!valid);
   if(!valid){if(end)showToast('色值需要 6 个十六进制字符',true);return}
   el.closest('.colorfield')?.querySelectorAll('input').forEach(k=>{if(k!==el){k.value=v;k.classList.remove('error')}})
 }
 if(range){
  v=+v;el.style.setProperty('--pos',(100*(v-Number(el.min))/Math.max(.0001,el.max-el.min))+'%');
  $$('[data-out]').filter(k=>k.dataset.out===p).forEach(o=>o.textContent=styleNum(v)+(unit||''))
 }
 if(kind==='layout'){if(end)mappedField(p,v).catch(explain);return}
 if(kind==='generic'){S.generic.values[p]=v;return}
 if(kind==='brush'){S.paintColor=v;return}
 if(kind==='music'){
  if(!end)return;
  alter(()=>{const custom=v.startsWith('fx_');if(!isMono())S.doc.audio.style=custom?v.slice(3):'native';
     if(!custom)assign(rootDoc(),vp('music_mode'),v);
     if(!value(vp('music_brightness')))assign(rootDoc(),vp('music_brightness'),80)});return
 }
 if(value(p)!==v){
   if(!S.editing.has(el)){remember();S.editing.add(el)}
   assign(rootDoc(),p,v);dirty()
 }
 if(p.startsWith('values.gradient_stops')){
   const bar=$('.gradientBar');if(bar){bar.style.background=stopsCSS(S.doc.values.gradient_stops);const btn=bar.querySelector('.markActive');if(btn){let pair=S.doc.values.gradient_stops[S.stop];btn.style.left=pair[0]+'%';btn.style.background=pair[1]}}
 }
 if(end){
   S.editing.delete(el);
   if(!range||['idle.brightness','idle.period_seconds','values.music_brightness','values.touch_brightness','values.mouse_brightness','music_brightness','touch_brightness','mouse_brightness'].includes(p))body();
   else if(p.startsWith('values.gradient_stops'))body();
 }
}
function bind(){
 document.addEventListener('click',e=>{let b=e.target.closest('[data-do]');if(b&&!b.disabled)act(b,e).catch(explain)});
 document.addEventListener('pointerdown',e=>{if(!e.target.closest('#popup,#deviceMenu'))hidePop()});
 document.addEventListener('input',e=>{
   if(e.target.id==='fxSearch'){S.query=e.target.value;html('#catalogList',catalogList());return}
   if(e.target.id==='libSearch'){const el=e.target;S.find=el.value;let v=document.createElement('div');v.innerHTML=library();$('#libraryGrid').innerHTML=v.querySelector('#libraryGrid').innerHTML;return}
   editField(e.target,false)
 });
 document.addEventListener('change',e=>editField(e.target,true));
 document.addEventListener('keydown',e=>{
  if(captureBinding(e))return;
  if(e.key==='Escape'){if(S.dialog)S.dialog(false);hidePop();return}
  if(S.dialog){if(e.key==='Tab'){let fields=$$('.dialog button,.dialog input'),first=fields[0],last=fields.at(-1);if(e.shiftKey&&e.target===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&e.target===last){e.preventDefault();first.focus()}}return}
  if(e.target.matches('input:not([type="range"]),textarea,select'))return;
  if(e.ctrlKey&&['z','y','s'].includes(e.key.toLowerCase())&&!S.busy&&S.device!=='generic'){
    e.preventDefault();if(e.key.toLowerCase()==='s'){if(isMapped()){if(S.page==='alignment')calibrationAction('saveCalibration').catch(explain);else flush().catch(explain)}else profileOp('saveProfile').catch(explain)}else restore(e.key.toLowerCase()==='z'&&!e.shiftKey)
  }
 });
 $('.title').ondblclick=()=>rpc('window',{op:'maximize'}).catch(explain);
 for(const edge of ['left','right','top','top-left','top-right','bottom','bottom-left','bottom-right']){
   let el=document.createElement('div');el.className='resize';el.dataset.edge=edge;el.onmousedown=e=>{if(e.button===0&&!S.dialog)rpc('window',{op:edge}).catch(explain)};document.body.append(el)
 }
 window.onblur=()=>{hidePop();if(isMapped()&&S.generic.waiting){S.generic.waiting=false;body()}};window.addEventListener('resize',hidePop);
}
