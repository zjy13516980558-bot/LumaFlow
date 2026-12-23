/* Orthographic keycaps at the measured centres. The curtain uses 68/65/68 separate cells. */
const Board=(()=>{
 let mapped=false,frameX=0,frameY=0;
 let canvas,ctx,cache,lamps=[],rects=[],raw=new Uint8Array(894),mono=false,w=404.3,h=145,dark=true,hover=-1,dragging=null;
 let stageW=0,stageH=0,factor=2,offsetX=0,offsetY=0,activeMask=null;
 const keyNames={0:'Fn',40:'Enter',41:'esc',42:'⌫',43:'Tab',44:'',45:'−',46:'=',47:'[',48:']',49:'\\',51:';',52:"'",53:'~',54:',',55:'.',56:'/',57:'Caps',70:'Prt',71:'Scr',72:'Pau',73:'Ins',74:'Home',75:'PgUp',76:'Del',77:'End',78:'PgDn',79:'→',80:'←',81:'↓',82:'↑',83:'Num',84:'/',85:'×',86:'−',87:'+',88:'↵',98:'0',99:'.',101:'▤',224:'Ctrl',225:'Shift',226:'Alt',227:'⊞',228:'Ctrl',229:'Shift',230:'Alt',231:'⊞'};
 for(let i=4;i<=29;i++)keyNames[i]=String.fromCharCode(61+i);
 for(let i=30;i<=39;i++)keyNames[i]=String((i+1)%10);
 for(let i=58;i<=69;i++)keyNames[i]='F'+(i-57);
 for(let i=89;i<=97;i++)keyNames[i]=String(i-88);
 function make(l){
   const id=l.id,u=l.usage,tag=l.zone==='key',strip=l.zone==='ambient';
   let x=l.x_mm,y=l.y_mm,width=17.35,height=17.2;
   if(mapped){
     const name=u===44?'':l.label;
     return {id,x:x-frameX,y:y-frameY,width:Math.max(4,l.w-1.83),height:Math.max(4,l.h-1.88),
       name,u,strip,tag,basis:l.basis}
   }
   if(!mono&&strip){
     const left=id===97||id===165||id===230,right=id===164||id===229||id===297;
     let row=id<165?0:id<230?1:2;
     return {id,x,y:6.15+row*2.28,width:5.25,height:1.8,name:'灯带 '+(id-96),u,strip:true,row};
   }
   if(!mono){
     let b={42:36.45,43:27,49:27,57:31.75,40:41,225:41,229:31.7,224:22,227:22,226:22,230:22,0:22,44:117.4,98:36.5};
     if(b[u])width=b[u];
     if(u===87||u===88){height=36.2;y-=9.5}
   } else {
     y=(y-23.5)*1.18;
     if(!tag){height=10;width=14}
     else {
       width=({42:36,43:26,49:26,57:31,40:40,225:40,229:48,44:109,98:36,224:23,226:21,227:21,230:21,228:23,231:21,101:22})[u]||17;
       if(u===87||u===88)height=35.4;
     }
   }
   let name=tag?keyNames[u]??'':(l.zone==='logo'?'G':({226:'×',205:'▶',183:'■',182:'◀',181:'▶'})[l.code]||'•');
   return {id,x,y,width,height,u,strip:false,name,tag};
 }
 function shape(c,x,y,w,h,r,fill,stroke,line=.32){
   c.beginPath();c.roundRect(x,y,w,h,Math.min(r,w/2,h/2));
   if(fill){c.fillStyle=fill;c.fill()}
   if(stroke){c.lineWidth=line;c.strokeStyle=stroke;c.stroke()}
 }
 function grad(c,x,y,b,d,stops){const g=c.createLinearGradient(x,y,b,d);stops.forEach((s,i)=>g.addColorStop(i/(stops.length-1),s));return g}
 function disk(c,x,y,r,fill,stroke,line=.42){
   c.beginPath();c.arc(x,y,r,0,Math.PI*2);
   if(fill){c.fillStyle=fill;c.fill()}
   if(stroke){c.strokeStyle=stroke;c.lineWidth=line;c.stroke()}
 }
 function dial(c,x,y){
   c.save();
   c.shadowColor='#0009';c.shadowBlur=2*factor;c.shadowOffsetY=1.2*factor;
   disk(c,x,y,12.2,dark?'#14171e':'#91959e');c.restore();
   disk(c,x,y,11.8,grad(c,x-10,y-7,x+11,y+9,dark?['#bbbcc0','#393b40','#838690','#191b20','#60646a']:['#fff','#c1c4ca','#fcfdff','#a7adb7','#eceef2']));
   for(let a=0;a<90;a++){const t=a*Math.PI/45;c.beginPath();c.moveTo(x+Math.sin(t)*10.6,y+Math.cos(t)*10.6);c.lineTo(x+Math.sin(t)*11.58,y+Math.cos(t)*11.58);c.lineWidth=.21;c.strokeStyle='rgba(0,0,0,.43)';c.stroke()}
   disk(c,x,y-.35,10.85,grad(c,x-4,y-10,x+6,y+9,dark?['#565964','#2c2d34','#41434d']:['#fff','#dcdfe6','#f8fafc']),'#ffffff8c',.2);
   for(let i=10;i>6;i-=.56)disk(c,x,y-.35,i,null,'#20203020',.09);
   shape(c,x-.47,y-9.35,.94,3.8,.42,dark?'#f3f6fd':'#68717c');
 }
 function makeStatic(){
   cache=document.createElement('canvas');cache.width=canvas.width;cache.height=canvas.height;
   const c=cache.getContext('2d');c.setTransform(factor,0,0,factor,offsetX,offsetY);
   const rim=grad(c,0,0,w,h,dark?['#7c7e8e','#484952','#82868b','#3f4046','#83858c']:['#e0e2e9','#afb3ba','#e9ecf2','#bac0ca','#f3f4f8']);
   shape(c,.5,1.7,w-1,h-1,9,dark?'#25262c':'#9297a1');
   shape(c,0,0,w,h-1,9,rim,'#0003',.38);
   shape(c,.9,.65,w-1.8,h-2.5,8.3,grad(c,0,0,0,h,dark?['#494b54','#30323a','#373a43']:['#e1e4e9','#d5d9e0','#f2f2f6']),'#ffffff59',.34);
   if(!mono&&!mapped){
     shape(c,7.3,4.21,w-14.6,8.32,1.7,dark?'#15171e':'#a8afbd','#f8f8ff3a');
     shape(c,8.05,4.85,w-16.1,6.9,1,dark?'#0e1017':'#d6d7e3');
     shape(c,291.6,20,27.2,17.45,2.75,dark?'#1d1e25':'#bbc1ca','#fff3');
     shape(c,292.4,20.6,25.7,16,2.3,grad(c,293,20,316,36,['#151821','#303239','#14151b']));
     c.fillStyle='#d8dae1';c.font='bold 4.45px "Segoe UI"';c.textAlign='center';c.fillText('2.4G',305.3,29.3);
     for(let i=0;i<4;i++)shape(c,300.9+i*2.3,31.3,1.65,.76,.27,'#8adfc6');
     dial(c,342.8,28.6);dial(c,378,28.6);
   }
   for(const k of rects.filter(f=>!f.strip)){
     let {x,y,width:b,height:d}=k;
     shape(c,x-b/2-.78,y-d/2-.79,b+1.56,d+1.68,2.82,dark?'#0d0e13':'#969ba6');
   }
 }
 function draw(){
   if(!ctx||!stageW||!cache)return;
   let sum=[0,0,0],nk=0;
   ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,canvas.width,canvas.height);ctx.drawImage(cache,0,0);
   ctx.setTransform(factor,0,0,factor,offsetX,offsetY);
   for(const k of rects){
     let {id,x,y,width:b,height:d,strip,u}=k;
     let rr=mono?raw[id]:raw[id*3],gg=mono?rr:raw[id*3+1],bb=mono?rr:raw[id*3+2];
     let br=Math.max(rr,gg,bb,0);
     let power=(br/255)**.48;
     const raised=br?[(rr/br)**.86,(gg/br)**.86,(bb/br)**.86]:[0,0,0];
     let col=raised.map(v=>Math.round((v*.91+.09)*255));
     const tint=(a)=>'rgba('+col.join(',')+','+a+')';
     let over=id===hover,use=activeMask?.has(id);
     if(!strip){for(let i=0;i<3;i++)sum[i]+=raised[i]*power;nk++}
     if(strip){
       shape(ctx,x-b/2,y-d/2,b,d,.35,br?tint(.13+.87*power):(dark?'#242833':'#c9ccd4'));
       if(over||use)shape(ctx,x-b/2,y-d/2,b,d,.35,null,'#ffffff',.55);
       continue;
     }
     let l=x-b/2,t=y-d/2;
     if(br)shape(ctx,l-.71,t-.71,b+1.42,d+1.56,2.75,tint(power*.94));
     const special=(!mono&&[41,88,40].includes(u));
     const rim=dark?'#17171b':'#adb0b9';
     shape(ctx,l,t,b,d,2.61,rim,'#06081552',.22);
     if(br)shape(ctx,l,t,b,d,2.61,tint(power*.51));
     const cap=dark?(special?['#6c6c74','#51515a','#54545d']:['#414149','#2f2f36','#33333a']):(special?['#eef0f5','#d0d3db','#d6d9df']:['#fff','#eeeef1','#fafafc']);
     const face=grad(ctx,x-3,t,x+3,t+d,cap);
     shape(ctx,l+.55,t+.3,b-1.1,d-2.06,2.28,face,dark?'#ffffff42':'#ffffffee',.32);
     if(br){
       shape(ctx,l+.55,t+.3,b-1.1,d-2.06,2.28,grad(ctx,x,t,x,t+d,[tint(power*.12),tint(power*power*.41),tint(power*.66)]),tint(power*.82),.46);
       shape(ctx,l+1.45,t+d-1.42,b-2.9,.56,.28,tint(power*.91))
     }
     if(over||use){
       shape(ctx,l+.04,t-.16,b-.08,d-.2,2.3,over?'#6aafff50':'#368cff50',over?'#d9efff':'#69bcff',.88)
     }
     const cs=dark?(br?col.map(n=>Math.min(255,Math.round(n*.63+104))):[186,186,196]):[54,55,63];
     ctx.fillStyle='rgb('+cs.join(',')+')';
     ctx.textAlign='center';ctx.textBaseline='middle';
     let s=k.name.length>3?4.43:k.name.length>1?4.88:6.14;
     if(k.name===''&&u===44){
       shape(ctx,x-10,y+.36,20,.89,.44,br?tint(.5+.49*power):'#a0a2af60')
     }else{
       ctx.font='560 '+s+'px "Segoe UI Variable Text","Segoe UI","Microsoft YaHei UI",sans-serif';
       ctx.fillText(k.name,x,y-.82,b-2.8)
     }
   }
   if(nk){
     const m=Math.max(...sum,1); const b=sum.map(a=>Math.round(255*Math.pow(a/m,.9)));
     const key=b.map(n=>Math.round(n/8)*8).join(',');
     if(shellGlow!==key){shellGlow=key;$('#studio').style.setProperty('--tint',key)}
   }
 }
 let shellGlow='';
 function fit(){
   if(!canvas)return;
   const b=canvas.getBoundingClientRect();
   if(!b.width||!b.height)return;
   stageW=b.width;stageH=b.height;const ratio=Math.max(1.75,Math.min(2.5,devicePixelRatio*1.4));
   canvas.width=Math.round(b.width*ratio);canvas.height=Math.round(b.height*ratio);
   factor=Math.min(canvas.width/(w+3),canvas.height/(h+4));
   offsetX=(canvas.width-w*factor)/2;offsetY=(canvas.height-h*factor)/2;
   makeStatic();draw()
 }
 function hit(e){
   const b=canvas.getBoundingClientRect(),x=((e.clientX-b.left)*canvas.width/b.width-offsetX)/factor,y=((e.clientY-b.top)*canvas.height/b.height-offsetY)/factor;
   return rects.find(f=>Math.abs(x-f.x)<=f.width/2+.6&&Math.abs(y-f.y)<=f.height/2+(f.strip?.27:.59))
 }
 function highlight(e){
   let k=hit(e),i=k?.id??-1;if(i!==hover){hover=i;canvas.style.cursor=k?(paintMode()?'crosshair':'pointer'):'default';draw()}
   const tip=$('#keyTip');
   tip.hidden=!k||!!dragging;
   if(k&&!dragging){tip.textContent=(k.name||'空格')+(mapped?' · #'+(k.id+1):'');tip.style.left=(100*(k.x*factor+offsetX)/canvas.width)+'%';tip.style.top=(100*(k.y*factor+offsetY)/canvas.height)+'%'}
   if(dragging&&k&&!dragging.ids.has(i)){dragging.ids.add(i);paintLED(k,dragging.erase)}
 }
 function init(){
   canvas=$('#board');ctx=canvas.getContext('2d');
   new ResizeObserver(fit).observe(canvas);
   canvas.onpointermove=highlight;
   canvas.onpointerleave=()=>{hover=-1;$('#keyTip').hidden=true;draw()};
   canvas.oncontextmenu=e=>e.preventDefault();
   canvas.onpointerdown=e=>{
     const k=hit(e);if(!k)return;
     if(mapped&&S.page==='alignment'){selectLamp(k.id,true).catch(explain);return}
     if(paintMode()){
       remember();dragging={ids:new Set([k.id]),erase:e.button===2||e.altKey||(activeMask?.has(k.id)&&currentLayer().mode!=='paint')};
       canvas.setPointerCapture(e.pointerId);paintLED(k,dragging.erase);$('#keyTip').hidden=true;
     }else if(k.u||e.button===2)sample(e.button===2?{button:'right'}:{key:k.u});
     else if(k.strip)sample({button:'left'});
   };
   canvas.onlostpointercapture=canvas.onpointerup=canvas.onpointercancel=()=>{if(dragging){dragging=null;paintDone()}};
 }
 function setup(data,isMono,graphite,custom=false){
   mono=isMono;dark=graphite;lamps=data;mapped=custom;w=mono?445:404.3;h=mono?156:145;
   hover=-1;dragging=null;$('#keyTip').hidden=true;
   if(custom){
     frameX=Math.min(...lamps.map(a=>a.x_mm-a.w*.5))-6;
     frameY=Math.min(...lamps.map(a=>a.y_mm-a.h*.5))-6;
     w=Math.max(...lamps.map(a=>a.x_mm+a.w*.5))-frameX+6;
     h=Math.max(...lamps.map(a=>a.y_mm+a.h*.5))-frameY+6
   }
   rects=lamps.map(make);
   raw=new Uint8Array(lamps.length*(mono?1:3));activeMask=null;
   fit()
 }
 function set(frame){if(!frame)return;const a=atob(frame);if(a.length!==raw.length)return;for(let i=0;i<a.length;i++)raw[i]=a.charCodeAt(i);draw()}
 return {init,setup,set,fit,mask:ids=>{activeMask=ids?new Set(ids):null;draw()},finish:draw}
})();
