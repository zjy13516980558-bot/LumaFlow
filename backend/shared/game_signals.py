"""MADE90 game mode · fixed same-session Windows events, no command channel.
Local changes for Yaogan 2.0.0, 2026-12-23. GPL-3.0.
"""
from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import os
from pathlib import Path

STOP = r'Local\MelGeekReactiveRGB.MADE90.Stop'
# A UAC consent prompt for a different account must not silently use its settings.
_account = os.path.normcase(os.path.abspath(os.environ['LOCALAPPDATA']))
PREFIX = r'Local\MADE90.Lighting.Game.v1.' + hashlib.sha256(_account.encode()).hexdigest()[:20] + '.'
LEGACY = PREFIX + 'Active'
PREFIX += 'Desktop.'
PREVIOUS_GAME = PREFIX + 'Active'
PREVIOUS_NORMAL = PREFIX + 'Normal'
V1_GAME,V1_NORMAL=PREVIOUS_GAME,PREVIOUS_NORMAL
PREVIOUS_GAME,PREVIOUS_NORMAL=PREFIX+'v2.Active',PREFIX+'v2.Normal'
PREFIX += 'v3.'
ACTIVE = PREFIX + 'Active'
OWNED = PREFIX + 'Normal'
BUSY = PREFIX + 'Switching'
SYNC = 0x100000
MODIFY = 0x0002
K = ct.WinDLL('kernel32', use_last_error=True)
K.CreateEventW.argtypes = [ct.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
K.CreateEventW.restype = wt.HANDLE
K.OpenEventW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
K.OpenEventW.restype = wt.HANDLE
K.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
K.WaitForSingleObject.restype = wt.DWORD
K.SetEvent.argtypes = K.CloseHandle.argtypes = [wt.HANDLE]
K.SetEvent.restype = K.CloseHandle.restype = wt.BOOL
_shell = ct.WinDLL('shell32', use_last_error=True)
_shell.IsUserAnAdmin.argtypes = []
_shell.IsUserAnAdmin.restype = wt.BOOL


def elevated():
    return bool(_shell.IsUserAnAdmin())


class Busy(Exception):
    pass


def signal(handle):
    if not K.SetEvent(handle):
        raise ct.WinError(ct.get_last_error())


def wait(handle, ms=0):
    code = K.WaitForSingleObject(handle, ms)
    if code == 258:
        return False
    if code != 0:
        raise ct.WinError(ct.get_last_error())
    return True


@contextmanager
def create(name):
    ct.set_last_error(0)
    h = K.CreateEventW(None, True, False, name)
    err = ct.get_last_error()
    if not h:
        raise ct.WinError(err)
    try:
        if err == 183:
            raise Busy(name)
        yield h
    finally:
        K.CloseHandle(h)


@contextmanager
def opened(name, access=SYNC, *, optional=False):
    h = K.OpenEventW(access, False, name)
    if not h:
        err = ct.get_last_error()
        if not optional or err != 2:
            raise ct.WinError(err)
    try:
        yield h
    finally:
        if h:
            K.CloseHandle(h)


def exists(name, *, signaled=False):
    with opened(name, optional=True) as h:
        return bool(h and (not signaled or wait(h)))


def running():
    return exists(STOP)


def game_on():
    return exists(ACTIVE, signaled=True) and running()


def stop():
    with opened(STOP, MODIFY, optional=True) as h:
        if h:
            signal(h)
        return bool(h)
