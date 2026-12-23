// The floor lives under the three MADE90 effects and the two input channels.
function floorName(m){return S.boot.floors[m]?.[0]||'常亮'}
function floorPreset(){
 if(!isMono())return S.doc.idle;
 const v=S.mono;return {mode:v.idle_mode,brightness:v.idle_brightness,depth:v.idle_depth,
  period_seconds:v.idle_period,density:v.idle_density,reverse:v.idle_reverse,color:'#FFFFFF',auto_accent:true}
}
function chooseFloor(key){
 const mono=isMono(),f=mono?S.mono:S.doc.idle;
 if(key==='off'){f[mono?'idle_brightness':'brightness']=0;return}
 if(!Object.hasOwn(S.boot.floors,key))return;
 if(mono){f.idle_mode=key;f.idle_brightness=f.idle_brightness||S.before['g610.base']||14}
 else{f.mode=key;f.brightness=f.brightness||f.last_brightness||14}
}
function floorTiles(){
 const f=floorPreset();
 return '<div class="floorGrid" role="group" aria-label="底光模式">'+dict(S.boot.floors).map(([id,[name,description]])=>{
  const on=f.mode===id&&!!f.brightness;
  return '<button class="floorTile '+(on?'selected':'')+'" '+data('idleMode')+att('key',id)+' aria-pressed="'+on+'" title="'+esc(description)+'">'+
  '<canvas width="286" height="118" aria-hidden="true"></canvas><span>'+esc(name)+'</span>'+(on?'<i>'+ic('check',12,3)+'</i>':'')+'</button>'
 }).join('')+'</div><div class="motionInfo">'+(f.brightness?esc(S.boot.floors[f.mode][1]):'底光已关闭。选择一个效果即可开启。')+'</div>'
}
function drawFloor(c,mode,t,primary,secondary){
 const ctx=c.getContext('2d'),pi=Math.PI*2,cs=Math.cos,sn=Math.sin;
 const col=h=>[1,3,5].map(i=>parseInt(hue(h).slice(i,i+2),16));
 const a=col(primary),b=secondary?col(secondary):isMono()?[255,255,255]:[Math.min(223,a[2]),Math.max(136,a[1]),255];
 const bg=ctx.createLinearGradient(0,0,260,118);bg.addColorStop(0,'#191d2c');bg.addColorStop(1,'#111420');
 ctx.fillStyle=bg;ctx.fillRect(0,0,286,118);
 for(let j=0;j<5;j++)for(let i=0;i<13;i++){
  const x=i/12,y=j/4,z=sn(i*3.65+j*7.19)*4321.35,k=z-Math.floor(z),r=t*pi;
  let amount=.72,mix=0;
  switch(mode){
    case 'breathe':amount=.19+.81*(.5+.5*sn(r-x*1.45));break;
    case 'tide':amount=(.5+.5*cs(pi*(x*1.8+.21*y)-r))**1.5;mix=amount;break;
    case 'aurora':{
     const l=.29*sn(pi*x+r)+.13*cs(pi*y+2*r);
     mix=.5+.5*cs(pi*(.56*x+.41*y)+r);amount=.64*(.5+.5*sn(pi*(l+.73*y-x)+r))+.36*mix;break}
    case 'starlit':amount=.07+.93*(.5+.5*cs(pi*(k+t*(1+Math.floor(k*3)))))**12;mix=k;break;
    case 'pond':amount=(.5+.5*cs(pi*(4.6*Math.hypot(x-.5,.41*(y-.5))-t)))**1.7;mix=amount;break;
    case 'heartbeat':amount=.1+.85*((.5+.5*cs(r-.63))**18+.65*(.5+.5*cs(r-1.81))**26);mix=amount;break;
    case 'dawn':amount=.55+.4*sn(r);mix=.5-.5*cs(r);break;
    case 'comets':{let p=(t-1.36*x-.29*y+4)%1;amount=Math.exp(-((Math.min(p,3.7*(1-p))/.18)**1.5));mix=amount;break}
    case 'mist':amount=.5+.18*sn(pi*.83*(x+y)+r)+.17*cs(pi*1.58*(x-y*.65)+2*r)+.15*cs(pi*2.1*x-r);mix=.5+.5*sn(5*x-2.7*y+r);break
  }
  const rgb=a.map((v,k)=>Math.min(255,Math.round((v+(b[k]-v)*mix)*(.08+.96*amount)+37)));
  ctx.fillStyle='rgb('+rgb.join(',')+')';ctx.shadowBlur=amount>.4?amount*15:0;ctx.shadowColor=ctx.fillStyle;
  ctx.beginPath();ctx.roundRect(14+i*20+(j%2)*4,11+j*20,14,14,4);ctx.fill()
 }
}
let floorRun=0;
function showFloorArt(){
 const seq=++floorRun;
 if(S.page!=='base')return;
 const cards=$$('.floorTile'),f=floorPreset();
 const quiet=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const draw=(now=performance.now(),init=false)=>{
  if(seq!==floorRun||S.page!=='base')return;
  if(!document.hidden||init)for(const item of cards){
   const id=item.dataset.key;
   if(!init&&!item.matches(':hover,.selected'))continue;
   const t=quiet||init?(id==='heartbeat'?.1:.26):(now/5500)%1;
   drawFloor(item.querySelector('canvas'),id,t,f.color,f.auto_accent?null:f.accent)
  }
  if(!quiet)setTimeout(()=>draw(),88)
 };
 draw(performance.now(),true)
}
function basePage(){
 const f=floorPreset(),g=isMono(),mode=f.mode,dynamic=!['solid','breathe'].includes(mode);
 const p=(name)=>g?'idle_'+(name==='period_seconds'?'period':name):'idle.'+name;
 const options=slide('底光亮度',p('brightness'),0,g?40:100)+
   (mode==='solid'?'':slide('明暗幅度',p('depth'),0,g?40:50,1,'%','亮度变化始终受总亮度限制')+
    slide(mode==='breathe'?'呼吸周期':'循环周期',p('period_seconds'),4,60,g?1:.5,' 秒','时间越长，灯光越舒缓'))+
   (!g&&mode==='breathe'?slide('左右延迟','idle.delay_seconds',0,f.period_seconds/2,.1,' 秒'):'')+
   (dynamic&&!['dawn','heartbeat'].includes(mode)?slide('分布密度',p('density')):'')+
   (dynamic&&!['dawn','starlit'].includes(mode)?bool('反向播放',p('reverse')):'');
 const top=heading('底光模式','<div class="hgroup">'+(!g?button('重置底光','resetFloor','refresh','textBtn'):'')+toggle('开启底光',!!f.brightness,'quick','base')+'</div>')+floorTiles()+card(options);
 if(g)return top+group('白光设置',slide('对比度','contrast',50,200)+choose('G 标与媒体键','extra_leds',{follow:'跟随',steady:'常亮',off:'关闭'})+(S.mono.extra_leds==='steady'?slide('辅助灯亮度','extra_brightness'):''))+
  note('G610 通过亮度展现动效，保留键帽原有的白光。');
 return top+group('底光配色',bool('跟随互动配色','idle.follow_profile','使用总览中的配色。关闭后可单独指定底色。')+
  (f.follow_profile?'':well('自定义底色','idle.color'))+(dynamic?bool('自动搭配副色','idle.auto_accent','根据底色搭配相邻色相')+(f.auto_accent?'':well('自定义副色','idle.accent')):''))+
  (f.follow_profile?'':heading('常用底色')+'<div class="floorColors">'+S.boot.swatches.map((v,i)=>'<button class="'+(v.color===f.color?'chosen':'')+'" '+data('floorPalette',i)+'><i style="background:'+hue(v.color)+'"></i>'+esc(v.label.split(' · ').pop())+'</button>').join('')+'</div>')+
  (isMade()?heading('顶部灯带')+card(row('独立灯带效果',button('选择灯效','openStrip','layers','btn pale'),'在图层中单独调节顶部 201 颗灯珠')):'')
}
