// Align a device in physical LED order. Corrections are never applied to a
// different controller topology. Explicit Save / Discard keeps the preview safe.
function calibrationPage(){
 const gr=S.generic,m=gr.draft||gr.model,lib=S.boot.layouts;
 const active=m.lamps[gr.lamp],i=gr.lamp;
 const templates={auto:'自动 · '+lib.labels[m.auto],...lib.labels};
 const labels={'0':'无按键绑定'};
 for(const [u,v] of dict(lib.keys)){
  const side=u>=224&&u<=231?(u>=228?'右':'左'):'';
  labels[u]=side+(u>=83&&u<=99?'小键盘 ':'')+v
 }
 const cap=lib.templates[m.template]||[];
 const opts={off:'按设备信息',rows:'逐行从左到右',snake:'逐行折返',reverse:'逐行倒序'};
 const bound=active.usage?labels[active.usage]:'未绑定';
 const locate=isSample()?'':button(gr.lit?'停止定位':'点亮 3 秒','identify','sun','btn',undefined,!mapLive());
 const navigation='<div class="lampStep">'+button('上一颗','lampStep','','btn',-1,i===0)+
  '<label># <input type="number" id="lampIndex" min="1" max="'+m.count+'" value="'+(i+1)+'" aria-label="灯珠序号" data-field="lamp" data-type="layout"> / '+m.count+'</label>'+
  button('下一颗','lampStep','','btn',1,i>=m.count-1)+'</div>';
 const nudge=axis=>'<div class="lampStep"><label><input type="number" min="-4000" max="4000" step=".5" aria-label="'+axis+' 坐标" value="'+
   Number(active[axis+'_mm'].toFixed(2))+'" data-field="'+axis+'" data-type="layout"> mm</label></div>';
 const save='<div class="calActions">'+button('取消修改','discardCalibration','','btn',undefined,!gr.draft)+
  button(isSample()?'应用到演示':'保存校准','saveCalibration','check','btn blue',undefined,!gr.draft)+'</div>';
 const matches=cap.length===m.keys&&cap.length>0;
 return heading('灯珠 #'+(i+1)+' · '+bound,locate)+
  card(row('选择灯珠',navigation,(!mapLive()&&!isSample()?'启动灯效后可以点亮单颗实物灯。':'点击上方键盘，或直接输入编号。'))+
  row('对应按键',selectBox('对应按键',labels,active.usage,'bind','layout')+button(gr.waiting?'取消等待':'按键绑定','listen','board','btn '+(gr.waiting?'blue':'')),
    gr.waiting?'请按一下当前灯珠上方的键。Esc 退出，特殊键可用下拉框。':'可将同一按键分配给多颗灯珠。')+
  row('绑定后自动前进',toggle('绑定后自动前进',gr.autoNext,'mapNext'),gr.autoNext?'连续校准时可以依次绑定。':'绑定完成后停留在当前灯珠。')+
  row('微调灯珠位置',nudge('x')+nudge('y'),'横坐标向右增加，纵坐标向下增加，单位为毫米。')+
  row('当前灯珠',button('清除校准','resetLamp','refresh','textBtn',undefined,!Object.hasOwn(m.edit.keys,i)&&!Object.hasOwn(m.edit.points,i)),
       ({metric:'设备坐标',matrix:'灯珠矩阵',template:'参考配列',manual:'手动位置',unplaced:'尚无物理位置'})[active.basis]))+
  heading('配列与顺序',button('恢复自动识别','resetCalibration','refresh','textBtn'))+
  card(row('参考配列',selectBox('参考配列',templates,m.edit.template,'template','layout'),m.keys+' 颗键区灯 · '+m.assigned+' 个触发键')+
   row('灯珠顺序',selectBox('灯珠顺序',opts,m.edit.order,'order','layout',!matches),
    matches?'只有确认接线顺序时才使用逐行排列。':'数量与参考配列不一致，建议逐灯校准。'))+
  (cap.length?heading('参考键位','', '点击下图中的按键，绑定到当前灯珠。')+referenceKeys(cap,active.usage):'')+
  '<div class="calFooter"><small>'+(gr.draft?'校准预览 · 尚未保存':isSample()?'仅在这次演示生效':'校准只对这把键盘生效')+'</small>'+save+'</div>'
}
function referenceKeys(caps,active){
 const w=Math.max(...caps.map(a=>a[1]+a[3]/2)),h=Math.max(...caps.map(a=>a[2]+a[4]/2));
 return '<div class="refBoard"><div style="aspect-ratio:'+w+'/'+h+';max-width:'+Math.round(w*50)+'px">'+caps.map(([u,x,y,b,d])=>
  '<button class="'+(u===active?'bound':'')+'" '+data('assignKey',u)+' style="left:'+((x-b/2)*100/w)+'%;top:'+((y-d/2)*100/h)+'%;width:'+(b*100/w)+'%;height:'+(d*100/h)+'%" title="'+esc(S.boot.layouts.keys[u])+'"><span>'+esc(S.boot.layouts.keys[u])+'</span></button>').join('')+'</div></div>'
}
async function lightLamp(i){
 const gr=S.generic;
 if(!mapLive()||isSample())return;
 clearTimeout(gr.locator);
 await mapRpc('locate',{index:i});
 gr.lit=i!==-1;
 if(gr.lit)gr.locator=setTimeout(()=>{gr.lit=false;if(S.page==='alignment'&&isMapped())body()},3100)
}
async function selectLamp(i,follow=false){
 const gr=S.generic;
 if(!Number.isInteger(i)||i<0||i>=gr.model.count)return;
 gr.lamp=i;gr.waiting=false;
 if(gr.lit&&mapLive()&&follow)await lightLamp(i);
 body()
}
async function calibrate(edit,advance=false){
 const gr=S.generic,sig=gr.model.signature,id=gr.id;gr.waiting=false;
 const request=gr.check=(gr.check||0)+1;
 const next=await mapRpc('inspect',{edit});
 if(!isMapped()||gr.id!==id||gr.model.signature!==sig||S.page!=='alignment'||gr.check!==request)return;
 gr.draft=eq(next.edit,gr.model.edit)?null:next;
 if(advance&&gr.autoNext&&gr.lamp<next.count-1){
   gr.lamp++;
   if(gr.lit)await lightLamp(gr.lamp)
 }
 setBoard();body()
}
function freshEdit(){return copy((S.generic.draft||S.generic.model).edit)}
async function assignKey(usage){
 const e=freshEdit(),gr=S.generic;
 e.keys[gr.lamp]=usage;
 await calibrate(e,true)
}
function disarm(){
 S.generic.waiting=false;
 if(S.generic.lit){
  S.generic.lit=false;clearTimeout(S.generic.locator);
  if(mapLive())mapRpc('locate',{index:-1}).catch(()=>{})
 }
}
async function abandonDraft(){
 const gr=S.generic;if(S.page!=='alignment')return true;
 disarm();
 if(gr.draft&&!await modal({title:'放弃这次校准？',description:'尚未保存的灯珠和配列修改会被撤销。',ok:'放弃修改',warning:true}))return false;
 gr.draft=null;setBoard();return true
}
async function calibrationAction(a,n){
 const gr=S.generic;let edit=freshEdit();
 if(a==='lampStep')return selectLamp(gr.lamp+Number(n),true);
 if(a==='identify'){await lightLamp(gr.lit?-1:gr.lamp);body();return}
 if(a==='mapNext'){gr.autoNext=!gr.autoNext;body();return}
 if(a==='listen'){
   gr.waiting=!gr.waiting;body();
   if(gr.waiting)document.activeElement?.blur();
   return
 }
 if(a==='assignKey')return assignKey(Number(n));
 if(a==='resetLamp'){delete edit.keys[gr.lamp];delete edit.points[gr.lamp];return calibrate(edit)}
 if(a==='resetCalibration')return calibrate({template:'auto',order:'off',keys:{},points:{}});
 if(a==='discardCalibration'){disarm();gr.draft=null;setBoard();body();return}
 if(a==='saveCalibration'&&gr.draft){
   disarm();await flush();
   await mappedWrite(copy(S.doc),'save',gr.draft.edit);
   gr.draft=null;setBoard();render();showToast(isSample()?'已用于配列演示':'已保存本键盘的校准')
 }
}
async function mappedField(k,v){
 const gr=S.generic;
 if(k==='sample'||k==='preset'){gr[k]=v;return}
 const e=freshEdit(),i=gr.lamp;
 if(k==='lamp'){if(v&&+v>=1&&+v<=gr.model.count&&Number.isInteger(+v))return selectLamp(+v-1,true);body();return}
 if(k==='bind')return assignKey(Number(v));
 if(k==='order'||k==='template'){
  e[k]=v;if(k==='template')e.order='off'
 }else if(k==='x'||k==='y'){
   if(!v||!Number.isFinite(+v)||Math.abs(+v)>4000){body();throw new Error('请输入有效坐标')}
   const a=(gr.draft||gr.model).lamps[i];
   e.points[i]=[k==='x'?+v:a.x_mm,k==='y'?+v:a.y_mm]
 }else return;
 try{await calibrate(e)}catch(err){body();throw err}
}
function captureBinding(e){
 if(!isMapped()||S.page!=='alignment'||!S.generic.waiting||S.dialog)return false;
 e.preventDefault();e.stopPropagation();
 if(e.repeat)return true;
 if(e.code==='Escape'){S.generic.waiting=false;body();return true}
 const u=S.boot.layouts.codes[e.code];
 if(!u){showToast('这个键请在下拉框中选择');return true}
 S.generic.waiting=false;
 assignKey(u).catch(explain);
 return true
}
