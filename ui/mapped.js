// Keyboard detection, local demos, and non-destructive LED alignment.
const isSample=()=>isMapped()&&S.generic.id.startsWith('demo:');
const mapLive=()=>isMapped()&&S.generic.id===S.generic.active?.id&&S.generic.active?.signature===S.generic.model?.signature&&S.generic.active?.state==='live';
const mapRpc=(op,p={})=>rpc('mapped',{op,id:S.generic.id,signature:S.generic.model?.signature,...p});
const sourceName=m=>({metric:'硬件坐标',matrix:'灯珠矩阵',template:'键名匹配',manual:'已校准',unknown:'待校准'})[m?.source]||'待检测';
const transport=id=>({windows:'Windows 动态照明',openrgb:'OpenRGB',via:'VIA',demo:'屏幕演示'})[id?.split(':')[0]]||'键盘';
const mapRunning=()=>['starting','live','stopping'].includes(S.generic.active?.state);
const stateName=()=>({starting:'正在启动',live:'运行中',stopping:'正在停止',error:'已停止',idle:'已停止'})[S.generic.active?.state]||'未启动';
function mapNote(m){
 if(!m.spatial)return '位置不足，键鼠暂时触发整板脉冲。校准后可从单个键位起波。';
 if(!m.assigned)return '有灯珠位置，缺少按键映射。点击可从侧面起波，键盘暂用整板脉冲。';
 if(m.estimated)return '已根据行列推断 '+m.estimated+' 个键位。可逐灯核对并校准。';
 if(m.located<m.keys)return '有 '+(m.keys-m.located)+' 颗灯没有位置，只显示底光。';
 if(m.source==='template')return '根据键名匹配标准配列，实际键距可能略有不同。';
 return (m.mono?'单色灯使用亮度表现动效。':'')+'按键从对应位置起波，鼠标可选择左右两侧。'
}
function mapKey(n=10){
 if(!isMapped())return n;
 const available=S.generic.model.lamps.filter(a=>a.usage&&a.usage!==65535&&a.basis!=='unplaced');
 return available.find(a=>a.usage===n)?.usage||available[Math.floor(available.length*.5)]?.usage||10
}
function setBoard(){
 if(isMapped()){
  const gr=S.generic,m=S.page==='alignment'&&gr.draft?gr.draft:gr.model;
  Board.setup(m.lamps,false,S.keycap==='dark',true);
  if(S.page==='alignment')Board.mask([gr.lamp])
 }else if(S.device!=='generic')Board.setup(isMono()?S.boot.monoLamps:S.boot.lamps,isMono(),S.keycap==='dark')
}
function miniBoard(code){
 const caps=S.boot.layouts.templates[code];
 const w=Math.max(...caps.map(k=>k[1]+k[3]*.5)),h=Math.max(...caps.map(k=>k[2]+k[4]*.5));
 return '<svg class="layoutGlyph" viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+caps.map(([u,x,y,b,d])=>
 '<rect x="'+(x-b/2+.065)+'" y="'+(y-d/2+.065)+'" width="'+(b-.13)+'" height="'+(d-.13)+'" rx=".16" opacity="'+(.54+.44*(.5+.5*Math.sin(x*.51+y*.8)))+'"/>').join('')+'</svg>'
}
function connectedNative(){
 const s=status(),devices=[];
 if(s.connected)devices.push({id:'made90',name:'MelGeek MADE90',summary:'2.4G · RGB 与灯带',detail:'2.4G · 97 键区灯与 201 颗灯带灯珠'});
 if(s.mono.present)devices.push({id:'g610',name:'Logitech G610',summary:'USB · 单色背光',detail:'USB · 104 键区灯与 6 颗辅助灯'});
 return devices
}
function genericPage(){
 const gr=S.generic,devices=gr.devices||[],selected=devices.find(d=>d.id===gr.id);
 const loading=gr.scanning,active=gr.active;
 const connected=connectedNative().map(({id,name,detail})=>row(name,
   button('打开','switchDevice','','btn',id),'原生 · '+detail,sym('board','#486fde'))).join('');
 const list=devices.map(d=>{
  const id=d.id,m=d.model,via=id.startsWith('via:');
  const msg=[transport(id),m?.layout,m?sourceName(m):'',m?m.count+' 颗灯 · '+m.assigned+' 个触发键':d.count?d.count+' 颗灯':'',d.note].filter(Boolean);
  const name=d.vendor&&id.startsWith('openrgb:')&&!d.name.toLowerCase().includes(d.vendor.toLowerCase())?d.vendor+' · '+d.name:d.name;
  return row(name,button(d.available?(via?'整板调色':'打开'):'不可用','genericPick','','btn '+(d.available&&!via?'blue':''),id,!d.available||!!gr.opening),
      msg.join(' · '),sym('board',via?'#9272ca':'#368d81'))
 }).join('');
 let control='';
 if(selected?.id.startsWith('via:')){
   const v=gr.values;
   control=heading('VIA 整板调色')+card(row('颜色',tint('颜色','color',true,v.color,'generic'))+
     slide('亮度','brightness',0,100,1,'%','',v.brightness,'generic')+
     row(selected.name,button('应用并启动','genericStart','play','btn blue'),'仅临时调整标准 RGB 通道，无法定位单颗灯。'))
 }
 const featured=['ansi60','ansi65','ansi75','ansi80','ansi96','ansi100'];
 const demo='<div class="layoutDemos">'+featured.map(code=>
  '<button class="miniLayout" '+data('tryLayout',code)+'>'+miniBoard(code)+'<span>'+esc(S.boot.layouts.labels[code].replace(' ANSI',''))+'</span></button>').join('')+'</div>';
 const other=Object.fromEntries(dict(S.boot.layouts.labels).filter(([k])=>k!=='custom'));
 const extra=selectBox('选择演示配列',other,gr.sample||'iso100','sample','layout')+button('演示','tryMore','play','btn');
 const states=gr.errors||{},win=!!states.windows,lib=!!states.openrgb;
 return heading('已检测到的键盘',button(loading?'检测中…':'重新检测','genericRefresh','refresh','btn',undefined,loading))+
  (connected||list?card(connected+list):card(row(loading?'正在读取键盘信息…':'暂未发现可控键盘','',loading?'只读取键盘信息，检测时不切换灯效。':'可尝试有线或 2.4G 连接，并查看下方接口状态。',sym('board'))))+
  (active?.id&&active.state!=='idle'?card(row('通用灯效 · '+stateName(),
   mapRunning()?button('停止','genericStop','power','btn stop',undefined,active.state==='stopping'):'',
   active.error||devices.find(x=>x.id===active.id)?.name||transport(active.id))):'')+control+
  heading('试用不同配列',extra,'仅在屏幕上模拟，不影响实体键盘。')+demo+
  heading('连接方式')+card(
    row('Windows 动态照明','<span class="mapPill">'+(loading?'检测中':win?'未就绪':'已检测')+'</span>',
        '开启系统动态照明，允许应用控制键盘。若被占用，请检查后台应用优先级。')+
    row('OpenRGB','<span class="mapPill">'+(loading?'检测中':lib?'未连接':'已连接')+'</span>',
        '在 OpenRGB 开启本机 SDK 服务器（127.0.0.1，端口 6742），设备需支持逐灯模式。')+
    row('VIA','<span class="mapPill">整板颜色</span>','适用于开放标准 RGB Matrix 或 RGBLight 的 VIA 12 / 13 键盘。'))+
    note('同一把键盘如显示多个接口，只需选一个。优先用原生或动态照明。光序一次接管一把通用键盘。')
}
async function refreshGeneric(){
 const gr=S.generic;if(gr.scanning)return;
 gr.scanning=true;if(S.page==='generic')body();
 try{
   const res=await rpc('scan');gr.devices=res.devices||[];gr.errors=res.errors||{};
   gr.active=await rpc('universal',{op:'status'});
   if(S.device==='generic'&&!gr.devices.some(d=>d.id===gr.id)&&gr.id?.startsWith('via:'))gr.id='';
   gr.scanned=true
 }finally{gr.scanning=false;if(S.page==='generic')body()}
}
async function mappedOpen(id){
 const gr=S.generic;if(gr.opening||S.busy)return;
 const name=id.startsWith('demo:')?S.boot.layouts.labels[id.slice(5)]:gr.devices.find(d=>d.id===id)?.name;
 if(!name)return;
 if(id.startsWith('via:')){
   const pick=await rpc('universal',{op:'get',id});gr.id=id;gr.values=pick.values;body();return
 }
 gr.opening=true;S.busy=true;
 try{
  await flush();
  const result=await rpc('mapped',{op:'open',id});
  gr.nativeDoc=S.doc;
  Object.assign(gr,{id,name,lit:false,wantLive:false,revision:result.revision,model:result.model,lamp:0,waiting:false,draft:null,autoNext:true});
  S.device='mapped';S.doc=result.scene;S.undo=[];S.redo=[];S.stop=0;S.lastProfile=null;
  S.seq='';S.autoKey=performance.now()+600;S.nextInput=null;S.previewUntil=0;S.demo=!mapLive();
  $('#saveHint').textContent=isSample()?'仅演示':'已载入';
  if(result.model.changed)showToast('设备的灯珠表已更新，旧校准已停用');
 }finally{gr.opening=false;S.busy=false}
 gotoPage(isSample()||gr.model.assigned?'overview':'alignment');setBoard();
 if(S.demo&&isMapped()){
    const first=await mapRpc('preview');
    if(isMapped()&&gr.id===id)Board.set(first)
 }
}
async function leaveMapped(){
 if(!isMapped())return true;
 const gr=S.generic;
 if(!await abandonDraft())return false;
 await mapRpc('close');
 S.doc=gr.nativeDoc;gr.nativeDoc=null;gr.id='';gr.model=null;gr.waiting=false;
 S.nextInput=null;S.previewUntil=0;S.seq='';$('#saveHint').textContent='已保存';return true
}
async function mappedWrite(scene,action='save',edit=S.generic.model.edit){
 const gr=S.generic,result=await mapRpc(action,{scene,edit,revision:gr.revision});
 gr.revision=result.revision;gr.model=result.model;
 if(result.status)gr.active=result.status;
 return result
}
async function mappedPower(){
 const gr=S.generic;if(S.busy||isSample())return;
 await flush();
 if(mapRunning()){
  if(gr.active.id!==gr.id||gr.active.signature!==gr.model.signature){
   if(!await modal({title:'先停止上一把键盘？',description:'一次只能接管一把通用键盘。停止后，可以在这里启动当前键盘。',ok:'停止上一把'}))return
  }
  await rpc('universal',{op:'stop',id:gr.active.id});
  gr.active=await rpc('universal',{op:'status'});S.demo=true
 }else{
  await mappedWrite(copy(S.doc),'start');S.demo=true;gr.wantLive=true
 }
 render()
}
function mappedHead(){
 const gr=S.generic,m=gr.model;
 const live=mapLive(),sample=isSample(),edit=S.page==='alignment',settings=S.page==='settings',otherDev=mapRunning()&&gr.active.id!==gr.id;
 $('#pageTitle').textContent=S.page==='base'?(m.aux?'底光与辅助灯':'底光模式'):pages[S.page][0];
 $('#studio').dataset.view=S.page;$('#studio').hidden=settings;
 $('#levels').hidden=S.page!=='overview';
 html('#tools',(!settings&&!edit?iconBtn('撤销','undo','undo',undefined,!S.undo.length)+iconBtn('重做','redo','redo',undefined,!S.redo.length)+'<div class="divider"></div>':'')+
  (sample?button('退出演示','switchDevice','board','btn','generic'):
   button(otherDev?'切换键盘':mapRunning()?(live?'停止灯效':stateName()):'启动灯效','mappedPower','power','btn '+(live?'':'blue'),undefined,S.busy||['starting','stopping'].includes(gr.active?.state))));
 html('#stateLine','<i class="dot '+(live?'ok':sample?'':'blue')+'"></i><strong class="truncate">'+esc(gr.name)+'</strong>'+
   (innerWidth>860?'<span>·</span><span>'+esc(sample?'演示':transport(gr.id))+'</span>':''));
 html('#previewMode',iconBtn('切换预览键帽颜色','keycap','sun')+(sample?'':segment('预览模式',{demo:'试播',live:'实时'},S.demo?'demo':'live','previewTab')));
 let msg=gr.active?.id===gr.id&&gr.active?.error?'<span class="mapWarning">'+esc(gr.active.error)+'</span>':
  edit?'点击键盘选择灯珠 · 蓝框标出正在校准的位置':
  '<span>'+(sample?'仅屏幕演示':live&&!S.demo?'实时灯光':'屏幕试播')+'</span>'+button('按键','testKey','ripple','textBtn')+button('鼠标','testMouse','mouse','textBtn')+button('节拍','testBeat','music','textBtn');
 html('#stageFoot',msg)
}
function mappedOverview(){
 const gr=S.generic,m=gr.model;
 const profile={'current':'当前 MADE90 灯效'};
 Object.keys(S.boot.library).forEach((name,i)=>profile['p'+i]=name);
 if(!Object.hasOwn(profile,gr.preset))gr.preset='current';
 return heading(m.layout,button('校准布局','nav','board','btn','alignment'))+card(
 row(sourceName(m)+' · '+m.count+' 颗灯','<span class="mapPill">'+m.assigned+' 个触发键</span>',mapNote(m))+
 row('套用灯效',selectBox('套用灯效',profile,gr.preset,'preset','layout')+button('套用','copyPreset','','btn'),'复制底光、互动和音乐，保留原键盘的设置。'))+
 (isSample()?'':note('本键盘的灯效和校准会自动保存。通用后台响应本机键盘与鼠标，使用普通权限。'))
}
function copyPreset(){
 const gr=S.generic,source=gr.preset==='current'?gr.nativeDoc:Object.values(S.boot.library)[Number(gr.preset.slice(1))];
 if(!source)return;
 alter(()=>{for(const k of ['values','idle','interaction','key_level','audio'])S.doc[k]=copy(source[k]);S.stop=0});
 showToast('已套用配色、底光、互动与音乐')
}
