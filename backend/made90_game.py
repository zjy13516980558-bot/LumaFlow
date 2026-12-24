"""User-initiated normal / game-mode handover for Yaogan MADE90. GPL-3.0."""
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time

from shared import game_signals as sig
from game_consent import Cancelled, launch
from game_files import file_digest, REGULAR_EXE
from game_seal import NORMAL_DIGEST


def until(test, seconds):
    deadline = time.monotonic() + seconds
    while not test():
        if time.monotonic() >= deadline:
            return False
        time.sleep(.06)
    return True


def started(event, process, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if sig.wait(event, 75):
            return True
        if process and sig.wait(process):
            return False
    return False


class SwitchError(Exception):
    pass


class GameController:
    def __init__(self, owner=lambda: None, root=None):
        self.owner = owner
        self.root = root or (Path(sys.executable).parent if getattr(sys, 'frozen', False) else None)
        self.switching = threading.Event()

    def status(self):
        return dict(running=sig.running(), game=sig.game_on(),
                    switching=self.switching.is_set() or sig.exists(sig.BUSY))

    def _normal_file(self):
        if self.root is None:
            raise SwitchError('请从解压目录打开 LumaFlow.exe 使用游戏模式')
        exe = self.root / REGULAR_EXE
        if not exe.is_file() or file_digest(exe) != NORMAL_DIGEST:
            raise SwitchError('普通灯控文件已改变，未切换')
        return exe

    def _normal(self):
        if sig.running():
            return
        exe = self._normal_file()
        child = subprocess.Popen([str(exe)], cwd=str(exe.parent), creationflags=subprocess.CREATE_NO_WINDOW,
                                 env=dict(__import__('os').environ, PYINSTALLER_RESET_ENVIRONMENT='1'))
        if not until(lambda: sig.running() or child.poll() is not None, 12) or not sig.running():
            raise SwitchError('普通灯控启动失败，请点击启动灯控')

    @staticmethod
    def _release():
        sig.stop()
        if not until(lambda: not sig.running() and not sig.game_on(), 6):
            raise SwitchError('当前灯控仍在释放键盘，请稍后重试')

    def _enable(self):
        ticket = secrets.token_hex(16)
        name = sig.PREFIX + ticket
        # Get consent and import the renderer before releasing normal mode.
        with (sig.create(name+'.Ready') as ready, sig.create(name+'.Go') as go,
              sig.create(sig.ACTIVE) as active, launch(self.root, ticket, self.owner()) as proc):
            if not started(ready, proc, 18):
                raise SwitchError('游戏灯控未就绪，原灯控未更改')
            self._release()
            # The normal UI owns the initial stop handle. The game renderer
            # keeps it alive even if the panel is closed and reopened.
            with sig.create(sig.STOP) as stop:
                try:
                    sig.signal(go)
                    if not started(active, proc, 10):
                        raise SwitchError('未收到灯效确认，请检查接收器和 Hive 同步')
                except Exception:
                    sig.signal(stop)
                    if proc:
                        sig.wait(proc, 4000)
                    raise
        if not sig.game_on():
            raise SwitchError('游戏灯控已退出')

    def _change(self, enable):
        if sig.elevated():
            return False, '当前进程权限过高，请从解压目录打开 LumaFlow.exe'
        was_on = sig.running()
        previous = sig.game_on()
        if previous == enable:
            return True, '已在游戏模式' if enable else '游戏模式已关闭'
        try:
            self._normal_file()  # Verify the return path before asking Windows.
            if enable:
                self._enable()
                return True, '游戏模式已开启，灯效后台使用管理员权限'
            self._release()
            self._normal()
            return True, '游戏模式已关闭，已恢复普通权限'
        except Cancelled:
            return False, '已取消授权，保持原状态'
        except (ValueError, SwitchError) as exc:
            reason = str(exc)
        except Exception:
            reason = '切换失败，请检查灯控程序'
        if (previous or was_on) and not sig.running():
            try:
                self._normal()
                reason += '，已恢复普通模式'
            except Exception:
                reason += '，请重新启动灯控'
        return False, reason

    def change(self, enable):
        if type(enable) is not bool:
            raise ValueError('游戏模式只接受开或关')
        try:
            with sig.create(sig.BUSY):
                self.switching.set()
                try:
                    ok, message = self._change(enable)
                finally:
                    self.switching.clear()
        except sig.Busy:
            ok, message = False, '另一个面板正在切换灯控，请稍候'
        return dict(self.status(), ok=ok, message=message)
