const S={device:'made90',page:'overview',boot:null,mono:null,doc:null,
 version:'',index:0,stop:0,input:'key',editGradient:false,paintColor:'#FF6DAA',theme:'light',keycap:'dark',query:'',find:'',busy:false,err:false,dirty:false,edits:0,
 generic:{devices:[],id:'',active:null},dialog:null,groups:{},names:{},editing:new WeakSet(),
 undo:[],redo:[],before:{},demo:false,seq:'',nextInput:null,previewUntil:0,reading:false,sampler:0,autoKey:0,lastPreview:0};
const grDeviceChanged=(a,b)=>!!(a.hardware&&b.hardware&&a.hardware!==b.hardware);
const systemDark=matchMedia('(prefers-color-scheme:dark)');
function savePrefs(){rpc('prefs',{theme:S.theme,keycap:S.keycap}).catch(explain)}
function applyAppearance(){
 document.body.classList.toggle('night',S.theme==='dark'||(S.theme==='auto'&&systemDark.matches))
}
function setDemo(value){S.demo=value;S.seq='';S.previewUntil=0;S.nextInput=null;head()}
function sample(pkt){
 if(isMapped()&&pkt.key)pkt.key=mapKey(pkt.key);
 let v=isMono()?S.mono:S.doc.values;
 if(pkt.key&&!v.touch_brightness)showToast('键盘响应已关闭，开启后可试播');
 if(pkt.button&&(!v.mouse_clicks||!v.mouse_brightness))showToast('鼠标联动已关，开启后可试播');
 if(pkt.beat&&!v.music_brightness&&!(!isMono()&&S.doc.layers.some(a=>a.on&&modeGroup(a.mode)==='律动')))showToast('音乐律动亮度为 0，开启后可试播');
 S.nextInput=pkt;S.previewUntil=performance.now()+(pkt.beat?3500:2450);S.seq='';S.autoKey=performance.now()+2600;
 if(!S.demo){html('#stageFoot','仅在屏幕上试播 · 稍后恢复实时同步')}
}
async function animate(){
 const start=performance.now();
 let delay=64;
 try{
   if(!document.hidden&&!$('#studio').hidden&&!S.busy){
     const viewID=S.device+':'+(S.generic.id||'');
     const temporary=S.previewUntil>start;
     if(!temporary&&S.previewUntil){S.previewUntil=0;S.seq='';head()}
     if(S.demo||temporary){
       let packet=S.nextInput||{};
       if(S.nextInput)S.nextInput=null;
       const v=isMono()?S.mono:S.doc.values;
       const reacts=!isMono()&&S.doc.layers.some(a=>a.on&&modeGroup(a.mode)==='指尖');
       if(!temporary&&start>S.autoKey&&(reacts||v.touch_brightness)&&!paintMode()&&!mouseTab()&&['overview','interact','layers'].includes(S.page)){
         const demoKeys=[10,26,14,22,11,7];packet.key=demoKeys[S.sampler++%demoKeys.length];S.autoKey=start+3050
       }
       if(!temporary&&start>S.autoKey&&mouseTab()&&v.mouse_clicks&&v.mouse_brightness){
         packet.button=v.mouse_buttons==='right'?'right':'left';S.autoKey=start+2900
       }
       const music=!!v.music_brightness||(!isMono()&&S.doc.layers.some(x=>x.on&&modeGroup(x.mode)==='律动'));
       if(isMapped()&&packet.key)packet.key=mapKey(packet.key);
       const b=isMapped()?await mapRpc('preview',{...packet,music}):await rpc('preview',{...packet,mono:isMono(),music});
       if(viewID===S.device+':'+(S.generic.id||''))Board.set(b);delay=55
     }else{
       const result=isMapped()?await mapRpc('frame',{after:S.seq}):await rpc('frame',{mono:isMono(),after:S.seq});
       if(result&&result.state==='live'&&viewID===S.device+':'+(S.generic.id||'')){
         if(result.rgb||result.levels)Board.set(result.rgb||result.levels);
         S.seq=result.seq;delay=56
       }else{delay=350;S.seq=''}
     }
   }else delay=440
 }catch(err){delay=660;if(!S.frameError){explain(err);S.frameError=true}}
 finally{setTimeout(animate,Math.max(18,delay-(performance.now()-start)))}
}
async function readStatus(force=false){
 if(S.reading)return;
 S.reading=true;
 try{
   const data=await rpc('status',{scan:force});
   if(!S.busy&&!S.dialog&&!S.dirty&&!S.inflight&&data.version!==S.version&&!S.err){
     const edits=S.edits,view=S.device;
     const x=await rpc('reload');
     if(view===S.device&&edits===S.edits&&!S.dirty&&!S.inflight&&!S.busy&&!S.dialog){
        if(isMapped())S.generic.nativeDoc=x.scene;else S.doc=x.scene;
        S.version=x.version;
        if(isMade()){S.undo=[];S.redo=[];S.lastProfile=null;render();$('#saveHint').textContent='已同步'}
     }
   }
   const prev=status();S.boot.settings=data;
   if(force||!eq({...prev,version:0},{...data,version:0})){
      if(!phase()&&(isMono()||!other())&&!S.demo)S.demo=true;
      if(data.screenError&&prev.screenError!==data.screenError)showToast(data.screenError,true);
      const nativeChanged=prev.connected!==data.connected||prev.mono.present!==data.mono.present;
      nav();head();
      if(nativeChanged&&!$('#popup').hidden)showDeviceMenu();
      if((S.page==='settings'||(S.page==='generic'&&nativeChanged)||(S.page==='layers'&&currentLayer().mode==='screen'))&&!S.dialog&&!document.activeElement?.matches('input,select'))body()
   }
   if((S.device==='generic'||isMapped())&&!S.generic.scanning){
     const info=await rpc('universal',{op:'status'});
     if(info.state!==S.generic.active?.state||info.id!==S.generic.active?.id||info.error!==S.generic.active?.error){
       const gr=S.generic;gr.active=info;
       if(S.page==='generic')body();
       if(isMapped()){
         if(gr.wantLive&&mapLive()){gr.wantLive=false;S.demo=false;S.seq=''}
         if(!mapLive())S.demo=true;
         if(info.state==='error'&&info.id===gr.id){gr.wantLive=false;showToast(info.error||'键盘连接中断',true)}
         nav();head();if(S.page==='alignment'&&!gr.waiting)body()
       }
     }
     if(S.device==='generic'&&grDeviceChanged(prev,data)&&!S.dialog&&!document.activeElement?.matches('input,select'))refreshGeneric().catch(explain)
   }
 }finally{S.reading=false}
}
async function init(){
 if(S.started)return;
 S.started=true;
 try{
   window.panelStage('正在载入设备和方案');
   const b=await Promise.race([rpc('boot'),new Promise((_,reject)=>setTimeout(()=>reject(new Error('设备与方案读取超时，请重新载入')),11000))]);
   window.panelStage('正在绘制键盘');
   S.boot=b;S.version=b.settings.version;S.doc=b.doc;S.mono=b.mono.values;
   for(const [k,items] of dict(b.groups))for(const [id,name] of items){S.groups[id]=k;S.names[id]=name}
   S.theme=b.prefs?.theme||'light';S.keycap=b.prefs?.keycap||'dark';
   if(!b.settings.connected&&b.settings.mono.present)S.device='g610';
   if(b.open_interactions&&isMade())S.page='interact';
   if(b.open_floor)S.page='base';
   if(b.open_devices||(!b.settings.connected&&!b.settings.mono.present&&!b.open_interactions)){
      S.device='generic';S.page='generic'
   }
   applyAppearance();systemDark.addEventListener('change',applyAppearance);
   S.demo=!phase();S.autoKey=performance.now()+1850;
   bind();Board.init();render();Board.setup(isMono()?b.monoLamps:b.lamps,isMono(),S.keycap==='dark');
   $('#saveHint').textContent='已保存';$('#startup').hidden=true;
   animate();
   if(S.device==='generic')refreshGeneric().then(()=>{
     if(S.device!=='generic'||b.open_devices||S.busy||S.page!=='generic')return;
     const options=S.generic.devices.filter(d=>d.available&&d.model);
     const active=options.find(d=>d.id===S.generic.active?.id);
     if(active||options.length===1)return mappedOpen((active||options[0]).id)
   }).catch(explain);
   setInterval(()=>{if(!document.hidden&&!S.busy)readStatus().catch(()=>{})},1600);
   window.addEventListener('focus',()=>{if(!S.busy)readStatus(true).catch(()=>{})});
 }catch(e){S.started=false;$('#startup').innerHTML='<p>'+esc(e.message||'无法打开灯光面板')+'</p><button id="retry" class="btn">重新载入</button><button class="btn" id="quit">关闭面板</button>';
 $('#retry').onclick=()=>init();$('#quit').onclick=()=>rpc('window',{op:'close'})}
}
window.panelStage('正在连接桌面组件');
window.addEventListener('pywebviewready',init);
setTimeout(()=>{if(!S.started){if(window.pywebview?.api?.rpc)init();else window.panelStage(window.pywebview?'桌面控制接口尚未加载':'正在等待桌面环境')}} ,2500);
if(window.pywebview?.api?.rpc)init();
function pinPreview(){
 const flow=$('#flow'),st=$('#studio'),box=$('#boardBox'),lvl=$('#levels'),foot=$('#stageFoot'),bar=$('.bar');
 const allow=(['layers','base','interact','music','alignment'].includes(S.page)||S.editGradient)&&!st.hidden;
 st.classList.toggle('pin',allow);
 if(!allow){
  for(const node of [bar,foot,lvl]){node.style.opacity='';node.style.pointerEvents='';node.inert=false}
  box.style.transform='';flow.style.scrollPaddingTop='';st.classList.remove('scrolled','pinned');return
 }
 const full=st.offsetHeight,kh=box.offsetHeight;
 if(!kh)return;
 const short=Math.round(Math.min(kh+20,Math.max(127,Math.min(236,flow.clientHeight*.286))));
 const limit=Math.max(1,full-short);
 const y=Math.min(limit,Math.max(0,flow.scrollTop-1)),fraction=y/limit;
 const scale=Math.min(1,(full-y-24)/kh);
 const original=bar.offsetHeight+kh/2;
 const desired=(full+y)/2;
 const lift=original+(desired-original)*Math.min(1,fraction*3);
 st.style.setProperty('--collapse',String(limit));st.style.setProperty('--lift',String(Math.min(fraction*2,1)));
 st.classList.toggle('scrolled',fraction>0);st.classList.toggle('pinned',fraction>.98);
 box.style.transform='translateY('+(lift-original)+'px) scale('+scale+')';
 for(const node of [bar,foot,lvl]){
   const value=Math.max(0,1-5*fraction);node.style.opacity=String(value);node.style.pointerEvents=value>.5?'':'none';node.inert=value<.5
 }
 flow.style.scrollPaddingTop=(short+18)+'px'
}
$('#studio').insertAdjacentHTML('beforeend',iconBtn('回到顶部','scrollTop','up').replace('class="icon"','class="icon pinAction"'));
$('#flow').addEventListener('scroll',pinPreview,{passive:true});
new ResizeObserver(pinPreview).observe($('#studio'));
window.addEventListener('resize',pinPreview);
