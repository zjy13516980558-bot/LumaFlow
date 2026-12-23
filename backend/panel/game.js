/* Local MADE90 game mode. The native panel is the authority on actual state. */
window.createMade90Game = function({api,setRunning,waitForSave,message,profileBusy,syncLive}){
  const $=s=>document.querySelector(s);
  const toggle=$('#gameToggle'), status=$('#gameStatus'), note=$('#gameNotice');
  const scene=$('[data-scene="1"]');
  if(scene)scene.title='快捷场景只调整灯效。需要管理员权限时请使用左下角的游戏模式开关。';
  let current=null, changing=false, pendingMode=false, polling=false, version=0, clearNotice;
  const busy=()=>changing||!!current?.switching;
  function display(){
    const enabled=!!current?.game;
    const pending=busy();
    toggle.disabled=!current||pending;
    toggle.setAttribute('aria-busy',String(pending));
    toggle.setAttribute('aria-checked',String(enabled));
    status.textContent=changing?(pendingMode?'等待授权或连接…':'恢复普通权限…'):
      pending?'正在切换…':!current?'读取状态失败':enabled?'已开 · 管理员权限':current.running?'已关 · 普通权限':'已关 · 灯控未启动';
    toggle.title=enabled?'关闭游戏模式，恢复普通权限并继续灯效':'请求 Windows 管理员授权，让游戏中的按键和点击也能触发水波。不更改配色和自启动。';
    $('#service').inert=pending;
    if($('#stopBtn'))$('#stopBtn').inert=pending;
    document.querySelector('[data-win="close"]').disabled=changing;
    if(current&&!pending){
      if($('#service').classList.contains('online')!==!!current.running)setRunning(current.running);
    }
  }
  function show(text,bad){
    message(text,bad);
    clearTimeout(clearNotice);
    note.textContent=text;
    note.classList.toggle('game-warning',bad);
    note.hidden=!bad;
    if(bad)clearNotice=setTimeout(()=>{note.hidden=true},7500);
  }
  async function refresh(){
    if(changing||polling||document.hidden)return;
    const token=version;
    polling=true;
    try{
      const state=await api.game_status();
      if(token===version&&!changing){current=state;display()}
    }catch{
      if(token===version&&!changing){current=null;display()}
    }finally{polling=false}
  }
  toggle.onclick=async()=>{
    if(!current||busy())return;
    if(profileBusy()){show('请等方案应用完成',true);return}
    pendingMode=!current.game;
    changing=true;version++;
    note.hidden=true;display();
    try{
      if(!await waitForSave()){show('设置还在保存，请稍后再试',true);return}
      message(pendingMode?'请在 Windows 提示中确认启动游戏灯控':'正在恢复普通权限…');
      const result=await api.set_game_mode(pendingMode);
      current=result;
      if(result.ok&&result.running)syncLive();
      const cancel=result.message?.startsWith('已取消');
      show(result.message||'灯控状态已更新',!result.ok&&!cancel);
    }catch{
      show('未能完成切换，正在核对后台状态',true);
    }finally{
      changing=false;version++;display();refresh();
    }
  };
  window.addEventListener('focus',refresh);
  document.addEventListener('visibilitychange',refresh);
  setInterval(refresh,2200);
  refresh();
  return {busy,refresh};
};
