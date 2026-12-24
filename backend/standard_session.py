"""Let the logged-in Windows desktop open the panel with its usual rights.

Only the fixed local GUI and a small set of page selectors can be launched.
If the desktop is unavailable or itself elevated, restrict our own process
token. No credentials, changes to system settings, or elevation requests.
"""
from contextlib import contextmanager
from _ctypes import COMError
import ctypes as ct
from ctypes import wintypes as wt
import os
from pathlib import Path
import subprocess
import sys

MARKER = '--standard-panel'
DESKTOP = '--desktop-panel'
PAGES = ('--devices', '--interactions', '--floor')
ERROR_ELEVATION_REQUIRED = 740
TOKEN_ASSIGN_PRIMARY = 0x0001
TOKEN_DUPLICATE = 0x0002
TOKEN_QUERY = 0x0008
TOKEN_ADJUST_DEFAULT = 0x0080
DISABLE_MAX_PRIVILEGE = 0x1
SE_GROUP_INTEGRITY = 0x20
TOKEN_INTEGRITY_LEVEL = 25
MEDIUM_RID = 0x2000
SECURITY_MAX_SID_SIZE = 68

class _Sid(ct.Structure):
    _fields_ = [('sid', wt.LPVOID), ('attributes', wt.DWORD)]


class _Startup(ct.Structure):
    _fields_ = [('cb', wt.DWORD), ('reserved', wt.LPWSTR), ('desktop', wt.LPWSTR),
                ('title', wt.LPWSTR), ('x', wt.DWORD), ('y', wt.DWORD),
                ('cx', wt.DWORD), ('cy', wt.DWORD), ('columns', wt.DWORD),
                ('rows', wt.DWORD), ('fill', wt.DWORD), ('flags', wt.DWORD),
                ('show', wt.WORD), ('count', wt.WORD), ('extra', wt.LPBYTE),
                ('stdin', wt.HANDLE), ('stdout', wt.HANDLE), ('stderr', wt.HANDLE)]


class _Process(ct.Structure):
    _fields_ = [('process', wt.HANDLE), ('thread', wt.HANDLE),
                ('pid', wt.DWORD), ('tid', wt.DWORD)]


_k = ct.WinDLL('kernel32', use_last_error=True)
_a = ct.WinDLL('advapi32', use_last_error=True)
_k.GetCurrentProcess.argtypes = []
_k.GetCurrentProcess.restype = wt.HANDLE
_k.CloseHandle.argtypes = [wt.HANDLE]
_k.CloseHandle.restype = wt.BOOL
_a.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ct.POINTER(wt.HANDLE)]
_a.CreateWellKnownSid.argtypes = [ct.c_int, wt.LPVOID, wt.LPVOID, ct.POINTER(wt.DWORD)]
_a.CreateRestrictedToken.argtypes = [
    wt.HANDLE, wt.DWORD, wt.DWORD, ct.POINTER(_Sid), wt.DWORD, wt.LPVOID,
    wt.DWORD, wt.LPVOID, ct.POINTER(wt.HANDLE)]
_a.SetTokenInformation.argtypes = [wt.HANDLE, ct.c_int, wt.LPVOID, wt.DWORD]
_a.GetTokenInformation.argtypes = [
    wt.HANDLE, ct.c_int, wt.LPVOID, wt.DWORD, ct.POINTER(wt.DWORD)]
_a.GetSidSubAuthorityCount.argtypes = [wt.LPVOID]
_a.GetSidSubAuthorityCount.restype = ct.POINTER(wt.BYTE)
_a.GetSidSubAuthority.argtypes = [wt.LPVOID, wt.DWORD]
_a.GetSidSubAuthority.restype = ct.POINTER(wt.DWORD)
_a.CreateProcessAsUserW.argtypes = [
    wt.HANDLE, wt.LPCWSTR, wt.LPWSTR, wt.LPVOID, wt.LPVOID, wt.BOOL,
    wt.DWORD, wt.LPVOID, wt.LPCWSTR, ct.POINTER(_Startup), ct.POINTER(_Process)]
for _method in (_a.OpenProcessToken, _a.CreateWellKnownSid, _a.CreateRestrictedToken,
                _a.SetTokenInformation, _a.GetTokenInformation, _a.CreateProcessAsUserW):
    _method.restype = wt.BOOL


def _check(result):
    if not result:
        raise ct.WinError(ct.get_last_error())


def _well_known_sid(kind):
    data = ct.create_string_buffer(SECURITY_MAX_SID_SIZE)
    length = wt.DWORD(ct.sizeof(data))
    _check(_a.CreateWellKnownSid(kind, None, data, ct.byref(length)))
    return data, length.value


def _integrity(token):
    label = ct.create_string_buffer(ct.sizeof(_Sid) + SECURITY_MAX_SID_SIZE)
    size = wt.DWORD()
    _check(_a.GetTokenInformation(token, TOKEN_INTEGRITY_LEVEL, label,
                                  ct.sizeof(label), ct.byref(size)))
    sid = _Sid.from_buffer(label).sid
    n = _a.GetSidSubAuthorityCount(sid)[0]
    if not n:
        raise OSError('Missing integrity label')
    return _a.GetSidSubAuthority(sid, n - 1)[0]


