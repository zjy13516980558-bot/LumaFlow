"""Real local event handovers with fake renderers. No live hardware or elevation."""
from contextlib import contextmanager
import ctypes
import importlib.util
from pathlib import Path
import secrets
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'backend'))
import lighting_studio as studio
import made90_game as gm
import game_consent as consent
from shared import game_signals as sig
from game_files import GAME_FOLDER,tree_digest
from game_seal import GAME_DIGEST

spec=importlib.util.spec_from_file_location('game_entry',root/'backend'/'game_entry.py')
entry=importlib.util.module_from_spec(spec)
with patch.dict(sys.modules,game_signals=sig):
    spec.loader.exec_module(entry)


class HandoverTests(unittest.TestCase):
    def setUp(self):
        prefix=r'Local\Yaogan.Test.'+secrets.token_hex(12)+'.'
        self.sandbox=patch.multiple(sig,ACTIVE=prefix+'Active', STOP=prefix+'Stop',
                                    BUSY=prefix+'Busy',PREFIX=prefix)
        self.sandbox.start()
        self.threads=[]
        self.recovered=0
        self.launches=0
        self.fault=None
        self.was_running=None
        self.controller=gm.GameController(root=root)
        self.patches=[patch.object(gm,'launch',self.mock_launch),patch.object(sig,'elevated',lambda:threading.current_thread().name=='test-game'),
                      patch.object(gm.GameController,'_normal_file',lambda _:None),
                      patch.object(gm.GameController,'_normal',lambda _:self.normal()),
                      patch.dict(sys.modules,desktop_runtime=types.SimpleNamespace(work=self.run_stub))]
        for p in self.patches:p.start()

    def tearDown(self):
        try:
            sig.stop()
            for t in self.threads:t.join(1)
            self.assertFalse(any(t.is_alive() for t in self.threads))
            self.assertFalse(sig.running())
            self.assertFalse(sig.exists(sig.ACTIVE))
            self.assertFalse(sig.exists(sig.BUSY))
        finally:
            for p in reversed(self.patches):p.stop()
            self.sandbox.stop()

    def normal(self):
        self.recovered+=1
        ready=threading.Event()
        def app():
            with sig.create(sig.STOP) as evt:
                ready.set()
                sig.wait(evt,6000)
        t=threading.Thread(target=app,daemon=True,name='test-ordinary')
        self.threads.append(t);t.start()
        self.assertTrue(ready.wait(2))

    def run_stub(self,session_stop,on_live):
        if self.fault=='before_frame':return
        on_live()
        sig.wait(session_stop,6000)

    @contextmanager
    def mock_launch(self,folder,ticket,owner):
        self.launches+=1
        self.was_running=sig.running()
        if self.fault=='cancel':raise gm.Cancelled()
        with sig.create(sig.PREFIX+ticket+'.ChildDone') as done:
            def child():
                with sig.opened(sig.PREFIX+ticket+'.ChildDone',sig.MODIFY) as exit_token:
                    try:
                        if self.fault!='early_exit':entry.main([ticket])
                    finally:sig.signal(exit_token)
            t=threading.Thread(target=child,daemon=True,name='test-game')
            self.threads.append(t);t.start()
            yield done

    def test_real_events_on_reopen_off(self):
        self.normal()
        before=self.controller.status()
        self.assertEqual(before,{'game':False,'switching':False,'running':True})
        result=self.controller.change(True)
        self.assertTrue(result['ok'],result)
        self.assertTrue(self.was_running)
        self.assertTrue(result['game'])
        self.assertFalse(result['switching'])
        second=gm.GameController(root=root)
        self.assertTrue(second.status()['game'])
        self.assertTrue(second.change(True)['ok'])
        self.assertEqual(self.launches,1)
        self.assertTrue(second.change(False)['ok'])
        self.assertEqual(self.recovered,2)
        self.assertEqual(before,self.controller.status())

    def test_cancel_preserves_original(self):
        self.normal()
        self.fault='cancel'
        result=self.controller.change(True)
        self.assertIn('已取消',result['message'])
        self.assertTrue(result['running'])
        self.assertTrue(self.threads[0].is_alive())
        self.assertFalse(result['game'])
        self.assertEqual(self.recovered,1)

    def test_failure_before_old_release(self):
        self.normal()
        self.fault='early_exit'
        result=self.controller.change(True)
        self.assertFalse(result['ok'])
        self.assertTrue(self.threads[0].is_alive())
        self.assertEqual(self.recovered,1)

    def test_failure_after_old_release(self):
        self.normal()
        self.fault='before_frame'
        result=self.controller.change(True)
        self.assertFalse(result['ok'])
        self.assertFalse(result['game'])
        self.assertTrue(result['running'])
        self.assertEqual(self.recovered,2)

    def test_concurrent_switches_block(self):
        with sig.create(sig.BUSY):
            self.assertFalse(self.controller.change(True)['ok'])
            self.assertEqual(self.launches,0)

    def test_stop_all_and_restart(self):
        result=self.controller.change(True)
        self.assertTrue(result['game'])
        self.assertTrue(sig.stop())
        self.assertTrue(gm.until(lambda:not sig.running(),1))
        self.assertFalse(self.controller.status()['game'])
        self.assertEqual(self.recovered,0)
        self.assertTrue(self.controller.change(True)['game'])
        self.assertTrue(self.controller.change(False)['ok'])
        self.assertEqual(self.recovered,1)

    def test_only_bool(self):
        for x in [0,1,None,'true',{},['a']]:
            with self.assertRaises(ValueError):self.controller.change(x)
        self.assertEqual(self.launches,0)


class RoutingTests(unittest.TestCase):
    def test_request_scope(self):
        stub=studio.Studio.__new__(studio.Studio)
        stub._panels={}
        for mode in ('set_game_mode','game_status'):
            with self.assertRaises(ValueError):stub.invoke('g610',mode,[])
        for bad in ([],['--stop'],[1],['abc'],[False,False],{'enable':True}):
            with self.assertRaises(ValueError):stub.invoke('made90','set_game_mode',bad)
        self.assertIn('id="gameToggle"',studio.page('made90'))
        self.assertNotIn('id="gameToggle"',studio.page('g610'))

    def test_worker_only_runs_with_request(self):
        for bad in ([],['--status','test'],['--stop'],['.'],['x'*32]):
            self.assertEqual(entry.main(bad),2)
        with patch.object(sig,'elevated',return_value=False):
            self.assertEqual(entry.main(['a'*32]),2)

    @unittest.skipUnless((root/'dist'/GAME_FOLDER).exists(),'build the game folder first')
    def test_seal_and_uac_cancel(self):
        self.assertEqual(tree_digest(root/'dist'/GAME_FOLDER),GAME_DIGEST)
        def refuse(ptr):
            info=ptr._obj
            self.assertEqual(info.lpVerb,'runas')
            self.assertTrue(info.lpFile.endswith('MADE90-Game.exe'))
            self.assertEqual(info.lpParameters,'7'*32)
            ctypes.set_last_error(1223)
            return False
        with patch.object(consent._shell,'ShellExecuteExW',side_effect=refuse):
            with self.assertRaises(consent.Cancelled):
                with consent.launch(root/'dist','7'*32,None):pass
