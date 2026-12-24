"""0.3.1 startup regressions. No live keyboard, UAC prompt or registry changes."""
from contextlib import nullcontext
import ctypes as ct
import os
from pathlib import Path
import sys
import threading
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'backend'), str(ROOT/'backend/g610')]
import desktop_entry as entry
import desktop_device as devices
from shared import game_signals as sig
import standard_session as session


class WindowBoot(unittest.TestCase):
    def check(self, admin, args=(), filename='LumaFlow.exe', error=None):
        run, open_copy, message = Mock(return_value=0), Mock(side_effect=error), Mock(return_value=2)
        ui = types.SimpleNamespace(main=run)
        with (patch.object(sys, 'executable', str(ROOT/filename)),
              patch.object(sys, 'argv', [filename, *args]),
              patch.dict(sys.modules, {'desktop_main': ui}),
              patch.object(sig, 'elevated', return_value=admin),
              patch.object(entry, 'reopen', open_copy),
              patch.object(entry, '_failure', message)):
            result = entry.main()
            remaining = sys.argv[1:]
        return result, run, open_copy, message, remaining

    def test_ordinary_start_no_relaunch(self):
        code, run, child, msg, args = self.check(False, ['--devices'])
        self.assertEqual((code, args), (0, ['--devices']))
        run.assert_called_once_with(force_panel=False)
        child.assert_not_called()
        msg.assert_not_called()

    def test_elevated_start_never_opens_admin_ui(self):
        code, run, child, msg, _ = self.check(True)
        self.assertEqual(code, 0)
        child.assert_called_once_with(from_desktop=False)
        run.assert_not_called()
        msg.assert_not_called()

    def test_normal_child_and_console_twin_are_panels(self):
        for name in ['LumaFlow.exe', 'LightingCtl.exe']:
            code, run, child, msg, args = self.check(False, [session.MARKER, '--floor'], name)
            self.assertEqual((code, args), (0, ['--floor']))
            run.assert_called_once_with(force_panel=True)
            child.assert_not_called()
            msg.assert_not_called()

    def test_desktop_callback_only_runs_gui_with_regular_rights(self):
        code, run, child, msg, rest = self.check(
            False, [session.DESKTOP, '--devices'], 'LightingCtl.exe')
        self.assertEqual((code, rest), (0, ['--devices']))
        run.assert_called_once_with(force_panel=True)
        child.assert_not_called()
        msg.assert_not_called()
        code, run, child, msg, _ = self.check(
            True, [session.DESKTOP, '--devices'], 'LightingCtl.exe')
        self.assertEqual(code, 0)
        run.assert_not_called()
        child.assert_called_once_with(from_desktop=True)
        msg.assert_not_called()

    def test_compatibility_cannot_cause_a_loop(self):
        code, run, child, msg, _ = self.check(True, [session.MARKER])
        self.assertEqual(code, 2)
        msg.assert_called_once()
        run.assert_not_called()
        child.assert_not_called()

    def test_failed_drop_does_not_silently_open_admin_panel(self):
        code, run, child, msg, _ = self.check(True, error=ct.WinError(5))
        self.assertEqual(code, 2)
        msg.assert_called_once_with(5)
        run.assert_not_called()
        child.assert_called_once()

    def test_ordinary_cli_and_worker_dispatch_unchanged(self):
        for name, argv in [('LightingCtl.exe', ['--worker', 'a'*32]),
                           ('LightingCtl.exe', ['mode']), ('LumaFlow.exe', ['--cli', 'mode'])]:
            code, run, child, msg, remaining = self.check(False, argv, name)
            self.assertEqual((code, remaining), (0, argv))
            run.assert_called_once_with(force_panel=False)
            child.assert_not_called()
            msg.assert_not_called()


