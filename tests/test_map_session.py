"""Device-session tests using an in-process virtual SDK and synthetic events."""
from copy import deepcopy
import json, tempfile, time, threading
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from openrgb import OpenRGBClient
from sdk_fixture import Fixture, serpentine
import lighting_devices as d
import lighting_layout as ll
import lighting_worker as w
import map_panel as panel
import scene_store as db
from mapped_engine import FrameBus

ID='openrgb:'+'c'*20


def until(test,seconds=4):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if test():return True
        time.sleep(.015)
    return False


class Session(TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)
        ps=patch.object(w,'HOME',self.path);ps.start();self.addCleanup(ps.stop)
        self.api=panel.Panel()
        self.addCleanup(self.api.close)

    def test_revision_rollback_change_and_profile_isolation(self):
        old=ll.demo('ansi80')
        original=db.standard()
        with patch.object(d,'topology',return_value=old):
            v=self.api.call(dict(op='open',id=ID),original)
            req=dict(op='save',id=ID,scene=deepcopy(v['scene']),signature=v['model']['signature'],
                     revision=v['revision'],edit=dict(keys={'0':12},points={'0':[9.5,35]}))
            req['scene']['idle']['mode']='aurora'
            v=self.api.call(req)
            with self.assertRaises(ValueError):self.api.call(req)
            self.assertNotEqual(v['scene'],original)
            for other in ['windows:'+'b'*20,'openrgb:'+'e'*20]:
                x=self.api.call(dict(op='open',id=other),original)
                self.assertEqual(x['model']['corrected'],0)
                self.assertEqual(x['scene'],original)
            x=self.api.call(dict(op='open',id=ID),original)
            self.assertEqual(x['model']['corrected'],1)
            self.assertEqual(x['scene'],req['scene'])
            self.assertEqual(x['model']['lamps'][0]['usage'],12)
            self.assertEqual(x['model']['lamps'][0]['y_mm'],35)
            self.assertEqual(self.api.call(dict(op='inspect',id=ID,signature=old['signature'],edit={}))['corrected'],0)
            with self.assertRaises(ValueError):
                self.api.call(dict(op='locate',index=6,id=ID,signature=old['signature']))
        with patch.object(d,'topology',return_value=ll.demo('ansi65')):
            x=self.api.call(dict(op='open',id=ID),original)
            self.assertTrue(x['model']['changed'])
            self.assertEqual(x['model']['corrected'],0)
            self.assertEqual(x['scene'],req['scene'])
            with self.assertRaises(ValueError):self.api.call(req)
        self.assertEqual(len(list(self.path.iterdir())),1)

    def test_external_commit_report_and_stale_edit(self):
        from desktop_main import Bridge
        from unittest.mock import Mock
        with patch.multiple(db,HOME=self.path,LIBRARY=self.path/'lib.json',CURRENT=self.path/'scene.json',
                             OLD=self.path/'prev',MEDIA=self.path/'media',PAUSE=self.path/'paused.json'):
            db.commit(db.standard())
            with patch.object(d,'change_key',return_value='qa'),patch('desktop_main.old.detected',return_value=True):
                b=Bridge()
                b._lighting.snapshot=Mock(return_value={'paused':False,'sync':False})
                old=b._status()['version']
                current=db.get();current['idle']['mode']='aurora'
                time.sleep(.01);db.commit(current)
                stamp=b._status()['version']
                self.assertNotEqual(old,stamp)
                stale=b.rpc('save',dict(doc=db.standard(),version=old))
                self.assertFalse(stale['ok'])
                loaded=b.rpc('reload')['result']
                self.assertEqual(loaded['scene'],current)
                self.assertEqual(loaded['version'],stamp)
                current['idle']['mode']='starlit'
                saved=b.rpc('save',dict(doc=current,version=stamp))
                self.assertTrue(saved['ok'])
                self.assertEqual(db.get(),current)

    def test_sample_has_no_output_no_disk(self):
        with patch.object(d,'topology',side_effect=AssertionError),patch.object(w,'launch',side_effect=AssertionError):
            v=self.api.call(dict(op='open',id='demo:ansi60'))
            req=dict(id='demo:ansi60',signature=v['model']['signature'])
            self.assertTrue(self.api.call(dict(req,op='preview',key=27)))
            self.api.call(dict(req,op='save',scene=v['scene'],edit={}))
            with self.assertRaises(ValueError):self.api.call(dict(req,op='start',scene=v['scene'],edit={}))
            self.assertFalse(any(self.path.iterdir()))

    def test_fixture_roundtrip_with_input_locate_and_restore(self):
        class Synthetic:
            stage=0
            def __init__(self,**p):pass
            def enable_mouse(self,flag):self.mouse=flag
            def poll(self,key,click):
                if Synthetic.stage==1:
                    key(10)
                    Synthetic.stage=2
                elif Synthetic.stage==3 and self.mouse:
                    click('right')
                    Synthetic.stage=4
            def close(self):pass
        with Fixture() as server,patch('openrgb.OpenRGBClient',lambda addr,port,name:
                 OpenRGBClient(addr,server.server_address[1],name)),patch('made90_inputs.Keyboard',Synthetic):
            server.responses[1]=serpentine()
            rows=d.scan_rgb()
            self.assertFalse(server.frames)
            self.assertNotIn('virtual-serial',json.dumps(rows))
            self.assertNotIn('test-location',json.dumps(rows))
            target=rows[0]['id']
            v=self.api.call(dict(op='open',id=target),db.standard())
            m=v['model']
            self.assertEqual((m['template'],m['source'],m['count'],m['aux']),('ansi60','matrix',62,1))
            self.assertEqual(m['assigned'],60)
            self.assertFalse(server.frames)
            args=dict(id=target,signature=m['signature'])
            scene=v['scene'];scene['idle'].update(brightness=10,mode='solid')
            scene['values'].update(mouse_buttons='right',mouse_side='left')
            scene['interaction'].update(key='echo',mouse='petals')
            with patch('lighting_worker.subprocess.Popen') as spawn:
                req=dict(args,op='start',scene=scene,revision='',edit={})
                saved=self.api.call(req)
                spawn.assert_called_once()
                self.assertNotIn('token',json.dumps(saved))
            token=w.status()['token']
            t=threading.Thread(target=w.worker,args=(token,),daemon=True)
            t.start()
            try:
                self.assertTrue(until(lambda:w.status()['state']=='live'),w.status())
                self.assertIsNotNone(self.api.call(dict(args,op='frame')).get('rgb'))
                idx=next(a['id'] for a in m['lamps'] if a['usage']==10)
                before=len(server.frames)
                Synthetic.stage=1
                self.assertTrue(until(lambda:any(max(f[idx*4:idx*4+3])>=190 for f in server.frames[before:])))
                before=len(server.frames);Synthetic.stage=3
                self.assertTrue(until(lambda:Synthetic.stage==4 and len(server.frames)>before+1))
                self.assertTrue(any(any(max(f[i*4:i*4+3])>=120 for i in [1,28,29,42,54]) for f in server.frames[before:]))
                self.api.call(dict(args,op='locate',index=3))
                probe=bytes(12)+bytes([84,176,210,0])+bytes(4*58)
                self.assertTrue(until(lambda:probe in server.frames))
                with self.assertRaises(ValueError):self.api.call(dict(args,op='locate',index=62))
                self.api.call(dict(args,op='locate',index=-1))
                scene['idle']['mode']='comets'
                v=self.api.call(dict(req,op='save',scene=scene,revision=saved['revision'],edit={'keys':{'2':11}}))
                self.assertTrue(until(lambda:w.status().get('revision')==v['revision']))
                self.assertEqual(w.status()['model']['corrected'],1)
                self.assertEqual(w.command('status')['state'],'live')
                with self.assertRaises(ValueError):w.command('start',ID)
            finally:
                w.command('stop',target)
                t.join(5)
            self.assertFalse(t.is_alive())
            self.assertEqual(w.status()['state'],'idle',w.status())
            self.assertEqual(server.frames[-1],bytes([1,2,3,0])*62)
            self.assertTrue(all(len(x)==248 for x in server.frames))
            self.assertTrue(all('virtual-serial' not in f.read_text() for f in self.path.glob('*.json')))

    def test_wrong_fingerprint_never_changes_modes(self):
        with Fixture() as server,patch('openrgb.OpenRGBClient',lambda addr,port,name:
                 OpenRGBClient(addr,server.server_address[1],name)):
            dev=d.scan_rgb()[0]
            with self.assertRaises(ValueError):
                with d.output(dev['id'],spatial=True,expected='0'*24):pass
            self.assertFalse(server.frames)