@contextmanager
def _reduced_token():
    original, reduced = wt.HANDLE(), wt.HANDLE()
    rights = TOKEN_QUERY | TOKEN_DUPLICATE | TOKEN_ASSIGN_PRIMARY | TOKEN_ADJUST_DEFAULT
    _check(_a.OpenProcessToken(_k.GetCurrentProcess(), rights, ct.byref(original)))
    try:
        # Builtin Administrators, Power Users, Account/Server/Print/Backup
        # Operators and Replicator are deny-only in the new process.
        groups = [_well_known_sid(kind)[0] for kind in (26, 29, 30, 31, 32, 33, 34)]
        denied = (_Sid * len(groups))(*(_Sid(ct.addressof(s), 0) for s in groups))
        _check(_a.CreateRestrictedToken(original, DISABLE_MAX_PRIVILEGE,
                                        len(denied), denied, 0, None, 0, None,
                                        ct.byref(reduced)))
        if _integrity(reduced) > MEDIUM_RID:
            medium, length = _well_known_sid(67)  # WinMediumLabelSid
            label = _Sid(ct.addressof(medium), SE_GROUP_INTEGRITY)
            _check(_a.SetTokenInformation(reduced, TOKEN_INTEGRITY_LEVEL,
                                         ct.byref(label), ct.sizeof(label) + length))
        if _integrity(reduced) > MEDIUM_RID:
            raise OSError('Could not lower integrity')
        yield reduced
    finally:
        if reduced.value:
            _k.CloseHandle(reduced)
        _k.CloseHandle(original)


def _start(token, exe, args):
    # The caller supplies only a fixed executable in our own package and page
    # selectors. Pass the full image path separately. Never inherit handles.
    cmd = ct.create_unicode_buffer(subprocess.list2cmdline([str(exe), *args]))
    info, child = _Startup(cb=ct.sizeof(_Startup)), _Process()
    _check(_a.CreateProcessAsUserW(token, str(exe), cmd, None, None, False,
                                   subprocess.CREATE_NO_WINDOW, None, str(exe.parent),
                                   ct.byref(info), ct.byref(child)))
    _k.CloseHandle(child.thread)
    _k.CloseHandle(child.process)
    return child.pid


def _desktop_open(panel, pages):
    """Use the actual Explorer desktop's automation object, never a local shell.

    A user who supplied different admin credentials should still see their
    own settings. See https://devblogs.microsoft.com/oldnewthing/20131118-00/?p=2643
    """
    from comtypes import CLSCTX_LOCAL_SERVER
    from comtypes.automation import VARIANT
    from comtypes.client import CreateObject
    windows = CreateObject('{9BA05972-F6A8-11CF-A442-00A0C90A8F39}',
                           clsctx=CLSCTX_LOCAL_SERVER, dynamic=True)
    location, root, hwnd = VARIANT(0), VARIANT(), ct.c_long()
    # SWC_DESKTOP, SWFO_NEEDDISPATCH. All three VARIANT/out parameters
    # must be passed by reference for the out-of-process COM server.
    desktop = windows.FindWindowSW(ct.byref(location), ct.byref(root),
                                   8, ct.byref(hwnd), 1)
    if not desktop or not hwnd.value:
        raise OSError('No desktop shell')
    args = subprocess.list2cmdline([DESKTOP, *pages])
    # The console twin has the very same frozen UI as LumaFlow.exe, without
    # any legacy compatibility rule attached to the original filename.
    # SW_HIDE applies only to the console. WebView opens its own window.
    desktop.Document.Application.ShellExecute(str(panel), args,
                                              str(panel.parent), 'open', 0)


def reopen(*, from_desktop=False):
    """At most one desktop handoff and one reduced launch before UI boot."""
    pages = [s for s in PAGES if s in sys.argv[1:]]
    exe = Path(sys.executable)
    frozen = getattr(sys, 'frozen', False)
    if frozen and not from_desktop:
        panel = exe.with_name('LightingCtl.exe')
        if panel.is_file():
            try:
                _desktop_open(panel, pages)
                return
            except (OSError, COMError, AttributeError, ImportError, TypeError, ValueError):
                # Locked-down or replacement desktop. Never request elevation.
                pass
    args = [MARKER, *pages]
    if not frozen:
        args[:0] = ['-B', str(Path(__file__).with_name('desktop_entry.py'))]
    previous = os.environ.get('PYINSTALLER_RESET_ENVIRONMENT')
    try:
        os.environ['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
        with _reduced_token() as token:
            try:
                return _start(token, exe, args)
            except OSError as exc:
                if (not frozen or exe.name.lower() == 'lightingctl.exe'
                        or getattr(exc, 'winerror', None) != ERROR_ELEVATION_REQUIRED):
                    raise
                # An old compatibility flag can require admin for LumaFlow.exe.
                # The included console twin embeds the identical UI. Start it
                # without a console, with the same reduced token and UI marker.
                return _start(token, exe.with_name('LightingCtl.exe'), args)
    finally:
        if previous is None:
            os.environ.pop('PYINSTALLER_RESET_ENVIRONMENT', None)
        else:
            os.environ['PYINSTALLER_RESET_ENVIRONMENT'] = previous