class LowerPermissions(unittest.TestCase):
    def test_prefer_real_desktop_and_limit_arguments(self):
        exe = ROOT/'中文 路径'/'LumaFlow.exe'
        with (patch.object(sys, 'executable', str(exe)),
              patch.object(sys, 'frozen', True, create=True),
              patch.object(sys, 'argv', [str(exe), '--devices', '--game', 'other.exe', '--worker']),
              patch.object(Path, 'is_file', return_value=True),
              patch.object(session, '_desktop_open') as desktop,
              patch.object(session, '_reduced_token') as reduced):
            session.reopen()
            desktop.assert_called_once_with(exe.with_name('LightingCtl.exe'), ['--devices'])
            reduced.assert_not_called()

    def test_unavailable_or_already_elevated_desktop_is_not_retried(self):
        exe = ROOT/'LightingCtl.exe'
        with (patch.object(sys, 'executable', str(exe)),
              patch.object(sys, 'frozen', True, create=True),
              patch.object(sys, 'argv', [str(exe), '--floor']),
              patch.object(Path, 'is_file', return_value=True),
              patch.object(session, '_desktop_open', side_effect=OSError(5, 'unavailable')) as desktop,
              patch.object(session, '_reduced_token', return_value=nullcontext('restricted')),
              patch.object(session, '_start', return_value=75) as start):
            self.assertEqual(session.reopen(), 75)
            self.assertEqual(session.reopen(from_desktop=True), 75)
            self.assertEqual(desktop.call_count, 1)
            self.assertEqual(start.call_count, 2)
            start.assert_called_with('restricted', exe, [session.MARKER, '--floor'])

    def test_shell_verb_is_open_and_requests_real_desktop(self):
        windows = Mock()
        view = windows.FindWindowSW.return_value
        def find(loc, root, target, hwnd, flags):
            self.assertEqual((target, flags), (8, 1))
            hwnd._obj.value = 1
            return view
        windows.FindWindowSW.side_effect = find
        exe = ROOT/'路径 带空格'/'LightingCtl.exe'
        with patch('comtypes.client.CreateObject', return_value=windows):
            session._desktop_open(exe, ['--interactions'])
        view.Document.Application.ShellExecute.assert_called_once_with(
            str(exe), session.DESKTOP+' --interactions', str(exe.parent), 'open', 0)

    def test_forward_only_ui_pages_and_reset_frozen_environment(self):
        exe = ROOT/'中文 路径'/'LumaFlow.exe'
        seen = []
        def spy(token, image, argv):
            self.assertEqual(os.environ['PYINSTALLER_RESET_ENVIRONMENT'], '1')
            seen.append((token, image, argv))
            if len(seen)==1:
                raise ct.WinError(740)
            return 17
        with (patch.object(sys, 'executable', str(exe)),
              patch.object(sys, 'frozen', True, create=True),
              patch.object(sys, 'argv', [str(exe), '--floor', '--floor', '--unknown',
                                         '--game', '--worker', 'untrusted']),
              patch.dict(os.environ, {'PYINSTALLER_RESET_ENVIRONMENT': 'previous'}),
              patch.object(session, '_reduced_token', return_value=nullcontext('reduced')),
              patch.object(session, '_start', side_effect=spy)):
            self.assertEqual(session.reopen(), 17)
            self.assertEqual(os.environ['PYINSTALLER_RESET_ENVIRONMENT'], 'previous')
        self.assertEqual(seen, [('reduced', path, [session.MARKER, '--floor'])
                                for path in (exe, exe.with_name('LightingCtl.exe'))])

    def test_no_elevation_fallback_on_access_error(self):
        with (patch.object(sys, 'frozen', True, create=True),
              patch.object(session, '_reduced_token', return_value=nullcontext('reduced')),
              patch.object(session, '_start', side_effect=ct.WinError(5)) as start):
            with self.assertRaises(OSError):
                session.reopen()
            self.assertEqual(start.call_count, 1)

    def test_windows_sid_and_native_structure_layout(self):
        self.assertEqual(ct.sizeof(session._Startup), 104)
        self.assertEqual(ct.sizeof(session._Process), 24)
        for sid, rid in [(26,544), (67,8192)]:
            data, length = session._well_known_sid(sid)
            self.assertEqual(int.from_bytes(data.raw[length-4:length], 'little'), rid)

    def test_refuse_if_integrity_stays_high_and_release_handles(self):
        def token(ptr, number):
            ptr._obj.value = number
            return True
        with (patch.object(session._a, 'OpenProcessToken',
                           side_effect=lambda *a: token(a[-1], 11)),
              patch.object(session._a, 'CreateRestrictedToken',
                           side_effect=lambda *a: token(a[-1], 12)) as reduce,
              patch.object(session._a, 'SetTokenInformation', return_value=True) as lower,
              patch.object(session, '_integrity', return_value=0x3000),
              patch.object(session._k, 'CloseHandle') as close):
            with self.assertRaises(OSError):
                with session._reduced_token():
                    self.fail('must not yield a high-integrity token')
            self.assertEqual(reduce.call_args.args[1], session.DISABLE_MAX_PRIVILEGE)
            self.assertEqual(lower.call_args.args[1], session.TOKEN_INTEGRITY_LEVEL)
            self.assertEqual([a.args[0].value for a in close.call_args_list], [12,11])

    def test_only_explicit_on_can_ask_for_game_renderer(self):
        d = object.__new__(devices.Device)
        d.lock, d.ctrl, d.chip = threading.Lock(), Mock(), None
        d._normal = Mock(return_value='normal')
        d.ctrl.change.return_value = {'ok':True, 'message':'game'}
        with (patch.object(sig, 'elevated', return_value=False),
              patch.object(devices, 'detected', return_value=True),
              patch.object(devices.store, 'paused', return_value=False),
              patch.object(devices, 'owner', return_value='off')):
            self.assertEqual(d.change('start'), 'normal')
            self.assertEqual(d.change('take'), 'normal')
            d.change('off')
            d.ctrl.change.assert_not_called()
            self.assertEqual(d.change('on'), 'game')
            d.ctrl.change.assert_called_once_with(True)

    def test_defence_in_depth_before_any_hardware_or_game_actions(self):
        d = object.__new__(devices.Device)
        d.lock, d.ctrl = threading.Lock(), Mock()
        with (patch.object(sig, 'elevated', return_value=True),
              patch.object(devices, 'owner') as owner):
            for op in ('start','take','on','off','takeGame','handoff','stop'):
                with self.assertRaisesRegex(ValueError, 'LumaFlow.exe'):
                    d.change(op)
                self.assertFalse(d.lock.locked())
            owner.assert_not_called()
            d.ctrl.change.assert_not_called()


@unittest.skipUnless((ROOT/'dist/Lighting').exists(), 'build the portable application first')
class PortableManifests(unittest.TestCase):
    def test_double_click_never_requests_elevation(self):
        import pefile
        from xml.etree import ElementTree
        root = ROOT/'dist/Lighting'
        for name in ('LumaFlow.exe', 'LightingCtl.exe', 'MADE90-Lighting.exe',
                     'MADE90-Game/MADE90-Game.exe', 'G610-Lighting.exe'):
            with self.subTest(name=name), pefile.PE(str(root/name), fast_load=True) as pe:
                pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']])
                manifests = [item for item in pe.DIRECTORY_ENTRY_RESOURCE.entries if item.id == 24]
                self.assertEqual(len(manifests), 1)
                resource = manifests[0].directory.entries[0].directory.entries[0].data.struct
                data = pe.get_data(resource.OffsetToData, resource.Size)
                level = ElementTree.fromstring(data).find('.//{*}requestedExecutionLevel')
                self.assertEqual(level.get('level'), 'asInvoker')
                self.assertEqual(level.get('uiAccess'), 'false')
