"""Offline regression tests. There is no real HID, OS input or firmware traffic."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from unittest import TestCase
import os, json, tempfile, random, threading, time, math

import lighting_layout as ll
import lighting_worker as work
import lighting_devices as transport
import scene_store as db
import mapped_engine as engine
import map_panel
from key_layouts import PITCH, KEYS, CODES, VKEYS, FN, usage_of
from interactions import MOTIONS
from made90_effect import read_geometry
from desktop_effect import DesktopEffect
from floor_motion import MODES, DYNAMIC
from g610_effect import Effect as Mono, read_lamps
from g610_settings import DEFAULTS as MONO
from sdk_fixture import Fixture
from openrgb import OpenRGBClient

ID='openrgb:'+'e'*20


def layout_points(name):
    caps=ll.TEMPLATES[name]
    us=ll.sorted_caps(caps)
    random.Random(1234).shuffle(us)
    return us,[(caps[u][0]*PITCH,caps[u][1]*PITCH) for u in us]


def lamp_array(template, report=True):
    uses,points=layout_points(template)
    def indices(key):
        u=VKEYS[int(key)]
        return [i for i,a in enumerate(uses) if a==u or (u==40 and a==88)]
    def info(i):
        x,y=points[i]
        return NS(position=NS(x=x*.001,y=y*.001),purposes=1,red_level_count=256,
                  green_level_count=256,blue_level_count=256)
    return NS(lamp_count=len(uses),get_lamp_info=info,supports_virtual_keys=report,
              get_indices_for_key=indices),uses


class Layouts(TestCase):
    def test_keyboard_vocabulary(self):
        for name,use in [('Key: A',4),('KC_LCTRL',224),('Key: Left Windows',227),
          ('Key: Right Shift',229),('Kc_1',30),('Key: Number Pad 1',89),
          ('Key: Number Pad -',86),('Key: Number Pad Enter',88),
          ('Key: Number Pad +',87),('Key: +',46),('Key: -',45),
          ('Key: .',55),('Key: /',56),('Key: \\',49),('Left Arrow',80),
          ('Key: Print Screen',70),('Key: Caps Lock',57),('Key: Fn',FN),
          ('Key: Page Down',78),('Key: Arrow Right',79),('IntlBackslash',100),
          ('小键盘 0',98),('Key: Escape',41),('LED 12',0),('Logo A',0)]:
            self.assertEqual(usage_of(name),use,name)
        self.assertEqual(CODES['KeyG'],10)
        self.assertEqual(CODES['NumpadEnter'],88)

    def test_scrambled_coordinates_and_names(self):
        for name,caps in ll.TEMPLATES.items():
            if not caps:continue
            for report in (False,True):
                dev,want=lamp_array(name,report)
                m=ll.solve(ll.windows(dev))
                self.assertEqual(m['template'],name,(name,report,m['template']))
                got=[a['usage'] for a in m['lamps']]
                self.assertEqual(got,want,(name,report,list(zip(got,want))))
                self.assertEqual(m['assigned'],len(caps)-(FN in caps))
                self.assertEqual(m['located'],len(caps))
                self.assertFalse(m['mono'])
            by_name=ll.solve(ll.demo(name))
            self.assertEqual(by_name['template'],name)

    def test_sparse_matrix_zone_offset_holes_merged_cells_and_reversal(self):
        leds=[NS(id=i,name='Key: '+s) for i,s in enumerate(('Logo','D','W','A','S','Space'))]
        zones=[NS(leds=leds[:1],name='Logo',matrix_map=None),
               NS(leds=leds[1:],name='Keys',matrix_map=[[None,1,0xffffffff],[2,3,0],[4,4,4]])]
        a=ll.openrgb(NS(leds=leds,zones=zones))
        self.assertEqual(a['usages'],[0,7,26,4,22,44])
        self.assertEqual(a['points'],[None,(38.1,19.05),(19.05,0),(0,19.05),(19.05,19.05),(19.05,38.1)])
        m=ll.solve(a)
        self.assertEqual((m['assigned'],m['aux'],m['source']),(5,1,'matrix'))
        zones[-1].matrix_map=[[None,2,None],[3,4,1],[5,5,5]]
        self.assertEqual(a,ll.openrgb(NS(leds=leds,zones=zones)))
        fx=engine.Renderer(m,db.standard())
        fx.press(7,0)
        r=fx.frame(0)
        self.assertEqual(max(range(6),key=lambda i:max(r[i])),1)

    def test_unknown_count_never_declared_mapped(self):
        for n in (1,2,17,60,61,68,83,87,104,108,300,4096):
            raw=ll.descriptor('openrgb',[None]*n,[0]*n)
            m=ll.solve(raw)
            self.assertFalse(m['spatial'])
            self.assertEqual(m['assigned'],0)
            self.assertEqual(m['source'],'unknown')
            if n<110:
                fx=engine.Renderer(m,db.standard())
                dark=fx.frame(0)
                fx.press(4,0)
                self.assertGreater(max(fx.frame(.02)[0]),max(dark[0]))
        with self.assertRaises(ValueError):ll.descriptor('windows',[None]*4097,[0]*4097)

    def test_validate_calibration(self):
        for edit in ({'path':'x'},{'keys':{'-1':4}},{'keys':{'01':32}},{'keys':{'0':True}},
                     {'points':{'2':[0,math.inf]}},{'points':{'0':[None,1]}},
                     {'template':'fake'},{'order':'x'},{'keys':{'60':3}},
                     {'keys':{'61':4}},{'points':{'1':[3,2,1]}}):
            with self.assertRaises(ValueError):ll.validate_edit(edit,61)
        raw=ll.descriptor('openrgb',[None]*61,[0]*61)
        with self.assertRaises(ValueError):ll.solve(raw,dict(order='rows',template='ansi80'))
        m=ll.solve(raw,dict(template='ansi60',order='snake',keys={'0':4},points={'0':[19,20.5]}))
        self.assertEqual(m['lamps'][0]['x_mm'],19)
        self.assertEqual(m['lamps'][0]['usage'],4)
        self.assertEqual(m['lamps'][14]['usage'],49)
        self.assertEqual(m['source'],'manual')
        self.assertEqual(ll.solve(raw)['source'],'unknown')

    def test_multiple_lamps_for_space_and_mono(self):
        raw=ll.descriptor('windows',[(9,0),(31,0),(180,0),(120,15),(110,15)],[4,22,7,44,44],mono=True)
        m=ll.solve(raw)
        f=engine.Renderer(m,db.standard())
        self.assertEqual(f.fx.interactive.keys[44],(115,15))
        f.press(44,.1)
        out=f.frame(.1)
        self.assertTrue(all(c[0]==c[1]==c[2] for c in out))
        self.assertEqual(out[3],out[4])
        self.assertGreater(out[3][0],out[0][0])


class Pattern(TestCase):
    def test_every_floor_and_button_stays_bounded(self):
        lamps=read_geometry()[1]
        sequences=[]
        for mode in MODES:
            d=db.standard()
            d['idle'].update(mode=mode,brightness=36,depth=9,period_seconds=6)
            f=DesktopEffect(lamps,db.validate(d))
            frames=[b''.join(map(bytes,f.frame(i/8,0.))) for i in range(48)]
            self.assertEqual(len(set(frames))==1,mode=='solid',mode)
            self.assertEqual(frames[0],b''.join(map(bytes,f.frame(6.,0.))),mode)
            sequences.append(hash(tuple(frames)))
            self.assertTrue(all(0<max(r)<=116 for r in frames),mode)
            f.press(10,7)
            self.assertGreater(max(map(max,f.frame(7.,0.))),170)
            f.click('left',10.)
            self.assertGreater(max(map(max,f.frame(10.,0.))),170)
            d['idle']['brightness']=0;f.apply(d)
            self.assertFalse(any(map(any,f.frame(15.,0.))))
            d['idle']['brightness']=100;d['values']['brightness']=0;f.apply(d)
            f.press(10,17.)
            self.assertFalse(any(map(any,f.frame(17.,0.))))
        self.assertEqual(len(set(sequences)),len(MODES))

    def test_old_documents_fill_defaults_and_reject_bad_fields(self):
        import floor_motion
        old=db.standard()
        for k in floor_motion.EXTRA:old['idle'].pop(k)
        self.assertEqual(db.validate(old),db.standard())
        for k,v in [('mode','noise'),('density',True),('reverse',2),('accent','red'),('auto_accent','True')]:
            bad=deepcopy(old);bad['idle'][k]=v
            with self.assertRaises(ValueError):db.validate(bad)

    def test_all_physical_layouts_keyboard_mouse_parity(self):
        for t in ll.TEMPLATES:
            if t=='custom':continue
            raw=ll.windows(lamp_array(t)[0])
            m=ll.solve(raw)
            d=db.standard()
            d['idle'].update(brightness=10,mode='tide')
            idx=next(a['id'] for a in m['lamps'] if a['usage']==(92 if t=='pad' else 10))
            u=m['lamps'][idx]['usage']
            for style in ('native',*MOTIONS):
                d['interaction']=dict(key=style,mouse='follow')
                f=engine.Renderer(m,d)
                f.press(u,1.)
                a=f.frame(1.)
                self.assertEqual(len(a),m['count'])
                self.assertEqual(max(range(len(a)),key=lambda i:max(a[i])),idx,(t,style))
                self.assertGreater(max(a[idx]),155,(t,style))
                f.click('right',6.)
                right=f.frame(6.04)
                crest=m['lamps'][max(range(len(right)),key=lambda i:max(right[i]))]['x_mm']
                self.assertGreater(crest,max(p['x_mm'] for p in m['lamps'])*.55,(t,style))
                left=deepcopy(d)
                left['values'].update(mouse_side='left',mouse_buttons='left')
                f.apply(left);f.click('right',11.)
                self.assertLessEqual(max(map(max,f.frame(11.,0.))),45)
                f.click('left',12.)
                r=f.frame(12.05)
                self.assertGreater(max(map(max,r)),48,(t,style))
                f.apply(dict(left,key_level=0))
                self.assertFalse(any(map(any,f.frame(12.15))))

    def test_g610_extension(self):
        caps=read_lamps()
        for mode in MODES:
            f=Mono(caps)
            st=dict(MONO,idle_mode=mode,idle_brightness=18)
            f.configure(st)
            frames=[tuple(f.frame(i/8,0.)) for i in range(64)]
            self.assertEqual(len(set(frames))==1,mode=='solid',mode)
        for style in MOTIONS:
            f=Mono(caps)
            f.configure(dict(MONO,key_style=style,mouse_style='follow'))
            f.press(10,1)
            a=f.frame(1.,0.)
            self.assertGreater(a[f.key_index[10]],200,style)
            f.click('left',6.)
            self.assertGreater(max(f.frame(6.,0.)),100,style)
            self.assertEqual(max(f.frame(12.,0.)),0)

    def test_no_accidental_transfer_of_coordinates_or_assets(self):
        d=db.standard()
        d['layers'][0].update(mode='paint',paint={'297':'#A4C5E7'},zone='custom',pixels=[297],on=True)
        no=engine.portable(d)
        self.assertFalse(any(a['on'] for a in no['layers']))
        self.assertTrue(d['layers'][0]['on'])
