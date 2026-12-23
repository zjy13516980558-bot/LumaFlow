// Input selection is editor state. Each channel has independent persisted parameters.
function motionID(which,d=S.doc){
 if(isMono()&&d===S.doc){
   const kind=S.mono[which+'_style'];
   if(kind&&kind!=='native')return kind;
   return which==='mouse'&&S.mono.mouse_shape==='linear'?'linear':'wave'
 }
 const v=d.values,cfg=d.interaction||{},style=cfg[which]||'native';
 if(style!=='native')return style;
 return which==='mouse'?(v.mouse_shape==='linear'?'linear':'wave'):v.warm_touch?'heat':d.idle.outward_wave?'wave':'touch'
}
function motionOptions(which,d=S.doc){
 const common={wave:['扩散水波','从触发点向外推开一圈亮边。'],...S.boot.motions};
 if(isMono()&&which==='key')return common;
 return which==='mouse'?{follow:['跟随键盘','沿用键盘样式，速度和亮度可单独调。'],...common,linear:['线性推进','从指定一侧横向扫过键盘。']}:
  {...common,touch:['指尖热区','按下的键先亮起，周围逐渐淡出。'],heat:['热力图','按得越密集，周围的暖光越亮。']}
}
function motionName(which,d=S.doc){
 const k=motionID(which,d);
 return k==='follow'?'同步 · '+motionName('key',d):motionOptions(which,d)[k]?.[0]||'扩散水波'
}
function applyMotion(which,style){
 const d=S.doc,v=d.values;
 if(!Object.hasOwn(motionOptions(which),style))return;
 if(isMono()){
   S.mono[which+'_style']=Object.hasOwn(S.boot.motions,style)||style==='follow'?style:'native';
   if(which==='mouse'&&['wave','linear'].includes(style))S.mono.mouse_shape=style==='linear'?'linear':'spot';
   return
 }
 d.interaction[which]=Object.hasOwn(S.boot.motions,style)||style==='follow'?style:'native';
 if(which==='key'){
  v.warm_touch=style==='heat';
  d.idle.outward_wave=!['heat','touch'].includes(style)
 }else if(style==='wave'||style==='linear')v.mouse_shape=style==='linear'?'linear':'spot'
}
function linkedLayers(group){
 if(!isMade())return '';
 const layers=S.doc.layers.map((a,i)=>a.on&&a.opacity&&a.amount&&modeGroup(a.mode)===group?
 button(layerTitle(i)+' · '+modeName(a.mode),'jumpLayer','layers','textBtn',i):'').filter(Boolean);
 return layers.length?'<div class="linkedEffects"><span>同时生效的图层</span>'+layers.join('')+'</div>':''
}
const illustrationCache=new Map();
function motionArt(kind,colors){
 const key=kind+colors.join();
 if(illustrationCache.has(key))return illustrationCache.get(key);
 const can=document.createElement('canvas');can.width=272;can.height=142;
 const c=can.getContext('2d'),mid=136,mh=71;
 const TAU=Math.PI*2;
 // Small, static diagrams of the wavefront. Full animation uses the real renderer.
 const parse=h=>[1,3,5].map(i=>parseInt(hue(h).slice(i,i+2),16));
 const cs=colors.map(parse);
 const measure=a=>a[0]*.25+a[1]*.56+a[2]*.19;
 const hi=cs.slice().sort((a,b)=>measure(b)-measure(a))[0];
 const midtone=cs.filter(a=>measure(a)>48).at(1)||hi;
 const primary=hi.map((v,i)=>Math.round(.48*v+.52*midtone[i]));
 const base=c.createRadialGradient(mid,mh,3,mid,mh,153);
 base.addColorStop(0,'rgb('+primary.map(v=>Math.round(25+v*.16))+')');
 base.addColorStop(1,'rgb(22,24,36)');c.fillStyle=base;c.fillRect(0,0,can.width,can.height);
 const bell=(d,w)=>Math.exp(-((d/w)**2)),sq=d=>d*d;
 function field(x,y){
  const d=Math.hypot(x,y),a=Math.atan2(y,x),t=.2+.8*Math.abs(Math.sin(x*37.16+y*87.51));
  if(kind==='echo')return bell(d-47,7)+.87*bell(d-25,6);
  if(kind==='return')return bell(d-39,8)+.62*bell(d-56,4)*(.5+.5*Math.cos(a*14))+.7*bell(d,12);
  if(kind==='diamond')return bell(Math.abs(x)+Math.abs(y)-53,8);
  if(kind==='petals')return bell(d-41-13*Math.cos(5*a-.8),7);
  if(kind==='spiral')return sq(.5+.5*Math.cos(3*a+.108*d))*Math.min(1,Math.max(0,(63-d)/19))+.7*bell(d,9);
  if(kind==='embers')return (.06+sq(t))*bell(d-(10+46*t),12)*(.43+.57*sq(Math.sin(d*4+x)))+.63*bell(d,12);
  if(kind==='touch')return bell(d,32);
  if(kind==='heat')return Math.max(bell(d,25),.95*bell(Math.hypot(x+42,y-17),24),.87*bell(Math.hypot(x-37,y+20),18));
  if(kind==='linear')return Math.max(bell(x-30,11),.51*bell(x,10),.25*bell(x+30,10));
  if(kind==='follow')return Math.max(bell(Math.hypot(x-20,y)-29,7),bell(Math.hypot(x+20,y)-29,7));
  return bell(d-42,8)+.72*bell(d,10)
 }
 for(let i=-17;i<=17;i++)for(let j=-9;j<=9;j++){
  const x=i*8,y=j*8,s=Math.min(1,field(x*.76,y)),power=Math.pow(s,.73);
  const rgb=kind==='heat'?[255,78+174*power,48+60*power]:primary.map((v,k)=>(v*(1-power)+hi[k]*power)*.87+34*power);
  c.fillStyle='rgb('+rgb.map(v=>Math.round(92*(1-power)+v*power))+')';
  c.globalAlpha=.24+.76*power;c.shadowBlur=power>0.22?8+5*power:0;c.shadowColor=c.fillStyle;
  c.beginPath();c.arc(mid+x,mh+y,1.65+1.77*power,0,TAU);c.fill();
 }
 let uri=can.toDataURL('image/png');
 if(illustrationCache.size>40)illustrationCache.clear();
 illustrationCache.set(key,uri);return uri
}
function motionTiles(which){
 const mouse=which==='mouse',v=S.doc.values,active=motionID(which);
 const colors=isMono()?['#D9E0EA','#FFFFFF']:mouse&&v.mouse_color_mode==='custom'?[v.mouse_core,v.mouse_edge]:v.gradient_stops.map(x=>x[1]);
 const options=motionOptions(which);
 const tiles=dict(options).map(([id,[name,help]])=>{
  const current=id===active;
  return '<button type="button" class="motionTile '+(current?'selected':'')+'"'+data('motion',id)+' aria-label="'+name+'" aria-pressed="'+current+'" title="'+esc(help)+'"><img alt="" draggable="false" src="'+motionArt(id,colors)+'"><span class="tileLabel">'+esc(name)+'</span>'+(current?'<i>'+ic('check',13,3)+'</i>':'')+'</button>'
 }).join('');
 return '<div class="motionGrid" role="group" aria-label="响应样式">'+tiles+'</div><div class="motionInfo"><span>'+
  (active==='follow'?'当前跟随「'+esc(motionName('key'))+'」，亮度、速度和范围仍可单独调整。':esc(options[active][1]))+'</span></div>'
}
function interactPage(){
 const g=isMono(),v=g?S.mono:S.doc.values,mouse=mouseTab(),target=mouse?'mouse':'key',prefix=mouse?'mouse_':'touch_';
 const active=!!(mouse?v.mouse_clicks&&v.mouse_brightness:v.touch_brightness);
 const channel=segment('互动来源',{key:'键盘按键',mouse:'鼠标点击'},target,'channel');
 const bar='<div class="inputBar">'+channel+'<div class="hgroup"><span>'+(mouse?'鼠标响应':'按键响应')+'</span>'+toggle(mouse?'鼠标响应':'按键响应',active,'quick',target)+'</div></div>';
 const shape=motionTiles(target);
 const source=mouse?choose('触发按键',vp('mouse_buttons'),{both:'左右键',left:'左键',right:'右键'})+
 choose('扩散起点',vp('mouse_side'),{left:'左侧',right:'右侧'})+
 (g||isMapped()&&!S.generic.model.aux?'':bool(isMapped()?'联动辅助灯':'联动顶部灯带','values.mouse_strip')):'';
 const amount='<div class="inlineLevels">'+sliderStrip([['响应亮度','sun',vp(prefix+'brightness')],['扩散速度','bolt',vp(prefix+'speed'),200,50],['影响范围','ripple',vp(prefix+'range'),g?220:180,20]])+'</div>';
 const color=g?'':(mouse?choose('点击配色','values.mouse_color_mode',{follow:'跟随渐变',custom:'独立双色'}):'')+
  (mouse&&v.mouse_color_mode==='custom'?well('中心颜色','values.mouse_core')+well('边缘颜色','values.mouse_edge'):
  !mouse&&v.warm_touch?row('颜色','根据频率变化','热力图使用暖色，不受互动渐变影响。'):row('互动渐变',ramp(stopsCSS(v.gradient_stops),110)+button('编辑','toGradient','palette','textBtn')));
 return bar+(!active?'<div class="offHint">响应已关闭，打开右侧开关即可试播和点亮实体键盘。</div>':'')+
 shape+amount+(mouse||!g?group(mouse?'点击选项':'配色',source+color):'')+linkedLayers('指尖')
}
