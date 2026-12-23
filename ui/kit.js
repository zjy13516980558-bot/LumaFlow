const copy=obj=>JSON.parse(JSON.stringify(obj));
const deep=(o,path)=>path.split('.').reduce((root,k)=>root?.[k],o);
function assign(o,path,value){const a=path.split('.'),k=a.pop();a.reduce((r,i)=>r[i],o)[k]=value}
const dict=(o)=>Object.entries(o);
const isDark=()=>document.body.classList.contains('night');
const pick=(x,opts)=>Object.hasOwn(opts,x)?opts[x]:x;
const styleNum=(n,d=1)=>String(Number(Number(n).toFixed(d)));
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const hue=s=>/^#[0-9a-f]{6}$/i.test(s)?s:'#8F91A0';
const PAINT=['#FF5363','#FF9648','#FFD54D','#49D889','#1BD1CB','#4181FF','#975DFA','#FD79B4','#FFFFFF','#000000'];
const pages={overview:['灯光总览','overview'],library:['方案库','book'],layers:['图层与素材','layers'],base:['底光与灯带','base'],interact:['键鼠互动','ripple'],music:['音乐律动','music'],settings:['设置','settings'],generic:['所有键盘','board'],alignment:['布局校准','board']};
const isMono=()=>S.device==='g610',isMade=()=>S.device==='made90',isMapped=()=>S.device==='mapped';
const rootDoc=()=>isMono()?S.mono:S.doc;
const value=path=>deep(rootDoc(),path),vp=path=>isMono()?path:'values.'+path;
const currentLayer=()=>S.doc.layers[S.index],lp=name=>'layers.'+S.index+'.'+name;
const modeName=id=>S.names[id]||id,modeGroup=id=>S.groups[id];
const fullStop=x=>x.map(s=>hue(s[1])+' '+s[0]+'%').join(',');
const stopsCSS=x=>'linear-gradient(110deg,'+fullStop(x)+')';
const colorCSS=arr=>'linear-gradient(110deg,'+(arr.length>1?arr:[arr[0],arr[0]]).map(hue).join(',')+')';
const linked=stops=>S.boot.swatches.find(x=>eq(x.stops,stops));
const currentPalette=()=>linked(S.doc.values.gradient_stops);
const layerColors=a=>a.scheme==='跟随水波'?S.doc.values.gradient_stops.map(x=>x[1]):a.scheme==='随机'?S.boot.palettes['彩虹']:S.boot.palettes[a.scheme]||a.colors.slice(0,{'单色':1,'双色':2}[a.scheme]||3);
const paintMode=()=>isMade()&&S.page==='layers'&&!S.layerSource&&(currentLayer().zone==='custom'||currentLayer().mode==='paint');
const isAsset=a=>['image','screen','paint'].includes(a.mode);
const zoneNames={all:'全部',key:'键区',ambient:'灯带',custom:'自选'};
const blendNames={normal:'正常',lighten:'变亮',screen:'滤色',add:'叠加',multiply:'正片叠底'};
const status=()=>S.boot.settings;
const owned=()=>['game','normal'].includes(status().owner);
const previous=()=>['previous','previousGame'].includes(status().owner);
const previousName=()=>previous()?'旧版灯光控制':'耀感';
const oldGame=()=>['previousGame','originalGame'].includes(status().owner);
const other=()=>previous()||['originalGame','original'].includes(status().owner);
const gameOn=()=>status().owner==='game';
const mouseTab=()=>S.page==='interact'&&S.input==='mouse';
const handed=()=>status().paused||status().sync;
const screenLayer=()=>S.doc.layers.some(a=>a.mode==='screen'&&a.on&&a.opacity);
const lockedAttr=disabled=>disabled?' disabled':'';
const att=(key,v)=>v===undefined?'':' data-'+key+'="'+esc(v)+'"';
const data=(a,n)=>att('do',a)+att('n',n);
const button=(label,a,iconName='',cls='btn',n,disabled=false)=>'<button type="button" class="'+cls+'"'+data(a,n)+lockedAttr(disabled)+'>'+(iconName?ic(iconName,15):'')+esc(label)+'</button>';
const iconBtn=(label,a,iconName,n,disabled=false)=>'<button class="icon" aria-label="'+esc(label)+'" title="'+esc(label)+'"'+data(a,n)+lockedAttr(disabled)+'>'+ic(iconName,17)+'</button>';
function toggle(label,on,action,n,disabled=false){
 return '<button type="button" class="toggle '+(on?'on':'')+'" role="switch" aria-checked="'+String(!!on)+'" aria-label="'+esc(label)+'"'+data(action,n)+lockedAttr(disabled)+'></button>'
}
function segment(label,options,selected,action,n){
 return '<div class="seg" role="group" aria-label="'+esc(label)+'">'+dict(options).map(([k,l])=>{
 const active=String(selected)===k;
 return '<button aria-pressed="'+active+'" class="'+(active?'selected':'')+'"'+data(action,n)+att('key',k)+'>'+esc(l)+'</button>'
 }).join('')+'</div>'
}
function selectBox(label,options,selected,field,type='value',disabled=false){
 return '<div class="select"><select aria-label="'+esc(label)+'"'+att('field',field)+att('type',type)+lockedAttr(disabled)+'>'+
 dict(options).map(([k,l])=>'<option value="'+esc(k)+'"'+(String(selected)===k?' selected':'')+'>'+esc(l)+'</option>').join('')+'</select>'+ic('pick',15)+'</div>'
}
const heading=(t,extra='',note='')=>'<div class="heading"><div><h2>'+esc(t)+'</h2>'+(note?'<small>'+esc(note)+'</small>':'')+'</div><div class="hgroup right">'+extra+'</div></div>';
const card=(html,cls='')=>'<div class="section '+cls+'">'+html+'</div>';
const note=t=>'<p class="lightNote">'+esc(t)+'</p>';
const sym=(icon,c='var(--active)')=>'<span class="symbol" style="--shade:'+c+'">'+ic(icon,19)+'</span>';
function row(t,widget,caption='',icon=''){
 return '<div class="row'+(icon?' lead':'')+'">'+icon+'<div class="desc"><strong>'+esc(t)+'</strong>'+(caption?'<small>'+esc(caption)+'</small>':'')+'</div><div class="rid">'+widget+'</div></div>'
}
function range(t,path,val,lo=0,hi=100,step=1,unit='%',kind='value'){
 return '<input type="range" aria-label="'+esc(t)+'" style="--pos:'+Math.max(0,Math.min(100,(val-lo)*100/(hi-lo)))+'%" min="'+lo+'" max="'+hi+'" step="'+step+'" value="'+val+'"'+att('field',path)+att('type',kind)+att('unit',unit)+'>'
}
function slide(t,path,lo=0,hi=100,step=1,unit='%',caption='',alt,kind='value'){
 let n=alt??value(path);
 return row(t,'<div class="slider">'+range(t,path,n,lo,hi,step,unit,kind)+'<output'+att('out',path)+'>'+styleNum(n)+esc(unit)+'</output></div>',caption)
}
function tint(t,path,hex=true,alt,kind='value'){
 const col=hue(alt??value(path));const a=att('field',path)+att('type',kind);
 return '<span class="colorfield"><input type="color" aria-label="'+esc(t)+'" value="'+col+'"'+a+'>'+(hex?'<input class="hex" aria-label="'+esc(t)+' 色值" spellcheck="false" maxlength="7" value="'+col+'"'+a+'>':'')+'</span>'
}
function bool(t,p,caption=''){return row(t,toggle(t,value(p),'toggle',p),caption)}
function choose(t,p,options,caption=''){return row(t,segment(t,options,value(p),'seg',p),caption)}
function choices(t,p,options,caption=''){return row(t,selectBox(t,options,value(p),p),caption)}
function well(t,p,caption=''){return row(t,tint(t,p),caption)}
const html=(id,s)=>{let el=$(id);if(el)el.innerHTML=s};
const layerTitle=i=>['基础层','叠加层 1','叠加层 2'][i];
const group=(t,items)=>heading(t)+card(items);
const subPair=(a,b)=>'<div class="layout2"><div>'+a+'</div><div>'+b+'</div></div>';
function phase(){return isMapped()?mapLive():isMono()?!!status().mono.running:owned()&&!handed()}
function ramp(css,width=83){return '<span class="ramp" style="width:'+width+'px;background:'+css+'"></span>'}
function mDots(a){return '<span class="mDots">'+a.map(c=>'<i style="background:'+hue(c)+'"></i>').join('')+'</span>'}
function showToast(t,bad=false,ms=2400){
 if(!t)return;clearTimeout(S.tipTime);let tip=$('#tip');tip.hidden=false;tip.className=(bad?'bad ':'')+(t.length>24?'info':'');tip.textContent=t;S.tipTime=setTimeout(()=>{tip.hidden=true},ms)
}
async function rpc(op,payload={}){
 const x=await window.pywebview.api.rpc(op,payload);
 if(!x||!x.ok)throw Error(x?.message||'本机灯控没有响应');return x.result
}
function explain(e){const message=String(e?.message||'操作未完成');showToast(message,true,4300)}
function pop(anchor,content){
 const el=$('#popup');el.innerHTML=content;el.hidden=false;
 const r=anchor.getBoundingClientRect(),box=el.getBoundingClientRect();
 el.style.left=Math.max(8,Math.min(innerWidth-box.width-9,r.left))+'px';el.style.top=(r.bottom+box.height+12<innerHeight?r.bottom+6:Math.max(8,r.top-box.height-6))+'px'
}
function hidePop(){$('#popup').hidden=true}
function modal({title,description='',field=null,ok='确定',warning=false,extra=false,cancel='取消'}){
 if(S.dialog)S.dialog(false);
 hidePop();const veil=$('#veil');const prev=document.activeElement;
 return new Promise(resolve=>{
  const end=v=>{veil.hidden=true;veil.innerHTML='';S.dialog=null;prev?.focus?.({preventScroll:true});resolve(v)};
  S.dialog=end;
  veil.innerHTML='<form class="dialog" role="dialog" aria-modal="true" aria-labelledby="modalTitle"><h2 id="modalTitle">'+esc(title)+'</h2><p>'+esc(description)+'</p>'+
   (field!=null?'<input id="entry" aria-label="'+esc(title)+'" maxlength="48" required autocomplete="off" placeholder="输入方案名称" value="'+esc(field)+'">':'')+
   '<div class="actions"><button type="button" class="btn thin" id="cancel">'+esc(cancel)+'</button>'+(extra?'<button type="button" class="btn" id="extra">'+esc(extra)+'</button>':'')+
   '<button id="confirm" class="btn '+(warning?'danger':'blue')+'" type="submit">'+esc(ok)+'</button></div></form>';
  veil.hidden=false;$('#cancel').onclick=()=>end(false);
  if(extra)$('#extra').onclick=()=>end('extra');
  $('.dialog').onsubmit=e=>{e.preventDefault();if(field!==null&&!$('#entry').value.trim())return;end(field===null?true:$('#entry').value.trim())};
  if(field!==null)$('#entry').select();else (warning?$('#cancel'):$('#confirm')).focus()
 })
}
