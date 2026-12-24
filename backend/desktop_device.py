"""UI-side ownership transitions. No game integration, OS policy changes or firmware writes."""
from pathlib import Path
import os,sys,time,subprocess,threading
from shared import game_signals as sig
from made90_game import GameController,until
from made90_panel import _native_owner
from made90_effect import read_geometry
from made90_ipc import FrameBus
from desktop_runtime import hive_sync_active
import scene_store as store
import made90_startup
from lighting_studio import detected

HIVE=Path(os.environ.get('ProgramW6432',os.environ.get('ProgramFiles','C:/Program Files')))/'MelGeek Hive'/'MelGeek Hive.exe'
OTHER=('original','originalGame','previous','previousGame')
def owner():
    if not sig.running():return 'off'
    if sig.game_on():return 'game'
    if sig.exists(sig.OWNED):return 'normal'
    if sig.exists(sig.PREVIOUS_GAME,signaled=True) or sig.exists(sig.V1_GAME,signaled=True):return 'previousGame'
    if sig.exists(sig.PREVIOUS_NORMAL) or sig.exists(sig.V1_NORMAL):return 'previous'
    return 'originalGame' if sig.exists(sig.LEGACY,signaled=True) else 'original'

class Device:
    def __init__(self):
        self.ctrl=GameController(_native_owner)
        self.bus=FrameBus()
        self.lock=threading.Lock()
        self.chip,self.lamps=read_geometry()
        self.last=0
        self.connected=False
    def snapshot(self,scan=False):
        if scan or time.monotonic()-self.last>3:
            self.connected=detected('made90')
            self.last=time.monotonic()
        state=owner()
        return dict(owner=state,busy=sig.exists(sig.BUSY) or self.lock.locked(),hive=HIVE.is_file(),
                    paused=store.paused(),sync=hive_sync_active(self.chip),connected=self.connected,
                    status=self.bus.read('')['state'])
    def _ready(self,wanted='live',timeout=4.0):
        return until(lambda:self.bus.read('')['state']==wanted,timeout)
    def _handoff(self,state,launch):
        if launch and not HIVE.is_file():raise ValueError('未找到 MelGeek Hive，请先安装官方客户端')
        if state in OTHER:raise ValueError('请先切换控制，或在原面板中停止灯效')
        already=store.paused()
        store.set_pause(True)
        if state!='off' and not self._ready('hive'):
            store.set_pause(already)
            raise ValueError('暂未确认键盘已释放，稍后重试')
        if launch:
            try:
                # Starting the official desktop app is the only external action.
                os.startfile(str(HIVE))
            except OSError:
                store.set_pause(already)
                raise ValueError('Hive 未能启动，已撤销本次交接')
        return '键盘已交给 Hive。使用完毕后，可切回本软件'
    def _normal(self,state,take):
        if state in OTHER and not take:raise ValueError('当前由原版本控制，请先确认切换')
        path=self.ctrl._normal_file()
        if not path.is_file():raise ValueError('请检查灯效后台')
        with sig.create(sig.BUSY):
            if state in OTHER:self.ctrl._release()
            store.set_pause(False)
            self.ctrl._normal()
        if hive_sync_active(self.chip):return '已请求接回。请关闭 Hive 的同步灯效，随后自动接回'
        if not self._ready():return '已启动，等待 2.4G 接收器确认'
        return '键盘已连接本软件'
    def change(self,action):
        if not self.lock.acquire(False):raise ValueError('正在交接，请稍后')
        try:
            # A last line of defence for command-line or legacy entry points.
            # The desktop launcher normally reduces privileges before boot.
            if sig.elevated():raise ValueError('当前进程权限过高，已停止本次操作。请从解压目录打开 LumaFlow.exe')
            state=owner()
            if action in ('handoff','pause'):return self._handoff(state,action=='handoff')
            if action=='stop':
                if state in OTHER:raise ValueError('另一版本正在运行，请在原面板中停止灯效')
                with sig.create(sig.BUSY):
                    if state!='off':self.ctrl._release()
                    store.set_pause(False)
                return '已停止本软件的灯效'
            if action not in ('start','take','on','off','takeGame'):raise ValueError('不支持此操作')
            if action=='off' and state!='game':return '本软件未开启游戏模式'
            if action!='off' and not detected('made90'):raise ValueError('请连接 MADE90 2.4G 接收器')
            if action in ('start','take'):
                return self._normal(state,action=='take')
            if state in OTHER and action!='takeGame':raise ValueError('请先确认切换到新版')
            if action!='off' and (store.paused() or hive_sync_active(self.chip)):raise ValueError('请先从 Hive 切回本软件')
            result=self.ctrl.change(action!='off')
            if not result['ok']:raise ValueError(result['message'])
            return result['message']
        finally:self.lock.release()

def startup(device,enabled=None):
    import g610_startup
    mod=made90_startup if device=='made90' else g610_startup
    old=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup'/(device.upper()+' Lighting Studio.lnk')
    if enabled is True and old.exists():raise ValueError('耀感已设置开机启动，请先在耀感中关闭同一设备的自启动，避免争用')
    try:return dict(state=mod.startup_status(enabled),other=old.exists())
    except OSError:return dict(state='unavailable',other=old.exists())
