const {chromium}=require('playwright'),fs=require('node:fs'),p=require('node:path'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process'),{createInterface}=require('node:readline'),{pathToFileURL}=require('node:url');
const isPreview=process.argv.includes('preview');
const py=spawn(process.env.LUMAFLOW_PYTHON||p.resolve('venv/Scripts/python.exe'),['-B','tools/offline.py',...(isPreview?['--preview']:[])],{stdio:['pipe','pipe','inherit'],windowsHide:true});
const wait=[];let errs=[];
createInterface({input:py.stdout}).on('line',line=>{const cb=wait.shift();try {const r=JSON.parse(line);cb?.(r)}catch(ex){console.log(line);process.exitCode=1}});
const call=(op,payload={})=>new Promise(resolve=>{wait.push(resolve);py.stdin.write(JSON.stringify([op,payload])+'\n')});
let browser;
async function main(){
 const ok=await call('status');assert.ok(ok.ok);
 browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});
 const page=await browser.newPage({viewport:{width:1248,height:866},deviceScaleFactor:1});
 page.setDefaultTimeout(4200);
 page.on('pageerror',e=>{errs.push(e.message);console.log('Page error',e.message)});
 page.on('console',msg=>{if(msg.type()==='error')console.log('console',msg.text())});
 await page.route(/^https?:/,route=>route.abort());
 let nativeLinks=null;
 const outputs=[];
 await page.exposeFunction('editorCall',async(op,arg)=>{
   if(op==='output')outputs.push(arg.op);
   const r=await call(op,arg);if(!r.ok)errs.push(op+':'+r.message);
   if(r.ok&&op==='status'&&nativeLinks){
     r.result.connected=nativeLinks[0];r.result.mono.present=nativeLinks[1]
   }
   return r
 });
 await page.addInitScript(()=>{window.pywebview={api:{rpc:(op,p)=>window.editorCall(op,p)}}});
 await page.goto(pathToFileURL(p.resolve('preview/panel.html')).href);
 await page.waitForTimeout(540);
 const shot=async name=>{await page.waitForTimeout(180);await page.screenshot({path:p.resolve('preview',name+'.png')})};
 const check=async name=>{
   const issues=await page.evaluate(()=>Array.from(document.querySelectorAll('button:not(.truncate),.row,.seg,section,.miniCard,.motionTile,.tileLabel,.inputBar,.sceneBtn,.sideAction,.swatch,.title,.main,.desc,.hgroup,.rid,.layerBox,.gradientBottom')).filter(e=>e.offsetWidth>0&&e.scrollWidth>e.clientWidth+3&&e.getBoundingClientRect().width>0&&!e.classList.contains('truncate')).slice(0,10).map(e=>[e.className,e.innerText.slice(0,26),e.scrollWidth-e.clientWidth]));
   if(issues.length){console.log('Overflow',name,JSON.stringify(issues));errs.push('Overflow '+name)}
 };
 const click=async (doName,n)=>page.locator('[data-do="'+doName+'"]'+(n!=null?'[data-n="'+n+'"]':'')).first().click();
 const nav=async name=>click('nav',name);
 const size=async(w,h)=>{await page.setViewportSize({width:w,height:h});await page.waitForTimeout(90)};
 await shot('home');
 console.log('Startup',await page.locator('#startup').isVisible(),(await page.locator('#startup').innerText()).slice(0,150));
 await page.locator('#startup').waitFor({state:'hidden'});
 await check('home');
 if(process.argv.includes('menu')||process.argv.includes('all')){
   const optionIds=()=>page.locator('#popup .menuOpt').evaluateAll(nodes=>nodes.map(b=>b.dataset.n));
   const expectMenu=async (made,mono,ids)=>{
     nativeLinks=[made,mono];
     await page.evaluate(()=>window.dispatchEvent(new Event('focus')));
     await page.waitForFunction(([m,g])=>!S.reading&&editorStatus().connected===m&&editorStatus().mono.present===g,nativeLinks);
     assert.ok(await page.locator('#popup').isVisible());
     assert.deepEqual(await optionIds(),[...ids,'generic']);
     await check('device menu')
   };
   nativeLinks=[true,false];
   await click('device');
   await page.waitForFunction(()=>!S.reading&&editorStatus().mono.present===false);
   assert.deepEqual(await optionIds(),['made90','generic']);
   await shot('menu-made90');
   await expectMenu(true,true,['made90','g610']);
   await expectMenu(false,true,['g610']);
   await expectMenu(false,false,[]);
   await expectMenu(true,null,['made90']);
   await click('switchDevice','generic');
   await page.waitForFunction(()=>S.device==='generic'&&!S.generic.scanning);
   assert.equal(await page.locator('#flow [data-do="switchDevice"][data-n="g610"]').count(),0);
   await click('device');
   await expectMenu(true,true,['made90','g610']);
   assert.equal(await page.locator('#flow [data-do="switchDevice"][data-n="g610"]').count(),1);
   await expectMenu(true,false,['made90']);
   assert.equal(await page.locator('#flow [data-do="switchDevice"][data-n="g610"]').count(),0);
   await page.locator('#popup [data-n="made90"]').click();
   await page.waitForFunction(()=>S.device==='made90'&&S.page==='overview');
   nativeLinks=null;
   console.log('Keyboard menu and device hub: connected, unplugged and unavailable');
   if(process.argv.includes('menu'))return
 }
 if(process.argv.includes('views')){
   await click('power');await page.locator('#confirm').click();await page.waitForFunction(()=>editorStatus().owner==='normal'&&!S.busy);
   await nav('interact');await page.waitForTimeout(3500);await click('motion','echo');await page.waitForTimeout(580);await shot('gestures');await check('gestures');
   await page.locator('[data-do="channel"][data-key="mouse"]').click();await shot('mouse');await check('mouse');
   await size(750,540);await shot('little');await check('small');
   await size(1248,866);await nav('overview');await shot('overview');await nav('layers');await shot('layers');await nav('settings');await shot('settings');
   await page.locator('[data-do="theme"][data-key="dark"]').click();await nav('interact');await click('motion','petals');await shot('dark');return
 }
 if(process.argv.includes('quick')){await click('keycap');await shot('white');await click('keycap');await nav('layers');await shot('layers');await nav('library');await shot('library');await nav('overview');await size(800,600);await shot('small');await check('small');return}
 const flush=async()=>await page.evaluate(()=>flush());
 const path=async p=>page.evaluate(field=>value(field),p);
 const action=async (a,n)=>{await click(a,n);await page.waitForTimeout(130)};
 const option=async (a,n,k)=>page.locator('[data-do="'+a+'"][data-n="'+n+'"][data-key="'+k+'"]').first().click();
 const checkpoint=async (label)=>{await flush();console.log(label,await page.locator('#saveHint').textContent())};
 assert.deepEqual(outputs,[],'opening the panel must not switch renderers');
 await click('power');await page.locator('#confirm').click();
 await page.waitForFunction(()=>editorStatus().owner==='normal'&&!S.busy);
 assert.deepEqual(outputs,['take'],'ordinary takeover never requests elevation');
 await click('power');await page.waitForFunction(()=>editorStatus().owner==='off'&&!S.busy);
 await click('power');await page.waitForFunction(()=>editorStatus().owner==='normal'&&!S.busy);
 assert.deepEqual(outputs,['take','stop','start']);
 await click('game');
 await page.waitForFunction(()=>editorStatus().owner==='game'&&!S.busy);
 assert.deepEqual(outputs,['take','stop','start','on']);
 console.log('Permissions: launch, regular takeover, stop, start, explicit game mode');
 await shot('active');
 if(process.argv.includes('luma')){
   const waitFor=(f)=>page.waitForFunction(f);
   const tile=async id=>{await page.locator('.floorTile[data-key="'+id+'"]').click();await flush()};
   await nav('base');
   assert.equal(await page.locator('button.floorTile').count(),10);
   assert.ok((await call('test-external',{mode:'comets'})).ok);
   await page.waitForFunction(()=>S.doc.idle.mode==='comets'&&document.querySelector('.floorTile.selected')?.dataset.key==='comets');
   assert.equal(await page.locator('#saveHint').textContent(),'已同步');
   for(const name of ['solid','tide','aurora','starlit','pond','heartbeat','dawn','comets','mist','breathe']){
     await tile(name);assert.equal(await path('idle.mode'),name);await check(name)
   }
   await tile('aurora');await click('toggle','idle.auto_accent');await flush();
   await page.locator('#flow').evaluate(el=>el.scrollTop=0);await page.waitForTimeout(640);await shot('floors');
   const native=await page.evaluate(()=>JSON.stringify(S.doc));
   await nav('generic');await waitFor(()=>S.device==='generic'&&!S.generic.scanning);
   await check('devices');await shot('devices');
   await click('tryLayout','ansi80');await waitFor(()=>S.device==='mapped');
   await check('TKL');await shot('mapped80');
   assert.equal(await page.evaluate(()=>S.generic.model.assigned),87);
   await nav('interact');await click('motion','petals');await flush();
   await page.locator('[data-do="channel"][data-key="mouse"]').click();await click('motion','return');await flush();
   assert.equal(await path('interaction.mouse'),'return');
   await click('testMouse');await page.waitForTimeout(380);await shot('mappedWave');await check('mappedWave');
   await nav('alignment');await check('calibration');
   await click('listen');await page.keyboard.press('KeyL');await waitFor(()=>S.generic.draft?.edit.keys[0]===15);
   await click('saveCalibration');await waitFor(()=>!S.generic.draft);
   assert.equal(await page.evaluate(()=>S.generic.model.lamps[0].usage),15);
   await click('lampStep','-1');await click('resetCalibration');await waitFor(()=>S.generic.draft!==null);
   await click('saveCalibration');await waitFor(()=>!S.generic.draft);
   assert.equal(await page.evaluate(()=>S.generic.model.lamps[0].usage),41);
   await page.locator('input[aria-label="x 坐标"]').fill('29.5');await page.keyboard.press('Tab');
   await waitFor(()=>S.generic.draft?.lamps[0].x_mm===29.5);
   await click('discardCalibration');await waitFor(()=>!S.generic.draft);
   await page.locator('#flow').evaluate(el=>el.scrollTop=0);await shot('align');
   await page.locator('select[aria-label="灯珠顺序"]').selectOption('snake');
   await waitFor(()=>S.generic.draft?.edit.order==='snake');
   await click('discardCalibration');await waitFor(()=>!S.generic.draft);
   await nav('overview');await click('copyPreset');await flush();assert.equal(await path('interaction.mouse'),'native');
   await nav('music');await click('quick','music');await flush();await click('testBeat');await check('mappedMusic');
   await nav('base');await tile('starlit');await check('mappedStars');
   await nav('generic');await waitFor(()=>S.device==='generic');
   for(const t of ['ansi60','ansi65','ansi75','ansi96','ansi100','iso60','iso65','iso75','iso80','iso96','ansi98','iso98','iso100','pad']){
     if(t.startsWith('ansi')&&t!=='ansi98')await click('tryLayout',t);
     else{await page.locator('[aria-label="选择演示配列"]').selectOption(t);await click('tryMore')}
     await waitFor(()=>S.device==='mapped');
     assert.equal(await page.evaluate(()=>S.generic.model.template),t);
     await nav('interact');await click('testKey');await check(t);
     if(t==='iso100'){await page.waitForTimeout(200);await shot('iso')}
     await nav('generic');await waitFor(()=>S.device==='generic');
   }
   for(const [w,h] of [[750,540],[800,600],[920,650],[1024,690],[1130,790],[1248,866],[1440,950]]){
     await size(w,h);await check('hub '+w);
     await click('tryLayout','ansi100');await waitFor(()=>S.device==='mapped');
     for(const view of ['overview','interact','alignment','base','music','settings']){
       await nav(view);await check('mapped '+view+' '+w);
       if(w===750&&['alignment','base','overview'].includes(view))await shot('mini'+view)
     }
     await nav('generic');await waitFor(()=>S.device==='generic');
   }
   await size(1248,866);
   await click('switchDevice','g610');await waitFor(()=>S.device==='g610');
   await nav('interact');await page.locator('[data-do="channel"][data-key="key"]').click();await click('motion','spiral');await flush();
   assert.equal(await path('key_style'),'spiral');
   await nav('base');await tile('pond');assert.equal(await path('idle_mode'),'pond');
   await page.locator('input[data-field="idle_brightness"]').press('End');await flush();
   await check('mono');await shot('monoPond');
   await nav('generic');await waitFor(()=>S.device==='generic');await click('switchDevice','made90');await waitFor(()=>S.device==='made90');
   assert.equal(await page.evaluate(()=>JSON.stringify(S.doc)),native);
   console.log('LumaFlow UI • 10 floors, 15 layouts, 7 viewport sizes, bind, coordinates, reset, G610, native isolation');
   return
 }
 if(isPreview){
   await size(1248,970);
   if(process.argv.includes('release')){
     await page.waitForTimeout(3550);
     await page.mouse.move(716,66);
     await nav('base');
     await page.locator('.floorTile[data-key="aurora"]').click();
     await flush();await page.mouse.move(720,67);
     await page.locator('#flow').evaluate(el=>el.scrollTop=0);
     await shot('floorGuide');
     await nav('generic');await page.waitForFunction(()=>S.device==='generic'&&!S.generic.scanning);
     await click('tryLayout','ansi80');await page.waitForFunction(()=>S.device==='mapped');
     await nav('interact');await click('motion','echo');await flush();await page.mouse.move(700,64);
     await page.waitForTimeout(490);await shot('mapGuide');
     await nav('alignment');await page.mouse.move(700,64);await shot('calGuide');
     await nav('generic');await page.waitForFunction(()=>S.device==='generic');
     await click('switchDevice','made90');await page.waitForFunction(()=>S.device==='made90');await nav('base');
     await page.locator('.floorTile[data-key="breathe"]').click();await flush();await nav('overview');
     await page.mouse.move(680,65);await shot('overview');
     await nav('interact');await click('motion','echo');await page.mouse.move(680,65);await page.waitForTimeout(540);await shot('wave');
     return
   }
   await size(1248,970);await page.waitForTimeout(3500);
   await shot('overview');await nav('interact');await click('motion','echo');await page.waitForTimeout(710);await shot('wave');
   await page.locator('[data-do="channel"][data-key="mouse"]').click();
   await click('motion','follow');await page.waitForTimeout(700);await shot('ripple');
   await nav('layers');await page.waitForTimeout(2200);await shot('editor');
   return
 }
 await click('game');await page.waitForFunction(()=>editorStatus().owner==='normal'); await action('game');await page.waitForFunction(()=>editorStatus().owner==='game');
 await click('hive');await page.locator('#confirm').click();await page.waitForFunction(()=>editorStatus().paused===true);
 await action('hive');await page.waitForFunction(()=>!editorStatus().paused&&editorStatus().owner==='game');
 await action('palette',0);await checkpoint('violet');assert.equal(await path('idle.color'),'#9A72FF');
 await click('undo');await flush();assert.equal(await path('idle.color'),'#FF79AE');
 await click('redo');await flush();assert.equal(await path('idle.color'),'#9A72FF');
 await click('quick','mouse');await flush();assert.equal(await path('values.mouse_clicks'),false);
 await click('quick','mouse');await flush();assert.equal(await path('values.mouse_clicks'),true);
 await nav('base');
 await page.locator('[data-do="idleMode"][data-key="solid"]').click();
 await flush();assert.equal(await path('idle.mode'),'solid');
 await page.locator('[data-do="idleMode"][data-key="breathe"]').click();
 await page.locator('input[data-field="idle.brightness"]').press('Home');
 await flush();assert.equal(await path('idle.brightness'),0);
 await page.locator('[data-do="idleMode"][data-key="breathe"]').click();
 await flush();assert.ok(await path('idle.brightness')>0);
 await page.locator('#flow').evaluate(el=>el.scrollTop=el.scrollHeight);
 await shot('pinned');
 await nav('overview');await click('editGradient');await click('deleteStop');await flush();assert.equal((await path('values.gradient_stops')).length,7);
 await click('addStop');await flush();assert.equal((await path('values.gradient_stops')).length,8);
 await nav('interact');
 const tab=async (name,key)=>page.locator('[data-do="'+name+'"][data-key="'+key+'"]').click();
 assert.equal(await page.locator('button.motionTile').count(),9);
 await check('interaction initial');
 const savedLayers=JSON.stringify(await path('layers'));
 for (const name of ['echo','return','petals','diamond','spiral','embers']){
   await click('motion',name);await flush();
   assert.equal(await path('interaction.key'),name);
   assert.equal(await path('interaction.mouse'),'native');
   assert.equal(await page.locator('.motionTile.selected').getAttribute('data-n'),name)
 }
 await click('motion','heat');await flush();assert.equal(await path('values.warm_touch'),true);
 await click('motion','echo');await flush();assert.equal(await path('values.warm_touch'),false);
 await tab('channel','mouse');await click('motion','follow');await flush();
 assert.equal(await path('interaction.mouse'),'follow');
 assert.equal(await path('values.mouse_brightness'),95);
 await option('seg','values.mouse_color_mode','custom');await flush();assert.equal(await path('values.mouse_color_mode'),'custom');
 await click('motion','petals');await flush();assert.equal(await path('interaction.mouse'),'petals');
 assert.equal(await path('interaction.key'),'echo');
 assert.equal(JSON.stringify(await path('layers')),savedLayers);
 await click('undo');await flush();assert.equal(await path('interaction.mouse'),'follow');
 await click('redo');await flush();assert.equal(await path('interaction.mouse'),'petals');
 await nav('overview');await nav('key');assert.equal(await page.locator('.motionTile.selected').getAttribute('data-n'),'echo');
 await click('toGradient');await click('palette',1);await flush();
 assert.equal(await path('interaction.key'),'echo');assert.equal(await path('idle.color'),'#25E3AB');
 await nav('overview');await nav('mouse');assert.equal(await page.locator('.motionTile.selected').getAttribute('data-n'),'petals');
 await nav('music');await page.locator('[data-type="music"]').selectOption('fx_kaleido');await flush();assert.equal(await path('audio.style'),'kaleido');await action('testBeat');
 await shot('beat');
 await nav('layers');await click('filter','基础');await click('effect','solid');await flush();
 for(const key of ['width','arms','scale','angle','speed','x','y'])assert.equal(await page.locator('[data-field="layers.0.'+key+'"]').count(),0);
 await click('filter','指尖');await click('effect','emission');await flush();
 assert.equal(await page.locator('[data-field="layers.0.arms"]').count(),1);
 assert.equal(await page.locator('[data-field="layers.0.angle"]').count(),0);
 await click('filter','自然');await click('effect','aurora');await flush();
 assert.ok(await path('layers.0.on'));await click('layer',1);await click('filter','指尖');await click('effect','bloom');await flush();
 await click('layer',2);
 const beforeBrowse=JSON.stringify(await path('layers'));
 await tab('source','image');
 assert.equal(await page.locator('[data-do="addMedia"]').count(),1);
 await tab('source','screen');
 assert.equal(await page.locator('[data-do="capture"]').count(),1);
 await tab('source','paint');assert.equal(JSON.stringify(await path('layers')),beforeBrowse);
 await click('effect','paint');await flush();
 await page.locator('#flow').evaluate(el=>el.scrollTop=el.scrollHeight);await shot('paint');
 const bounds=await page.locator('#board').boundingBox();
 await page.mouse.move(bounds.x+bounds.width*.275,bounds.y+bounds.height*.50);
 await page.mouse.down();await page.mouse.move(bounds.x+bounds.width*.455,bounds.y+bounds.height*.45,{steps:11});await page.mouse.up();
 await flush();assert.ok(Object.keys(await path('layers.2.paint')).length>=2);
 await tab('source','effects');await action('filter','流动');await click('effect','arrow');await flush();assert.equal(await path('layers.2.mode'),'arrow');
 await option('seg','layers.2.zone','custom');await click('zoneGroup','WASD');await flush();assert.equal((await path('layers.2.pixels')).length,4);
 await shot('custom');await click('moveLayer',-1);await flush();assert.equal(await path('layers.1.mode'),'arrow');
 await click('layerOn',1);await flush();await tab('source','screen');await click('capture');await page.locator('#confirm').click();
 await page.waitForFunction(()=>editorStatus().capturing);await click('stopCapture');await page.waitForFunction(()=>!editorStatus().capturing);
 await nav('settings');
 assert.equal(await page.locator('button[data-do="hive"]').count(),1);
 assert.equal(await page.locator('button[data-do="game"]').count(),1);
 assert.equal(await page.locator('button[data-do="import"]').count(),0);
 await page.locator('[data-do="theme"][data-key="dark"]').click();
 await nav('overview');await shot('night');await click('saveProfile');await page.fill('#entry','临时回归 <测试>');await page.click('#confirm');await page.waitForFunction(()=>Object.hasOwn(S.boot.library,'临时回归 <测试>'));
 await nav('library');await click('rename','临时回归 <测试>');await page.fill('#entry','新方案');await page.click('#confirm');await page.waitForFunction(()=>Object.hasOwn(S.boot.library,'新方案'));
 await click('deleteProfile','新方案');await page.click('#confirm');await page.waitForFunction(()=>!Object.hasOwn(S.boot.library,'新方案'));
 await click('loadProfile','D · 樱花粉');await page.waitForFunction(()=>S.page==='overview');assert.equal(await path('idle.color'),'#FF79AE');
 await nav('settings');await page.locator('[data-do="theme"][data-key="light"]').click();
 await click('device');await click('switchDevice','g610');await page.waitForFunction(()=>S.device==='g610');await shot('g610');
 await nav('base');await option('seg','extra_leds','steady');await flush();assert.equal(await path('extra_leds'),'steady');
 await click('device');await click('switchDevice','generic');await page.waitForFunction(()=>S.device==='generic');
 await click('device');await click('switchDevice','made90');await page.waitForFunction(()=>S.device==='made90');
 for(const [w,h] of [[750,540],[800,600],[920,650],[1024,690],[1130,790],[1248,866],[1440,950]]){
  await size(w,h);
  for(const view of ['overview','interact','layers','base','music','library','settings']){
    await nav(view);await check(view+' '+w);if(view==='interact'){await tab('channel','key');await check('Keyboard '+w);await tab('channel','mouse');await check('Mouse '+w)}
    if(w===750&&view==='layers'){await page.locator('#flow').evaluate(el=>el.scrollTop=el.scrollHeight);await shot('smallLayers')}
  }
 }
 console.log('Completed all UI flows');
}
main().then(()=>{if(errs.length)throw Error(JSON.stringify(errs));console.log('UI PASS')}).catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{if(browser)await browser.close();py.stdin.end('["stop-test",{}]\n')})
