"""Deterministic tests. Light output, Hive, screen and devices are all simulated."""
import io,os,sys,json,stat,struct,math,tempfile,unittest,time,zipfile,threading
from pathlib import Path
from unittest.mock import patch,Mock
from copy import deepcopy
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'backend'),str(root/'backend/g610')]
from made90_effect import read_geometry
from desktop_effect import DesktopEffect
from recipes import Recipe, Surface
from catalog import MODES, MUSICAL
from light_texture import LightMap
from shared import game_signals as sig
import scene_store as db,light_assets as assets,desktop_exchange as ex
import desktop_device as device,desktop_runtime as runtime
from made90_ice import Effect as Ice

class Desktop(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        p=Path(self.tmp.name)
        self.p=p
        self.paths=[patch.multiple(db,HOME=p/'local',MEDIA=p/'media',CURRENT=p/'scene.json',
                  OLD=p/'orig',LIBRARY=p/'lib.json',PAUSE=p/'handoff.json'),
                  patch('light_texture.MEDIA',p/'media'),patch('light_assets.MEDIA',p/'media')]
        for patcher in self.paths:patcher.start()
        self.d=db.standard()
        with patch.dict(os.environ,APPDATA=str(p)):
            self.lamps=read_geometry()[1]
    def tearDown(self):
        for p in self.paths[::-1]:p.stop()
        self.tmp.cleanup()
    def test_ice_reference(self):
        f=self.p/'ice.json'
        f.write_text(json.dumps(dict(self.d['idle'],enabled=True)))
        a=Ice(self.lamps,idle_path=f);a.configure(self.d['values'])
        b=DesktopEffect(self.lamps,self.d)
        for i in range(90):
            t=.035*i
            if i in (4,21):a.press(10,t);b.press(10,t)
            if i==10:a.click('right',t);b.click('right',t)
            self.assertEqual(a.frame(t,0.),b.frame(t,0.))
    def test_every_effect_at_limits(self):
        for name in sorted(MODES):
            for reverse in [True,False]:
                d=deepcopy(self.d)
                a=d['layers'][0]
                a.update(on=True,mode=name,reverse=reverse,paint={'54':'#123456'},
                         saturation=200 if reverse else 0,speed=0 if reverse else 100,
                         scale=0 if reverse else 100,width=0 if reverse else 100,arms=16)
                f=DesktopEffect(self.lamps,db.validate(d))
                f.press(10,1);f.click('left',1.12)
                result=f.frame(1.36,.09,[(1.12,.56)],(.21,.22,.24),(.05,.1,.07))
                self.assertEqual(len(b''.join(bytes(row) for row in result)),894,name)
    def test_zone_masks_blends_and_levels(self):
        d=self.d;d['idle']['brightness']=0;d['key_level']=35;d['values']['ambient_brightness']=20
        a=d['layers'][0];a.update(on=True,mode='solid',scheme='单色',colors=['#FFFFFF']*3,amount=100,opacity=100)
        for zone,count in [('all',298),('key',97),('ambient',201),('custom',3)]:
            a.update(zone=zone,pixels=[0,55,297])
            f=DesktopEffect(self.lamps,db.validate(d))
            result=f.frame(2.,0.)
            self.assertEqual(sum(any(row) for row in result),count)
            self.assertLessEqual(max(max(row) for row in result[:97]),90)
            self.assertLessEqual(max(max(row) for row in result[97:]),51)
        for blend in ('add','normal','multiply','screen','lighten'):
            a.update(blend=blend)
            d['values']['brightness']=0
            f=DesktopEffect(self.lamps,db.validate(d));f.press(10,1.7)
            self.assertEqual(f.frame(2.,.3),[(0,0,0)]*298)
    def test_music_modes(self):
        for mode in MUSICAL:
            d=self.d
            d['values']['music_brightness']=90;d['idle']['brightness']=0;d['audio']['style']=mode
            f=DesktopEffect(self.lamps,d)
            self.assertTrue(f.wants_music)
            r=f.frame(.1,.3,[(.05,.8)],(.12,.09,.2),(.1,.09,.28))
            self.assertTrue(any(any(c) for c in r),mode)
    def test_store_import_no_mutation_and_paths(self):
        orig=self.p/'orig';orig.mkdir()
        settings=orig/'settings.json';settings.write_text(json.dumps(self.d['values']));before=settings.read_bytes()
        db.initialise();db.update_values(dict(brightness=75))
        self.assertEqual(settings.read_bytes(),before)
        db.profile('save','星光');db.update_values(dict(brightness=42))
        self.assertEqual(db.profile('apply','星光')['values']['brightness'],75)
        db.profile('rename','星光','新名字');self.assertIn('新名字',db.profiles())
        db.profile('delete','新名字');self.assertEqual(db.profiles(),{})
        d=db.get()
        for k,v in [('media','../x.jpg'),('pixels',[298]),('mode','unknown'),('speed',-1),('paint',{'1':'ttt'})]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                bad=deepcopy(d);bad['layers'][1][k]=v;db.commit(bad)
        self.assertEqual(db.get(),d)
    def test_gif_and_exchange(self):
        red=Image.new('RGB',(40,20),'red');blue=Image.new('RGB',(40,20),'blue')
        img=self.p/'test.gif';red.save(img,save_all=True,append_images=[blue],duration=[100,200],loop=0)
        token=assets._decode(img)['id'];m=LightMap(token)
        self.assertEqual(m.frame(.01)[2,3].tolist(),[255,0,0])
        self.assertEqual(m.frame(.15)[2,3].tolist(),[0,0,255])
        self.assertEqual(m.frame(.32)[2,3].tolist(),[255,0,0])
        d=self.d;d['layers'][0].update(on=True,mode='image',media=token,speed=50,amount=100,opacity=100)
        db.commit(d);f=DesktopEffect(self.lamps,d)
        self.assertEqual(f.frame(.03,0.)[0],(255,0,0));self.assertEqual(f.frame(.12,0.)[0],(0,0,255))
        out=self.p/'demo.light';window=Mock();window.create_file_dialog.return_value=str(out)
        with patch.object(ex.webview,'windows',[window]):self.assertEqual(ex.export_scene(),'demo.light')
        self.assertEqual(ex._import(out),d)
        with self.assertRaises(ValueError):assets.discard(token)
        db.commit(db.standard());assets.discard(token);self.assertFalse(assets.library())
        self.assertEqual(ex._import(out),d)
        self.assertEqual(len(assets.library()),1)
    def test_static_png_alpha(self):
        path=self.p/'single.png'; Image.new('RGBA',(17,4),(200,20,32,0)).save(path)
        info=assets._decode(path)
        self.assertEqual(info['frames'],1);self.assertEqual(LightMap(info['id']).frame(4.).max(),0)
    def test_explicit_tint_start_stop(self):
        class Bus:
            def send(self,c=None):self.val=c
        bus=Bus();called=threading.Event()
        def sample(region):
            called.set();return np.full((20,68,3),[0,255,180],dtype='u1')
        c=assets.Capture(bus,sample)
        self.assertFalse(c.active());self.assertFalse(called.is_set())
        c.start(self.d['screen']);self.assertTrue(called.wait(1));time.sleep(.05)
        self.assertTrue(c.active());self.assertEqual(bus.val.shape,(20,68,3))
        c.stop();self.assertIsNone(bus.val)
    def test_handback_on_launch_failure(self):
        d=device.Device.__new__(device.Device)
        d._ready=Mock(return_value=True)
        with patch.object(device,'HIVE',Path(__file__)),patch.object(os,'startfile',side_effect=OSError('offline')):
            with self.assertRaises(ValueError):d._handoff('game',True)
        self.assertFalse(db.paused())
        with patch.object(device,'HIVE',Path(__file__)),patch.object(os,'startfile') as used:
            d._handoff('game',True);self.assertTrue(db.paused());used.assert_called_once_with(str(Path(__file__)))
    def test_pause_releases_receiver_and_inputs(self):
        store=db.commit(self.d)
        labels=[];done=False;released=False
        class Bus:
            last=0
            def publish(self,state,frame=None):
                nonlocal done
                labels.append(state);self.last=time.monotonic_ns()
                if state=='live':
                    if 'hive' in labels:done=True
                    else:db.set_pause(True)
                if state=='hive':db.set_pause(False)
            def close(self):pass
        class Lights:
            def __init__(self,z):pass
            def __enter__(self):return self
            def display(self,frame):pass
            def __exit__(self,*args):labels.append('release')
        class K:
            mouse_enabled=False
            def enable_mouse(self,v):self.mouse_enabled=v
            def poll(self,a,b):pass
            def close(self):labels.append('inputs-closed')
        deadline=time.monotonic()+2
        def wait(*args):
            time.sleep(.015)
            return done or time.monotonic()>deadline
        with patch.multiple(runtime,Keyboard=K,WirelessLights=Lights,ScreenColors=Mock(),FrameBus=Bus,
                    read_geometry=lambda:(None,self.lamps),hive_sync_active=lambda chip:False),patch.object(sig,'wait',side_effect=wait):
            runtime.work(None)
        self.assertIn('hive',labels)
        self.assertLess(labels.index('release'),labels.index('hive'))
        self.assertLess(labels.index('inputs-closed'),labels.index('hive'))
        self.assertIn('live',labels[labels.index('hive')+1:])
        self.assertEqual(labels[-1],'offline')
