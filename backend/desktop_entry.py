"""Desktop boot guard. Do not import WebView or touch settings as admin."""
import ctypes as ct
from pathlib import Path
import sys

from shared import game_signals as sig
from standard_session import DESKTOP, MARKER, reopen


def _failure(code=None):
    hint = f'（Windows {code}）' if code else ''
    ct.windll.user32.MessageBoxW(
        None, 'Windows 未能为光序建立普通权限窗口' + hint +
        '。请将整个压缩包解压到个人文件夹，再从文件资源管理器打开 LumaFlow.exe。'
        '\n\n本次没有启动灯效或更改系统权限。', '光序 · LumaFlow', 0x30)
    return 2


def main():
    args = sys.argv[1:]
    via_shell = args[:1] == [DESKTOP]
    retry = via_shell or args[:1] == [MARKER]
    command = not retry and (Path(sys.executable).stem.lower() == 'lightingctl'
                             or '--cli' in args)
    if not command and sig.elevated():
        # A forced compatibility policy cannot cause a relaunch loop.
        if args[:1] == [MARKER]:
            return _failure()
        try:
            reopen(from_desktop=via_shell)
        except OSError as exc:
            return _failure(getattr(exc, 'winerror', None))
        return 0
    if retry:
        del sys.argv[1]
    from desktop_main import main as run
    return run(force_panel=retry)


if __name__ == '__main__':
    raise SystemExit(main())
