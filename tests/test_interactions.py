"""Regression tests for the interactive gesture engine, migration and handover."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json,sys,os,tempfile,zipfile,unittest
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'backend'),str(root/'backend/g610')]
from made90_effect import read_geometry
from desktop_effect import DesktopEffect
from desktop_exchange import _import
from interactions import MOTIONS
import desktop_device as device
import scene_store as db

class Gestures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,APPDATA=tmp):
            cls.lamps=read_geometry()[1]
        cls.key=np.array([a['lamp_purposes']==1 for a in cls.lamps])
        cls.x=np.array([a['x']/1000 for a in cls.lamps])
        cls.y=np.array([a['y']/1000 for a in cls.lamps])
        cls.usages=[a['input_Binding'] for a in cls.lamps]

    def doc(self,k='echo',m='follow'):
        d=db.standard()
        d['idle']['brightness']=0
        d['values'].update(touch_speed=100,mouse_speed=100,mouse_brightness=100,
                           ambient_brightness=100,mouse_range=100,touch_range=130)
        d['interaction'].update(key=k,mouse=m)
        return db.validate(d)

    def frame(self,f,t):
        a=np.array(f.frame(t,0.))
        self.assertEqual(a.shape,(298,3))
        self.assertTrue(np.all((a>=0)&(a<=255)))
        return a

    def test_six_visually_distinct_fields_for_both_devices(self):
        self.assertEqual(len(MOTIONS),6)
        for mouse in [False,True]:
            patterns=[]
            for mode in MOTIONS:
                f=DesktopEffect(self.lamps,self.doc(mode))
                f.click('left',0) if mouse else f.press(10,0)
                images=np.stack([self.frame(f,t)[self.key] for t in (.12,.28,.42,.51,.63,.75,.86)])
                self.assertGreater(images.max(),110)
                for previous in patterns:
                    self.assertGreater(np.mean(np.abs(previous-images)),2.,mode)
                patterns.append(images)
                self.assertEqual(self.frame(f,1.30).max(),0)
                self.assertFalse(any(f.interactive.channels))

    def test_key_origins_cover_every_usage(self):
        for mode in MOTIONS:
            f=DesktopEffect(self.lamps,self.doc(mode))
            for i,u in enumerate(self.usages):
                if not u:continue
                f.press(u,2*i)
                a=self.frame(f,2*i).max(axis=1)
                self.assertGreater(a[i],195,mode)
                self.assertEqual(a[i],a[self.key].max())

    def test_preserves_direction_and_strip_setting(self):
        for side in ('left','right'):
            for mode in MOTIONS:
                d=self.doc('native',mode)
                d['values'].update(mouse_side=side,mouse_strip=False,mouse_buttons='right')
                f=DesktopEffect(self.lamps,d)
                f.click('left',1.)
                self.assertEqual(self.frame(f,1.03).max(),0)
                f.click('right',2.)
                a=self.frame(f,2.03)
                x=self.x[np.argmax(a.max(axis=1))]
                self.assertTrue(x<60 if side=='left' else x>350,mode)
                self.assertEqual(self.frame(f,2.55)[~self.key].max(),0)
                d['values']['mouse_strip']=True
                f.apply(d);f.click('right',3.)
                self.assertGreater(self.frame(f,3.37)[~self.key].max(),0)

    def test_radius_and_return(self):
        i=self.usages.index(10)
        r=np.hypot(self.x-self.x[i],self.y-self.y[i])
        def centroid(f,p):
            w=self.frame(f,1.14*p).max(axis=1)*self.key
            return np.average(r,weights=w)
        f=DesktopEffect(self.lamps,self.doc('return'));f.press(10,0)
        a,b,c=[centroid(f,p) for p in (.10,.5,.9)]
        self.assertGreater(b,a+55);self.assertGreater(b,c+55)
        f=DesktopEffect(self.lamps,self.doc('echo'));f.press(10,0)
        w=self.frame(f,1.14*.48).max(axis=1)*self.key
        self.assertGreater(w[r<47].max(),110)
        self.assertGreater(w[r>74].max(),110)
        self.assertLess(w[(r>=56)&(r<66)].max(),40)

    def test_no_bleed_and_no_stale_contact_on_type_change(self):
        d=self.doc('echo','embers')
        d['values'].update(gradient_stops=[[0,'#FF0000'],[100,'#FF0000']],
                           mouse_color_mode='custom',mouse_core='#0000FF',mouse_edge='#0000FF')
        f=DesktopEffect(self.lamps,d)
        f.press(10,0)
        self.assertEqual(self.frame(f,.06)[:,1:].max(),0)
        f.click('right',.07)
        both=self.frame(f,.12)
        self.assertGreater(both[:,0].max(),0)
        self.assertGreater(both[:,2].max(),0)
        self.assertFalse(both[:,1].any())
        d['interaction'].update(key='native',mouse='native')
        f.apply(d)
        self.assertEqual(self.frame(f,.13).max(),0)

    def test_coexistence_and_rapid_input(self):
        for mode in MOTIONS:
            d=self.doc(mode)
            d['values'].update(brightness=79,ambient_brightness=37)
            d['idle'].update(brightness=36,mode='breathe')
            d['key_level']=63
            for a,m in zip(d['layers'],('emission','comet','twinkle')):a.update(on=True,mode=m)
            f=DesktopEffect(self.lamps,d)
            for i in range(100):
                f.press(4+i%24,i*.005);f.click('left',i*.005)
            self.assertTrue(all(len(c)<=16 for c in f.interactive.channels))
            for t in (.49,.8,1.1,2.5):
                a=self.frame(f,t)
                self.assertLessEqual(a[self.key].max(),128)
                self.assertLessEqual(a[~self.key].max(),75)
                self.assertTrue(a.any())
            self.assertFalse(any(f.interactive.channels))

    def test_switches_include_reactive_layers(self):
        for m in ('native','echo'):
            d=self.doc(m)
            d['layers'][0].update(mode='emission',on=True)
            d['values'].update(touch_brightness=0,mouse_brightness=0,mouse_color_mode='custom')
            f=DesktopEffect(self.lamps,d);f.press(6,0);f.click('left',0)
            self.assertEqual(self.frame(f,.13).max(),0)
            self.assertFalse(f.contacts)
            d['values'].update(mouse_brightness=100,mouse_strip=False)
            f.apply(d);f.click('right',1.)
            self.assertEqual(self.frame(f,1.2)[~self.key].max(),0)

    def test_migration_copies_data_without_mutating_v1(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);prev=root/'made90';home=root/'made90-v2'
            (prev/'media').mkdir(parents=True)
            d=self.doc();d.pop('interaction')
            d['idle'].update(brightness=36,last_brightness=36)
            for layer,mode in zip(d['layers'],('emission','comet','twinkle')):layer.update(on=True,mode=mode)
            old=json.dumps(d)
            (prev/'scene.json').write_text(old)
            (prev/'library.json').write_text(json.dumps({'A':d,'B':d}))
            t='f'*32+'.json';(prev/'media'/t).write_text('{}')
            with patch.multiple(db,HOME=home,CURRENT=home/'scene.json',LIBRARY=home/'library.json',MEDIA=home/'media'):
                db.initialise()
                self.assertEqual(db.get(),dict(d,interaction=dict(key='native',mouse='native')))
                self.assertEqual(len(db.profiles()),2)
                self.assertTrue((home/'media'/t).exists())
                db.commit(self.doc('petals'))
                db.initialise()
                self.assertEqual(db.get()['interaction']['key'],'petals')
                self.assertEqual((prev/'scene.json').read_text(),old)

    def test_interaction_schema_and_light_import(self):
        for bad in [None,{},dict(key='follow',mouse='follow'),dict(key='echo',mouse='nope'),dict(key=42,mouse='native')]:
            with self.assertRaises(ValueError):db.validate(dict(self.doc(),interaction=bad))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'wave.light'
            for mode in MOTIONS:
                d=self.doc(mode)
                for version in (2,1):
                    if version==1:d.pop('interaction')
                    with zipfile.ZipFile(p,'w') as z:z.writestr('scene.json',json.dumps(d))
                    self.assertEqual(_import(p),db.validate(d))

    def test_distinguish_previous_version(self):
        s=device.sig
        for name,expected in [(s.LEGACY,'originalGame'),(s.PREVIOUS_NORMAL,'previous'),(s.PREVIOUS_GAME,'previousGame'),(s.OWNED,'normal'),(s.ACTIVE,'game')]:
            with patch.object(s,'exists',side_effect=lambda k,**kw:k in (s.STOP,name)):
                self.assertEqual(device.owner(),expected)
