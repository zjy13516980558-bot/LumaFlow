"""Request Windows UAC for the fixed, verified MADE90 game renderer. GPL-3.0."""
from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as wt
import re

from game_files import GAME_EXE, GAME_FOLDER, tree_digest
from game_seal import GAME_DIGEST
from shared.game_signals import K

class Cancelled(Exception):
    pass


class LaunchInfo(ct.Structure):
    _fields_ = [
        ('cbSize', wt.DWORD), ('fMask', wt.ULONG), ('hwnd', wt.HWND),
        ('lpVerb', wt.LPCWSTR), ('lpFile', wt.LPCWSTR), ('lpParameters', wt.LPCWSTR),
        ('lpDirectory', wt.LPCWSTR), ('nShow', ct.c_int), ('hInstApp', wt.HINSTANCE),
        ('lpIDList', ct.c_void_p), ('lpClass', wt.LPCWSTR), ('hkeyClass', wt.HKEY),
        ('dwHotKey', wt.DWORD), ('hIcon', wt.HANDLE), ('hProcess', wt.HANDLE)
    ]


_shell = ct.WinDLL('shell32', use_last_error=True)
_shell.ShellExecuteExW.argtypes = [ct.POINTER(LaunchInfo)]
_shell.ShellExecuteExW.restype = wt.BOOL
_ole = ct.WinDLL('ole32', use_last_error=True)
_ole.CoInitializeEx.argtypes = [ct.c_void_p, wt.DWORD]
_ole.CoInitializeEx.restype = ct.c_long
_ole.CoUninitialize.argtypes = []
_ole.CoUninitialize.restype = None


@contextmanager
def launch(root, ticket, owner):
    # root and ticket come only from the native controller, not the WebView.
    if not re.fullmatch('[0-9a-f]{32}', ticket):
        raise ValueError('无效的切换请求')
    folder = root / GAME_FOLDER
    if tree_digest(folder) != GAME_DIGEST:
        raise ValueError('游戏灯控文件校验失败')
    info = LaunchInfo(cbSize=ct.sizeof(LaunchInfo), fMask=0x40 | 0x100,
                      hwnd=owner, lpVerb='runas', lpFile=str(folder / GAME_EXE),
                      lpParameters=ticket, lpDirectory=str(folder), nShow=1)
    status = _ole.CoInitializeEx(None, 6)
    try:
        if not _shell.ShellExecuteExW(ct.byref(info)):
            err = ct.get_last_error()
            if err == 1223:
                raise Cancelled()
            raise ct.WinError(err)
        yield info.hProcess
    finally:
        if info.hProcess:
            K.CloseHandle(info.hProcess)
        if status in (0,1):
            _ole.CoUninitialize()
