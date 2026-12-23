"""Focused tests for the local MADE90 panel. Never opens a physical device."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import sys
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import lighting_studio as studio
import made90_base as base
from made90_settings import DEFAULTS

class BaseTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'idle-light.json'
        self.raw=dict(enabled=True, outward_wave=True, color='#3CA8FF', brightness=22,
                      mode='breathe', depth=6, period_seconds=8, delay_seconds=1.2, extra=42)
        self.path.write_text(json.dumps(self.raw), 'utf8')
        p=patch.object(base,'BASE_FILE',self.path)
        p.start()
        self.addCleanup(p.stop)

    def test_routing(self):
        app=studio.Studio.__new__(studio.Studio)
        app._panels={'made90':studio.made90_panel.Panel.__new__(studio.made90_panel.Panel)}
        self.assertEqual(app.invoke('made90','idle_read',[]),base.DEFAULT)
        for name in ('idle_read','idle_save'):
            with self.assertRaises(ValueError):
                app.invoke('g610',name,[])
        self.assertIn('id="idleNav"',studio.page('made90'))
        self.assertNotIn('id="idleNav"',studio.page('g610'))

    def test_invalid_no_writes(self):
        old=self.path.read_bytes()
        for patch_data in ({'brightness':True},{'brightness':101},{'depth':51},{'delay_seconds':4.1},
                           {'color':'#00000Z'},{'enabled':False},{'outward_wave':False},{'period_seconds':3},
                           {'mode':'flash'},{'follow_profile':'false'},{'color':12},{'period_seconds':float('nan')}):
            with self.assertRaises(ValueError):
                base.save_base(patch_data)
        self.assertEqual(old,self.path.read_bytes())

    def test_remember_and_merge(self):
        base.save_base({'brightness':37})
        base.save_base({'brightness':0})
        self.assertEqual(base.read_base()['last_brightness'],37)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(base.save_base,[{'mode':'solid'},{'color':'#abcdef'},{'period_seconds':20},{'depth':7}]))
        stored=json.loads(self.path.read_text('utf8'))
        self.assertEqual(stored,dict(self.raw,brightness=0,last_brightness=37,color='#ABCDEF',
                        mode='solid',period_seconds=20,depth=7,follow_profile=False))

    def test_failed_replace(self):
        old=self.path.read_bytes()
        with patch.object(base.os,'replace',side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                base.save_base({'brightness':33})
        self.assertEqual(old,self.path.read_bytes())
        self.assertEqual([self.path],list(self.path.parent.iterdir()))

    @unittest.skipUnless(os.getenv('ICE_SRC'),'set ICE_SRC to the matching IceBreath backend')
    def test_real_compositor(self):
        sys.path.append(os.environ['ICE_SRC'])
        import made90_ice as ice
        with patch.dict(os.environ,APPDATA=str(self.path.parent)):
            _,lamps=studio.made90_panel.read_geometry()
        settings=dict(DEFAULTS,mouse_clicks=True,mouse_shape='spot',music_brightness=0)
        effect=ice.Effect(lamps,idle_path=self.path)
        effect.configure(settings)
        floor0=effect.frame(0.,0.)
        self.assertTrue(any(map(any,floor0)))
        self.assertNotEqual(floor0,effect.frame(2.,0.))
        base.save_base({'mode':'solid','color':'#FFAD42','brightness':30})
        floor=effect.frame(3.,0.)
        self.assertEqual(floor,effect.frame(7.,0.))
        self.assertIn((76,52,20),floor)
        effect.press(10,7.2)
        self.assertNotEqual(effect.frame(7.25,0.),floor)
        self.assertEqual(effect.frame(10.,0.),floor)
        effect.click('left',10.1)
        self.assertNotEqual(effect.frame(10.19,0.),floor)
        self.assertEqual(effect.frame(13.,0.),floor)
        base.save_base({'brightness':0})
        self.assertFalse(any(map(any,effect.frame(14.,0.))))
        self.assertTrue(ice.read_idle(self.path)[2])
        effect.press(10,14.1)
        self.assertTrue(any(map(any,effect.frame(14.15,0.))))
        self.assertFalse(any(map(any,effect.frame(18.,0.))))
        effect.click('right',18.1)
        self.assertTrue(any(map(any,effect.frame(18.2,0.))))
        self.assertFalse(any(map(any,effect.frame(22.,0.))))
