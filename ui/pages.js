function nav(){
 const g=isMono(),m=isMade(),s=status(),d=g?s.mono.present:m?s.connected:null;
 const name=g?'G610':m?'MADE90':isMapped()?esc(isSample()?S.generic.name.replace('TKL · 80%','TKL'):S.generic.name):'所有键盘';
 html('#deviceMenu','<button class="deviceBtn" data-do="device" aria-label="选择键盘">'+
  '<span class="chipicon">'+ic('board',26,1.45)+'</span><span><strong>'+name+'</strong><small>'+(isMapped()?esc(isSample()?'配列演示':S.generic.model.layout):S.device==='generic'?'自动识别':'<i class="dot '+(d?'ok':'')+'"></i>'+(d?(m?'2.4G 已连接':'USB 已连接'):'未连接'))+'</small></span>'+ic('pick',16)+'</button>');
 const item=p=>'<button class="nav '+(S.page===p?'here':'')+'" '+data('nav',p)+(S.page===p?' aria-current="page"':'')+'>'+ic(pages[p][1],18)+'<span>'+(p==='base'?(isMono()?'底光与辅助灯':isMapped()?'底光模式':pages[p][0]):pages[p][0])+'</span>'+(p==='library'?'<span class="count">'+(g?S.boot.monoList.length:Object.keys(S.boot.library).length)+'</span>':'')+'</button>';
 const label=t=>'<div class="navLabel">'+t+'</div>';
 html('#navigation',(m||g||isMapped()?item('overview')+(isMapped()?item('alignment'):item('library'))+label('调节灯光')+item('interact')+item('base')+item('music')+(m?item('layers'):'')+label('设备'):'')+item('generic'));
 const state=other()?(oldGame()?'已开 · '+(previous()?'旧版':'耀感'):previousName()+'控制中'):gameOn()?'已开 · 管理员权限':s.owner==='normal'?'已关 · 普通权限':'已关';
 html('#lower','<div class="dockline"></div>'+(m?
  '<div class="sideAction" data-do="game">'+ic('game',18)+'<span>游戏模式<small>'+state+'</small></span>'+toggle('游戏模式',gameOn()||oldGame(),'game',null,S.busy||s.busy)+'</div>'+
  '<button class="sideAction '+(handed()?'back':'')+'" data-do="hive"'+lockedAttr(S.busy||s.busy)+'>'+ic(handed()?'swap':'hive',18)+(handed()?'切回本软件':'交给 Hive')+ic(handed()?'right':'ext',14)+'</button>':'')+item('settings'));
}
function head(){
 if(isMapped())return mappedHead();
 let c=S.device==='generic'||S.page==='settings',g=isMono(),s=status();
 let live=phase(),label=other()&&!g?(previous()?'切换到新版':'切换到本软件'):live?'停止灯效':'启动灯效';
 $('#pageTitle').textContent=g&&S.page==='base'?'底光与辅助灯':pages[S.page][0];
 const h=g||isMade();
 html('#tools',(c?'':iconBtn('撤销  Ctrl+Z','undo','undo',undefined,!S.undo.length)+iconBtn('重做  Ctrl+Y','redo','redo',undefined,!S.redo.length)+'<div class="divider"></div>'+
   button('存为方案','saveProfile','plus','btn')+'<div class="divider"></div>')+
   (h?(!g&&handed()&&!other()?'<span class="handoffStatus"><i class="dot blue"></i> Hive 控制中</span>':button(S.busy||s.busy?'正在切换…':label,'power',other()&&!g?'swap':'power','btn '+(live?'':'blue'),undefined,S.busy||s.busy)):''));
 $('#studio').dataset.view=S.page;
 $('#levels').hidden=S.page!=='overview';
 $('#studio').hidden=c||S.page==='library';
 if(!$('#studio').hidden){
   const connected=g?s.mono.present:s.connected;
   const ok=g?s.mono.state==='live':s.status==='live';
   const name=g?'Logitech G610':'MelGeek MADE90';
   html('#stateLine','<span class="dot '+(connected?(ok?'ok':'blue'):'')+'"></span><strong>'+name+'</strong>'+(innerWidth>830?'<span>·</span><span>'+(connected?(g?'USB':'2.4G'):'未连接')+'</span>':''));
   html('#previewMode',iconBtn('切换预览键帽颜色','keycap','sun')+segment('预览模式',{live:'实时',demo:'试播'},S.demo?'demo':'live','previewTab'));
   let info='';
   if(!g&&s.capturing)info='<span class="captureMark"><i class="dot ok"></i> 正在本机取色</span>'+((S.page==='layers'&&(S.layerSource||currentLayer().mode)==='screen'&&currentLayer().mode==='screen')?'':button('停止取色','stopCapture'));
   else if(paintMode())info=currentLayer().mode==='paint'?'在键盘上拖动上色，右键擦除':'在键盘上拖动选区，右键移除';
   else if(!g&&s.sync)info='Hive 同步灯效正在使用键盘'+button('打开 Hive','openHive','ext','textBtn');
   else if(!g&&s.paused)info='键盘已交给 Hive，点左下角「切回本软件」即可恢复';
   else if(!g&&other())info=(S.demo?'试播不影响正在运行的'+previousName():'正在显示'+previousName()+'的实时灯光');
   else if(!connected)info='未连接键盘，可试播并保存方案'+button('重新检测','refresh','refresh','textBtn');
   else if(!S.demo&&live&&!ok)info='等待键盘回传灯光帧';
   else if(S.page==='interact'){
    const mouse=mouseTab();
    info='<span>'+(mouse?'模拟一次'+(value(vp('mouse_buttons'))==='right'?'右键':'左键')+'点击':'点击上方任意键位试播')+'</span>'+button(mouse?'试播点击':'试播按键',mouse?'testMouse':'testKey','play','textBtn');
   }else if(S.page==='music')info='可在屏幕上模拟音乐节拍';
   else if(S.demo)info='屏幕试播'+button('按键','testKey','ripple','textBtn')+button('鼠标','testMouse','mouse','textBtn')+button('节拍','testBeat','music','textBtn');
   else info='<span>正在同步键盘灯光</span>'+button('试播互动','testKey','play','textBtn');
   html('#stageFoot',info)
 }
}
function lightingLevels(){
 if(S.page!=='overview'){html('#levels','');return}
 let list=isMapped()?[['总亮度','sun','values.brightness'],['键区亮度','board','key_level'],S.generic.model.aux?['辅助灯亮度','strip','values.ambient_brightness']:['底光亮度','base','idle.brightness']]:isMono()?[['亮度','sun','brightness'],['底光亮度','base','idle_brightness',40],['对比度','layers','contrast',200,50]]:
 [['总亮度','sun','values.brightness'],['键区亮度','board','key_level'],['灯带亮度','strip','values.ambient_brightness']];
 html('#levels',sliderStrip(list))
}
function sliderStrip(list){
 return list.map(([title,icon,path,max=100,min=0])=>'<div><label>'+ic(icon,15)+esc(title)+'<span'+att('out',path)+'>'+value(path)+'%</span></label>'+range(title,path,value(path),min,max)+'</div>').join('')
}
// Independent vector studies for the six built-in palettes. Each one uses the
// actual stops rendered by the lighting engine, up to the deep shadow colour.
function lightRibbon(stops,i){
 const id='spectrum'+i+'-';
 const defs=(tag,n,axis,colors)=>'<'+tag+'Gradient id="'+id+n+'" gradientUnits="userSpaceOnUse" '+axis+'>'+
    colors.map(([offset,key,opacity=1])=>'<stop offset="'+offset+'" stop-color="'+(key===-1?'#fff':esc(stops[key]))+'" stop-opacity="'+opacity+'"/>').join('')+'</'+tag+'Gradient>';
 const paint=n=>'url(#'+id+n+')';
 const bends=[
    ['M-36 122 C35 35 95 104 148 19 S213 -25 282 -41','M-40 23 C22 -2 90 19 128 65 S207 116 252 48'],
    ['M-46 145 C60 45 47 -20 131 26 S198 74 271 -47','M-59 102 C15 21 84 101 132 62 S211 -50 279 44'],
    ['M-63 61 C38 -98 76 84 148 52 S218 -11 266 -34','M-54 -31 C56 107 84 17 137 44 S196 124 277 73'],
    ['M-41 -49 C12 93 82 94 136 17 S239 -4 290 79','M-55 28 C75 51 73 -6 142 60 S224 98 264 47'],
    ['M-35 112 C33 -18 85 12 130 60 S200 49 265 -78','M-61 69 C-8 47 41 108 108 53 S203 -15 255 2'],
    ['M-45 61 C-6 127 56 74 102 15 S180 34 249 28','M-46 -28 C23 83 51 15 109 53 S194 125 286 71']
 ][i%6];
 return '<svg class="ribbon" aria-hidden="true" viewBox="0 0 200 88" preserveAspectRatio="xMidYMid slice"><defs>'+
  defs('linear',0,'x1="22" y1="-5" x2="172" y2="105"',[[0,2],[.33,1],[.56,4],[.78,3],[1,7]])+
  defs('radial',1,'cx="72" cy="72" r="126"',[[0,0],[.24,4],[.47,3],[.82,6],[1,7]])+
  defs('linear',2,'x1="65" y1="94" x2="144" y2="-6"',[[0,7,.85],[.31,1,.28],[.55,5,.69],[.74,4,.98],[1,0]])+
  defs('radial',3,'cx="120" cy="31" r="107"',[[0,-1,.93],[.35,4,.88],[.7,0,.43],[1,0,0]])+
  defs('linear',4,'x1="25" y1="0" x2="180" y2="0"',[[0,6,0],[.38,-1,.84],[.65,0],[1,1,0]])+
  '</defs><rect width="200" height="88" fill="'+paint(0)+'"/>'+
  '<g class="fold"><path d="'+bends[0]+'V170H-70Z" fill="'+paint(1)+'"/>'+
  '<path d="'+bends[0]+'" fill="none" stroke="'+paint(3)+'" stroke-width="1.25"/>'+
  '<path d="'+bends[0]+'" transform="translate(0 3.7)" fill="none" stroke="'+paint(3)+'" stroke-width=".42" opacity=".56"/></g>'+
  '<path d="'+bends[1]+'V-118H-80Z" fill="'+paint(2)+'"/>'+
  '<path d="'+bends[1]+'" fill="none" stroke="'+paint(4)+'" stroke-width="1.18"/></svg>';
}
function paletteCards(){
 const selected=currentPalette();
 return '<div class="paletteGrid">'+S.boot.swatches.map((x,i)=>{
  let chosen=x===selected,tag=x.label.split(' · ').pop();
  const c=x.stops.map(z=>z[1]);
  return '<button class="swatch '+(chosen?'chosen':'')+'" aria-pressed="'+chosen+'"'+data('palette',i)+'><span class="sImg">'+lightRibbon(c,i)+'</span><span class="sName">'+esc(tag)+(chosen?ic('check',14,2.6):'')+'</span></button>'
 }).join('')+'</div>'
}
function layerChip(key,label,icon,color,on,caption){
 return '<div class="miniCard"><button class="miniLink"'+data('nav',key)+'>'+sym(icon,color)+'<span class="truncate"><strong>'+label+'</strong><small class="truncate">'+esc(caption)+'</small></span></button>'+toggle(label,!!on,'quick',key)+'</div>'
}
function overview(){
 const g=isMono(),d=S.doc,v=g?S.mono:d.values,j=floorPreset();
 const modes=g?'':heading('互动配色',button(S.editGradient?'收起渐变':'编辑渐变','editGradient',S.editGradient?'up':'palette','textBtn'))+paletteCards()+(S.editGradient?gradientEditor():'');
 const effects=heading('联动效果')+'<div class="quickGrid">'+
  layerChip('base','底光','base','#e0739f',j.brightness,j.brightness?floorName(j.mode)+' · '+j.brightness+'%':'关闭')+
  layerChip('key','按键','ripple','#5a81ed',v.touch_brightness,v.touch_brightness?(motionName('key')):'关闭')+
  layerChip('mouse','鼠标','mouse','#8b63dc',v.mouse_clicks&&v.mouse_brightness,v.mouse_clicks&&v.mouse_brightness?(motionName('mouse')):'关闭')+
  layerChip('music','音乐','music','#ec7650',v.music_brightness,v.music_brightness?(!g&&d.audio.style!=='native'?modeName(d.audio.style):v.music_mode==='spectrum'?'三频频谱':'中心扩散'):'关闭')+'</div>';
 return (isMapped()?mappedOverview():'')+modes+effects+heading('快捷场景')+
  '<div class="scenes">'+[['focus','专注','只响应键盘'],['game','键鼠联动','高亮响应'],['music','律动','跟随音乐'],['moon','夜间','舒适低亮']].map(([icn,t,d],i)=>'<button class="sceneBtn"'+data('scene',i)+'>'+ic(icn,18)+'<span>'+t+'<small>'+d+'</small></span></button>').join('')+'</div>'
}
function gradientEditor(){
 const arr=S.doc.values.gradient_stops;
 return heading('自定义渐变',button('添加色标','addStop','plus','textBtn',undefined,arr.length>=8),'中心 → 边缘')+card(
  '<div class="gradientPad"><div class="gradientBar" style="background:'+stopsCSS(arr)+'">'+arr.map(([pos,col],i)=>
    '<button title="第 '+(i+1)+' 个色标，位置 '+pos+'%" class="marker '+(i===S.stop?'markActive':'')+'"'+data('selectStop',i)+' style="left:'+pos+'%;background:'+hue(col)+'"></button>').join('')+'</div>'+
  '<div class="gradientBottom"><div class="hgroup">'+tint('色标颜色','values.gradient_stops.'+S.stop+'.1')+'</div><div class="hgroup">'+
  '<span class="small">位置</span>'+range('色标位置','values.gradient_stops.'+S.stop+'.0',arr[S.stop][0],S.stop?arr[S.stop-1][0]+1:0,S.stop<arr.length-1?arr[S.stop+1][0]-1:100,1,'%')+'<output data-out="values.gradient_stops.'+S.stop+'.0">'+arr[S.stop][0]+'%</output></div>'+
  iconBtn('移除当前色标','deleteStop','trash',undefined,arr.length<=2)+'</div></div>')
}
function musicPage(){
 const g=isMono(),v=g?S.mono:S.doc.values,a=S.doc.audio;
 let b=g||a.style==='native'?v.music_mode:a.style;
 const selection=g?{spectrum:'律动频谱',radial:'中心扩散'}:{spectrum:'三频频谱',radial:'中心扩散',...Object.fromEntries(S.boot.groups['律动'].map(([id,t])=>['fx_'+id,id==='diffuse'?'中心光环':id==='spectrum'?'定向频谱':t]))};
 return linkedLayers('律动')+heading('播放响应',button('模拟节拍','testBeat','play','textBtn'))+card(
 row('跟随系统播放',toggle('跟随系统播放',v.music_brightness>0,'quick','music'),'响应系统播放的声音，音乐图层可单独开关')+
 row('灯效',selectBox('律动类型',selection,g||a.style==='native'?b:'fx_'+b,'music','music'))+
 slide('律动亮度',vp('music_brightness'))+slide('灵敏度',vp('music_sensitivity'))+
 slide('变化速度',vp('music_speed'),50,200)+(['voice','voiceRgb','bars'].includes(b)?'':slide('扩散范围',vp('music_range'),0,100)))+
 (!g&&a.style!=='native'?group('细节参数',(isMapped()&&!S.generic.model.aux?'':choose('应用区域','audio.range',{all:'全部',key:'键区',ambient:'灯带'}))+
 (b==='spectrum'?choose('频谱方向','audio.direction',{up:'向上',down:'向下',both:'双向'}):'')+
 (['fireworks','kaleido','bars'].includes(b)?slide('光束数量','audio.arms',1,16,1,''):'')+
 (b==='kaleido'?slide('扭曲程度','audio.twist'):'')+
 (b==='fireworks'?bool('随机色相','audio.random'):'')+
 (['kaleido','spectrum','diffuse','fireworks'].includes(b)?slide('光幕宽度','audio.size'):'')+
 bool('独立音乐配色','audio.custom')+(a.custom?row('渐变三色',[0,1,2].map(i=>tint('颜色 '+(i+1),'audio.colors.'+i,false)).join('')):'')):'')+
 (isMade()&&S.boot.hivePrefs.music?group('来自 Hive',row('沿用官方音乐参数',button('套用参数','hiveMusic','load','btn pale'),'已读取本机 Hive 保存的颜色、灵敏度和音效类型')):'')
}
function layerTiles(){
 return '<div class="layersList">'+S.doc.layers.map((a,i)=>'<div class="layerBox '+(i===S.index?'current':'')+'"><button '+data('layer',i)+' class="layerLink">'+
 '<span class="layerMark" style="background:'+colorCSS(layerColors(a))+'">'+ic(isAsset(a)?'image':'layers',17)+'</span><span class="truncate">'+layerTitle(i)+
 '<small class="truncate">'+modeName(a.mode)+' · '+zoneNames[a.zone]+'</small></span></button>'+toggle('启用'+layerTitle(i),a.on,'layerOn',i)+'</div>').join('')+'</div>'
}
function catalogList(){
 let m=currentLayer().mode,query=(S.query||'').toLowerCase().trim();
 let groups=S.boot.groups,group=S.group||modeGroup(m),list=query?Object.values(groups).flat().filter(([k,t])=>(k+t).toLowerCase().includes(query)):groups[group];
 return '<div class="modeChips">'+Object.keys(groups).filter(t=>t!=='素材').map(t=>'<button '+data('filter',t)+' class="'+(group===t&&!query?'here':'')+'">'+t+'</button>').join('')+'</div>'+
 '<div class="modeList">'+(list.map(([id,t])=>'<button '+data('effect',id)+' class="'+(m===id?'here':'')+'">'+esc(t)+(m===id?ic('check',13):'')+'</button>').join('')||'<p>没有匹配的灯效</p>')+'</div>'
}
// Parameter visibility mirrors the light field of the selected effect.
// Run tools/check_controls.py when adding or changing procedural recipes.
const layerKnobs = {
 "angle": "advance arrow aurora ball bars beam bounce celestial charge cloud colorwave comet diagonal dna dots drift dual duo electric electro field fireworks flame flight flow fusion gradBreath gradient graffiti grid heart holiday juggle kaleido knight laser lava lissajous loop matrix meteor mist mood neon orbs particle pinwheel pixel prism rain rainbow refraction rings river rush saw shadows shuttle sine sineWalk snake spectrum spiral storm swirl voiceRgb vortex wander wave weave windmill zebra",
 "x": "advance arrow aurora ball bars beam bounce celestial center charge cloud colorwave comet diagonal diffuse dna dots drift dual duo electric electro field fireworks flame flight flow fusion gradBreath gradient graffiti grid halo heart holiday juggle kaleido knight laser lava lissajous loop matrix meteor mist mood neon orb orbs particle pinwheel pixel prism rain rainbow refraction rings river rush saw shadows shuttle sine sineWalk snake spectrum spiral storm swirl voiceRgb vortex wander water wave weave windmill zebra",
 "scale": "arrow aurora beam bloom celestial center cloud colorwave cross diagonal dna dots drift dual electric electro emission field flight flow fusion graffiti grid holiday kaleido keyRipple keyTrail laser lava loop matrix mist neon particle pixel prism rain rainbow rainbowTap refraction reverseRipple rings river rush saw shuttle sine spiral stars swirl voiceRgb vortex water wave weave zebra",
 "width": "arrow aurora ball beam bloom bounce celestial center comet cross diffuse dna dots electric emission field fireworks flight halo juggle kaleido keyRipple keyTrail knight laser lissajous loop matrix meteor neon orb orbs particle rain rainbowTap respond reverseRipple rings shadow shuttle sine sineWalk snake spectrum storm wander water windmill",
 "arms": "bars emission fireworks juggle kaleido pinwheel spiral vortex windmill",
 "speed": "advance arrow aurora ball bars beam blink bloom bounce breathe celestial center charge cloud colorwave comet confetti cross cycle diagonal dna dots drift dual duo electric electro emission field fireworks flame flicker flight flow fusion gradBreath graffiti grid halo heart holiday jitter juggle kaleido keyRipple keyTrail knight laser lava lissajous loop matrix meteor mist mood neon orb orbs particle pinwheel pixel press prism rain rainbow rainbowTap random refraction respond reverseRipple rgb rings river rush saw shadow shadows shuttle sine sineWalk snake spark spiral stars storm swirl twinkle voiceRgb vortex wander water wave weave windmill zebra",
 "reverse": "advance arrow aurora ball bars beam celestial center charge cloud colorwave comet confetti diagonal dna dots drift dual duo electric electro field fireworks flame flicker flight flow fusion graffiti grid halo holiday jitter juggle kaleido keyTrail knight laser lava lissajous loop matrix meteor mist mood neon orbs particle pinwheel pixel prism rain rainbow random refraction rgb rings river rush saw shadows shuttle sine sineWalk snake spark spiral stars storm swirl twinkle voiceRgb vortex wander water wave weave windmill zebra"
};
function hasKnob(mode,key){
 if(mode==='image')return key==='speed'||key==='reverse';
 return layerKnobs[key==='y'?'x':key].split(' ').includes(mode)
}
function spatialKnobs(id){
 if(id==='image')return slide('素材缩放',lp('zoom'),25,400)+slide('水平位置',lp('panx'))+slide('垂直位置',lp('pany'));
 const options=[['angle','方向',0,360,'°'],['x','水平中心'],['y','垂直中心'],['scale','图形比例'],['width','光带宽度'],['arms',id==='emission'?'光束数量':'数量',1,16,'']];
 return options.filter(([k])=>hasKnob(id,k)).map(([k,title,lo,hi,unit])=>slide(title,lp(k),lo,hi,1,unit)).join('')
}
function editLayer(){
 const a=currentLayer(),id=a.mode, group=modeGroup(id),isD=id==='paint',isText=['image','screen'].includes(id),animated=id!=='image'||S.boot.assets.some(asset=>asset.id===a.media&&asset.frames>1);
 const choicesA=Object.fromEntries(['单色','双色','自定义','跟随水波',...Object.keys(S.boot.palettes),'随机'].map(t=>[t,t==='跟随水波'?'跟随互动渐变':t]));
 const currentSource=isAsset(a)?id:'effects',contentType=S.layerSource||currentSource;
 const pending=contentType!==currentSource;
 const tabs=segment('本层内容',{effects:'灯效库',paint:'逐键上色',image:'图片与 GIF',screen:'屏幕取色'},contentType,'source');
 let count={'单色':1,'双色':2,'自定义':3}[a.scheme];
 let opt=!isText&&!isD?row('配色',mDots(layerColors(a).slice(0,4))+selectBox('灯效配色',choicesA,a.scheme,lp('scheme')))+
 (count?row('自定义颜色',Array.from({length:count},(_,i)=>tint('颜色 '+(i+1),lp('colors.'+i),false)).join('')):''):'';
 const setZone=choose('灯光区域',lp('zone'),zoneNames);
 const mr=a.zone==='custom'?'<div class="zoneTools">'+['WASD','方向键','数字区','功能键','全部','反选','清空'].map(t=>button(t,'zoneGroup','','btn mini thin',t)).join('')+'<small id="pickedCount">'+a.pixels.length+' 颗已选</small></div>':'';
 const paint=isD?'<div class="paintLine">'+tint('画笔颜色','paintColor',true,S.paintColor,'brush')+'<div>'+PAINT.map(c=>'<button aria-label="颜色 '+c+'" style="background:'+c+'"'+data('brush',c)+'></button>').join('')+'</div>'+button('填充选区','flood','','textBtn')+button('清空绘制','clearPaint','','textBtn danger')+'</div>':'';
 const zone=card(setZone+mr+paint);
 let adjust=card(slide('不透明度',lp('opacity'))+slide('灯效亮度',lp('amount'))+choices('混合模式',lp('blend'),blendNames)+opt+
   (animated&&hasKnob(id,'speed')?slide(id==='image'?'播放速率':'动画速度',lp('speed'),0,100,1,'%',id==='image'?'50% 为原速，0% 定格':''):'')+
   (animated&&hasKnob(id,'reverse')?bool('反向播放',lp('reverse')):'')+
   slide('饱和度',lp('saturation'),0,200)+(!isText&&!isD?slide('色相偏移',lp('hue'),0,360,1,'°'):''));
 const detail=spatialKnobs(id);
 return heading('灯效图层','<div class="hgroup">'+iconBtn('向下移动一层','moveLayer','down',-1,S.index===0)+iconBtn('向上移动一层','moveLayer','up',1,S.index===2)+button('重置本层','resetLayer','refresh','textBtn')+'</div>','由基础层向上叠加')+
 layerTiles()+heading('本层内容',tabs)+
 (contentType==='effects'?card('<div class="searchBox">'+ic('search',15)+'<input id="fxSearch" value="'+esc(S.query)+'" placeholder="搜索灯效" aria-label="搜索灯效" autocomplete="off"></div><div id="catalogList">'+catalogList()+'</div>','catalog'):
  contentType==='image'?mediaLibrary():contentType==='screen'?captureBanner(pending)+(pending?'':card(screenControls()+(S.boot.hivePrefs.movie?row('使用 Hive 电影参数',button('套用','moviePrefs','load','btn pale'),'使用本机保存的取色速度和亮度'):''),'formAfter')):
  pending?card(row('逐键上色',button('开始绘制','effect','paint','btn blue','paint'),'按住左键上色，右键擦除。可用撤销键恢复原效果。')):'')+
 (pending?note('浏览时保留「'+modeName(id)+'」。应用新内容后将替换'+layerTitle(S.index)+'的效果。'):
 heading(isD?'绘制与选区':'作用范围')+zone+
 (detail?subPair(heading('图层设置')+adjust,heading('细节参数')+card(detail)):heading('图层设置')+adjust)+
 (group==='律动'?note('音乐图层与独立律动可叠加。关闭本层后，该层停止分析。'):group==='指尖'?note('此层与键鼠互动效果叠加，触发由「键鼠互动」里的键盘、鼠标开关控制。'):''))
}
function screenControls(){
 return choices('取色范围','screen.region',{all:'主屏全画面',edge:'四周边缘',center:'中央区域',top:'上方区域',bottom:'下方区域'})+
 slide('更新频率','screen.rate',1,15,1,' 帧/秒')+slide('平滑过渡','screen.smooth')
}
function captureBanner(pending=false){
 const running=status().capturing;
 const op=running?(pending||!currentLayer().on||!currentLayer().opacity?button('应用到本层','assignTint','sync','btn pale'):button('停止取色','stopCapture','pause','btn stop')):button('启用取色','capture','play','btn blue');
 return card(row(running?'正在读取屏幕色块':'屏幕取色',op,
 '仅在本机处理主屏颜色，关闭面板即停止。每次启动都需要手动开启。',sym('sync','#527fea')))
}
function mediaLibrary(){
 return (S.boot.assets.length?heading('我的素材',button('导入素材','addMedia','plus','btn pale')):'')+
 (S.boot.assets.length?'<div class="assets">'+S.boot.assets.map(item=>'<div class="asset '+(currentLayer().mode==='image'&&currentLayer().media===item.id?'chosen':'')+'">'+
 '<button class="assetPick" '+data('mediaUse',item.id)+'><img alt="" src="data:image/png;base64,'+item.thumb+'"><span class="truncate">'+esc(item.name)+'<small>'+(item.frames>1?item.frames+' 帧 · '+styleNum(item.duration/1000)+' 秒'+(item.cut?' · 节选':''):'静态图片')+'</small></span></button>'+iconBtn('删除素材','discardMedia','trash',item.id)+'</div>').join('')+'</div>':
 card(row('把图片映射到键盘',button('导入素材','addMedia','load','btn pale'),'支持 PNG、JPG、WebP 和 GIF，动图最多 240 帧。',sym('image','#9a67e9'))))
}
function library(){
 const g=isMono(),arr=g?S.boot.monoList.map(x=>[x,null]):Object.entries(S.boot.library);
 let items=arr.filter(([name])=>!S.find||name.toLowerCase().includes(S.find.toLowerCase()));
 return '<div class="libraryTop"><div class="searchBox">'+ic('search',15)+'<input id="libSearch" autocomplete="off" value="'+esc(S.find)+'" aria-label="搜索方案" placeholder="搜索方案"></div>'+
 '<div class="hgroup">'+(g?'':button('导入','import','load','btn')+button('导出当前','export','save','btn'))+'</div></div>'+
 heading('我的方案','',arr.length+' 个')+
 '<div id="libraryGrid">'+(items.map(([name,d])=>{
  const v=d?.values,idle=d?.idle,active=g?S.lastProfile===name:eq(S.doc,d);
  const colors=v?v.gradient_stops.map(stop=>stop[1]):['#8998a8','#edeef5','#34383f'];
  return '<article class="preset '+(active?'active':'')+'"><button class="presetMain" title="应用方案" '+data('loadProfile',name)+'>'+
   '<div class="presetArt" style="--pal:'+colorCSS(colors)+';--tone:'+hue(idle?.color||'#b9bcc6')+'"><i></i><b></b>'+(active?'<span>'+ic('check',15,2.4)+'</span>':'')+'</div>'+
   '<strong class="truncate">'+esc(name)+'</strong><small class="truncate">'+(g?'G610 · 单色':(idle.brightness?floorName(idle.mode)+' '+idle.brightness+'%':'无底光')+
   ' · '+(v.touch_brightness?motionName('key',d):v.mouse_clicks?motionName('mouse',d):'静态')+(d.layers.some(x=>x.on)?' · 叠加层':''))+'</small></button>'+
   '<div class="presetTools">'+(active?'<span class="inUse">正在使用</span>':'<span class="inUse muted">点击上方应用</span>')+(g?'':iconBtn('重命名','rename','pen',name))+iconBtn('删除','deleteProfile','trash',name)+'</div></article>'
 }).join('')||'<p>没有匹配的方案。</p>')+'</div>'
}
function settings(){
 const g=isMono(),s=status(),a=S.boot.startup[S.device]||{};
 const st={blocked:'Windows 已禁用该启动项',repair:'快捷方式已变化，重新打开可修复',unavailable:'无法读取 Windows 启动项'};
 const describe=a.other?'耀感已有此设备的启动项，换用本软件时请先在耀感关闭该项。':st[a.state]||'登录 Windows 时仅启动普通权限的灯效后台。';
 return group('外观',row('外观模式',segment('外观模式',{light:'浅色',dark:'深色',auto:'跟随系统'},S.theme,'theme')))+
 (S.device==='generic'||isMapped()?'':group('控制与启动',
 row('开机自启动',toggle('开机自启动',a.state==='on','startup',null,a.state==='unavailable'),describe)+
 row('检测设备',button('重新检测','refresh','refresh','btn'),g?'G610 · USB':'MADE90 · 2.4G 接收器')))+
 (isMade()?group('当前灯效',
 row('从磁盘重新载入',button('重新载入','reload','refresh','btn'),'使用本软件的本地命令行修改后可在此刷新。')+
 row('恢复初始灯效',button('恢复','defaults','','btn stop'),'保留已保存的方案、素材和耀感的原始数据。')):'')+
 group('关于',row('光序 · LumaFlow',button('查看开源说明','credits','info','btn'),'Windows · 0.3.0　基于耀感灯控 2.0 的多品牌键盘灯控。'))+
 note('仅在本机运行。关闭窗口时，屏幕取色停止，已启动的其他灯效仍可继续。')
}
function body(reset=false){
 S.stop=Math.min(Math.max(0,S.stop),S.doc.values.gradient_stops.length-1);
 const fn={overview:overview,base:basePage,interact:interactPage,library:library,layers:editLayer,music:musicPage,settings:settings,generic:genericPage,alignment:calibrationPage}[S.page];
 html('#options',fn());showFloorArt();if(reset)$('#flow').scrollTop=0;
 Board.mask(isMapped()&&S.page==='alignment'?[S.generic.lamp]:paintMode()?(currentLayer().mode==='paint'?Object.keys(currentLayer().paint).map(Number):currentLayer().pixels):null)
}
function render(reset=false){nav();head();if(!$('#studio').hidden)lightingLevels();body(reset);pinPreview()}
