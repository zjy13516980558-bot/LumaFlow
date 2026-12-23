/* Local MADE90 base light controls, 2026-12-23, GPL-3.0. */
"use strict";
window.createMade90Base = function createMade90Base({api,get,update}){
  const $=selector=>document.querySelector(selector);
  const swatches=[{"label":"A · 紫藤花","stops":[[0,"#A28CFF"],[14,"#5652CC"],[31,"#272061"],[47,"#7947E5"],[61,"#E3B1FF"],[73,"#AC58FF"],[88,"#4A42BF"],[100,"#0F133D"]],"color":"#9A72FF"},{"label":"B · 薄荷绿","stops":[[0,"#5CFFCF"],[14,"#06B89F"],[31,"#034B66"],[47,"#03B69B"],[61,"#76FFB9"],[73,"#11C988"],[88,"#05666A"],[100,"#041735"]],"color":"#25E3AB"},{"label":"C · 冰川蓝","stops":[[0,"#8EDEFF"],[14,"#1689E9"],[31,"#10338B"],[47,"#117DDE"],[61,"#B4FCFF"],[73,"#25C7FF"],[88,"#125ABC"],[100,"#051534"]],"color":"#31D7FF"},{"label":"D · 樱花粉","stops":[[0,"#FFACC4"],[14,"#E95396"],[31,"#6A214E"],[47,"#D84384"],[61,"#FFBBDB"],[73,"#FF6DAE"],[88,"#A62B78"],[100,"#231341"]],"color":"#FF79AE"},{"label":"E · 琥珀金","stops":[[0,"#FFD267"],[14,"#EE8716"],[31,"#682F14"],[47,"#D17C1B"],[61,"#FFE79B"],[73,"#FFAC34"],[88,"#BA591A"],[100,"#221728"]],"color":"#FFAD42"},{"label":"F · 蓝白对照","stops":[[0,"#DBF1FF"],[12,"#041B41"],[27,"#010623"],[42,"#59B3F7"],[57,"#EAF9FB"],[74,"#3968F3"],[87,"#0D0AE6"],[100,"#09000A"]],"color":"#3CA8FF"}];
  let state=null,pending=null,writing=null,timer,revision=0;
  let reading=false,error=false,readError=false,saved=false,invalidHex=false;
  $('.preview-actions').insertAdjacentHTML('afterbegin','<button id="idleShortcut" type="button" title="打开底光调节"><span class="idle-dot" aria-hidden="true"></span><span id="idleShortLabel">底光调节</span><i aria-hidden="true">&#xE76C;</i></button>');
  $('#idleShortcut').onclick=()=>$('#idleNav').click();

  function idleView(){
    return `<div id="idlePanel">
      <div class="idle-mode-bar">
        <div><h2>底光模式</h2><p id="idleState" aria-live="polite">正在读取底光…</p></div>
        <div class="idle-modes" role="group" aria-label="底光模式">
          <button data-idle-mode="off">关闭</button><button data-idle-mode="solid">常亮</button><button data-idle-mode="breathe">呼吸</button>
        </div>
      </div>
      <div class="idle-palette">
        <div class="idle-heading">
          <strong id="idleColorTitle">底光颜色</strong>
          <button id="idleLink" role="switch" aria-checked="false" aria-describedby="idleInfo">随水波方案换色<span class="switch-track"></span></button>
        </div>
        <div class="idle-swatches" role="group" aria-label="六套底光配色">
          ${swatches.map(({label,color},i)=>`<button class="idle-choice" style="--sample:${color}" data-idle-index="${i}" aria-pressed="false" title="${label} ${color}"><span></span><b>${label.split(' · ')[0]}</b>${label.split(' · ')[1]}<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M2 7l3 3 7-7"/></svg></button>`).join('')}
        </div>
        <div class="idle-custom-row">
          <label class="idle-custom"><span>自定义</span><input type="color" id="idlePicker" aria-label="自定义底光颜色" title="打开取色器"></label>
          <input type="text" id="idleHex" maxlength="7" spellcheck="false" autocomplete="off" aria-label="底光十六进制色值" title="输入六位色值后按回车">
          <p id="idleInfo"></p>
        </div>
      </div>
      <div class="idle-parameters">
       ${[
         ['brightness','底光亮度',0,100,1],
         ['depth','呼吸幅度',0,50,1],
         ['period_seconds','呼吸周期',4,60,1],
         ['delay_seconds','左右时差',0,4,0.1]
       ].map(([key,label,min,max,step])=>`<div class="idle-slider" id="idleRow-${key}">
          <div><label for="idle-${key}">${label}</label><p id="idleHelp-${key}"></p></div>
          <div class="idle-range"><input type="range" data-idle-range="${key}" id="idle-${key}" min="${min}" max="${max}" step="${step}" aria-describedby="idleHelp-${key}"><output for="idle-${key}"></output></div>
       </div>`).join('')}
      </div>
      <div class="idle-bottom">
        <span id="idleNotice" role="status"></span>
        <button id="idleRetry" class="quiet" hidden>重试</button>
        <button id="idleDefault" class="quiet" type="button" title="只还原底光，水波保持不变">恢复冰蓝呼吸</button>
      </div>
    </div>`;
}
  function paint(){
    const panel=$('#idlePanel');
    if(!state){
      if(panel){
        $('#idleState').textContent=readError?'无法读取底光配置':'正在读取底光…';
        panel.querySelectorAll('button,input').forEach(el=>el.disabled=el.id!=='idleRetry');
        notice();
      }
      return;
    }
    const s=state, on=s.brightness!==0, mode=on?s.mode:'off', breathe=mode==='breathe';
    const label=on?(breathe?'呼吸':'常亮')+' '+s.brightness+'%':'已关闭';
    document.documentElement.style.setProperty('--idle-swatch',on?s.color:'#65728a');
    $('#idleShortLabel').textContent='底光 · '+label;
    $('#idleNav').title='底光 · '+label+'  '+s.color;
    if(!panel)return;
    panel.querySelectorAll('button,input').forEach(el=>el.disabled=false);
    const delta=breathe?Math.max(0,Math.min(s.depth,s.brightness-1,100-s.brightness)):0;
    const wave=findPair(get());
    const selected=swatches.findIndex(p=>p.color===s.color);
    const tone=selected===-1?'自定义':selected===5?'冰蓝':swatches[selected].label.split(' · ')[1];
    const warning=get().brightness===0?'整体亮度为 0，请在灯效总览调高亮度':s.color==='#000000'?'当前色值为黑色，选择其他颜色可点亮':null;
    const intensity=delta?(s.brightness-delta)+'% – '+(s.brightness+delta)+'%':s.brightness+'%';
    $('#idleState').textContent=on?(warning||tone+' · '+intensity+(delta?' · '+s.period_seconds+' 秒一轮':'')):'底光已关，水波保留。选常亮或呼吸恢复 '+s.last_brightness+'%';
    panel.querySelectorAll('[data-idle-mode]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.idleMode===mode)));
    $('#idleLink').setAttribute('aria-checked',String(s.follow_profile));
    $('#idleColorTitle').textContent=s.follow_profile?'底光与水波配色':'底光颜色';
    panel.querySelectorAll('.idle-choice').forEach((el,i)=>{
      el.setAttribute('aria-pressed',String(i===selected));
      el.title=swatches[i].label+(s.follow_profile?' · 同步切换底光和水波':' · 只切换底光');
    });
    $('#idlePicker').value=s.color;
    if(document.activeElement!==$('#idleHex'))$('#idleHex').value=s.color;
    for(const id of ['#idleHex','#idlePicker']){
      $(id).disabled=s.follow_profile;
    }
    $('#idleInfo').textContent=s.follow_profile?'点色卡会同步更换水波配色。关闭联动后可自定义底光。':'只更换底光，水波保持'+(wave?'「'+wave.label.split(' · ')[1]+'」':'原配色')+'。';
    const details={
      brightness:['%', '相对整体亮度，调到 0 只关底光'],
      depth:['%',breathe&&s.depth!==delta?'实际起伏 ±'+delta+'%，已限制在 1% 到 100% 之间':'以底光亮度为中心上下变化'],
      period_seconds:[' 秒','时间越长，呼吸越慢'],
      delay_seconds:[' 秒','0 为同步，调高后从左向右流动']
    };
    panel.querySelectorAll('[data-idle-range]').forEach(el=>{
      const k=el.dataset.idleRange;
      if(k==='delay_seconds')el.max=s.period_seconds/2;
      el.value=s[k];
      el.disabled=k!=='brightness'&&!breathe;
      el.closest('.idle-slider').classList.toggle('idle-inactive',el.disabled);
      el.style.setProperty('--pct',100*(s[k]-Number(el.min))/(Number(el.max)-Number(el.min))+'%');
      const v=(k==='depth'?'±':'')+s[k]+details[k][0];
      el.nextElementSibling.textContent=v;
      el.setAttribute('aria-valuetext',v);
      $('#idleHelp-'+k).textContent=details[k][1];
    });
    notice();
}
    function notice(){
    const tip=$('#idleNotice');
    if(!tip)return;
    const issue=error||readError;
    tip.classList.toggle('idle-warning',!!issue);
    tip.textContent=invalidHex?'请输入六位色值，例如 #3CA8FF':error?'保存未成功，请重试':readError?'读取失败，请检查底光配置':pending||writing?'正在保存…':saved?'底光已保存':'修改自动保存，键盘约 1 秒内更新';
    $('#idleRetry').hidden=!issue;
  }
  function findPair(values){
    const stops=JSON.stringify(values.gradient_stops).toUpperCase();
    return swatches.find(p=>JSON.stringify(p.stops)===stops);
  }
  function linkedColor(){
    const v=get();
    return findPair(v)?.color||v.gradient_stops[0][1].toUpperCase();
  }
  async function drain(){
    clearTimeout(timer);
    if(writing)return writing;
    if(!pending)return true;
    writing=(async()=>{
      while(pending){
        const patch=pending;pending=null;
        try{
          const result=await api.idle_save(patch);
          if(!pending)state=result;
          saved=true;error=false;
        }catch{
          pending={...patch,...pending};error=true;return false;
        }
      }
      return true;
    })();
    try{return await writing}
    finally{
      writing=null;paint();
      if(pending&&!error)drain();
    }
  }
  function change(patch,delay=0){
    if(!state)return;
    revision++;
    state={...state,...patch};
    if(state.brightness>0)state.last_brightness=state.brightness;
    pending={...pending,...patch};
    error=false;invalidHex=false;
    clearTimeout(timer);paint();
    if(delay)timer=setTimeout(drain,delay);else drain();
  }
  async function flush(){
    clearTimeout(timer);
    if(writing&&!await writing&&error)return false;
    if(pending)return await drain();
    return !error;
  }
  function sync(){
    if(state?.follow_profile&&state.color!==linkedColor())change({color:linkedColor()});
    else paint();
  }
  async function refresh(){
    if(reading||pending||writing||$('#idlePanel input:active,#idleHex:focus'))return;
    const token=revision;reading=true;
    try{
      const data=await api.idle_read();
      if(token!==revision)return;
      if(!state||readError||JSON.stringify(state)!==JSON.stringify(data)){
        const first=!state;
        state=data;readError=false;
        if(first)sync();else paint();
      }
    }catch{
      if(token===revision){readError=true;paint()}
    }finally{reading=false}
  }

  function bind(){
    const panel=$('#idlePanel');
    invalidHex=false;
    panel.querySelectorAll('[data-idle-mode]').forEach(b=>b.onclick=()=>{
      const mode=b.dataset.idleMode;
      change(mode==='off'?{brightness:0}:{mode,brightness:state.brightness||state.last_brightness});
    });
    $('#idleLink').onclick=()=>{
      const follow_profile=!state.follow_profile;
      change(follow_profile?{follow_profile,color:linkedColor()}:{follow_profile});
    };
    panel.querySelectorAll('.idle-choice').forEach((button,i)=>button.onclick=()=>{
      const {color,stops}=swatches[i];
      if(state.follow_profile){
        // Only change the global gradient. Preserve speed, range and input options.
        update({gradient_stops:stops.map(pair=>[...pair]),core:stops[0][1],edge:stops[stops.length-1][1]});
      }else change({color});
    });
    $('#idlePicker').oninput=e=>change({color:e.target.value.toUpperCase()},75);
    $('#idlePicker').onchange=()=>drain();
    const hex=$('#idleHex');
    function commit(){
      const v=hex.value.trim().replace(/^#/,'').toUpperCase();
      invalidHex=!/^[A-F0-9]{6}$/.test(v);
      if(invalidHex){
        hex.value=state.color;
        notice();
      }else{
        hex.value='#'+v;
        if(hex.value!==state.color)change({color:hex.value});else notice();
      }
    }
    hex.onfocus=()=>hex.select();
    hex.oninput=()=>{invalidHex=false;notice()};
    hex.onchange=commit;
    hex.onkeydown=e=>{
      if(e.key==='Enter'){e.preventDefault();hex.blur()}
      if(e.key==='Escape'){hex.value=state.color;hex.blur()}
    };
    panel.querySelectorAll('[data-idle-range]').forEach(el=>{
      el.oninput=()=>{
        const key=el.dataset.idleRange;
        const patch={[key]:Number(el.value)};
        if(key==='period_seconds'&&state.delay_seconds>patch[key]/2)
          patch.delay_seconds=patch[key]/2;
        change(patch,65);
      };
      el.onchange=()=>drain();
      el.onpointerup=()=>drain();
    });
    $('#idleDefault').onclick=()=>change({mode:'breathe',color:'#3CA8FF',brightness:22,depth:6,period_seconds:8,delay_seconds:1.2,follow_profile:false});
    $('#idleRetry').onclick=async()=>{if(error)await drain();else await refresh()};
    paint();
  }
  return {html:idleView,bind,load:refresh,refresh,sync,flush};
};
