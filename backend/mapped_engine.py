"""Common, geometry-aware preview and live renderer for LumaFlow keyboards."""
import base64
from collections import defaultdict
from copy import deepcopy
import math
import mmap
import struct
import time

import scene_store as store
from desktop_effect import DesktopEffect
from made90_ipc import Mutex
from key_layouts import FN
import lighting_layout as layout


def portable(scene):
    """Only portable, input/colour/music settings cross device boundaries."""
    checked=store.validate(deepcopy(scene))
    checked['layers']=[store.layer(i) for i in range(3)]
    checked['screen']=store.scene()['screen']
    return checked


def corrected(raw, saved):
    changed=bool(saved and saved.get('signature')!=raw['signature'])
    result=layout.solve(raw,None if changed else saved.get('edit'))
    result['changed']=changed
    return result


class Renderer:
    def __init__(self,model,scene):
        self.model=model
        self.total=model['count']
        self.index=[]
        self.unplaced=[]
        self.keys=set()
        self.fallback=[-100.,-100.]
        self.aux=set()
        groups=defaultdict(list)
        lamps=[]
        # Never turn the on-screen placeholders into physical neighbours.
        for a in model['lamps']:
            if a['zone']!='key':self.aux.add(a['id'])
            if a['basis']=='unplaced':
                self.unplaced.append(a['id'])
                continue
            k=a['zone']=='key'
            u=a['usage'] if k and a['usage']!=FN else 0
            if u:
                self.keys.add(u)
                groups[u].append(len(lamps))
            self.index.append(a['id'])
            lamps.append(dict(input_Binding=u,lamp_purposes=1 if k else 2,
                              x=round(a['x_mm']*1000),y=round(a['y_mm']*1000)))
        if not any(x['lamp_purposes']==1 for x in lamps):
            # A single virtual cell supplies only the breathing floor.
            lamps=[dict(input_Binding=0,lamp_purposes=1,x=0,y=0)]
            self.index=[]
            self.unplaced=list(range(self.total))
        self.fx=DesktopEffect(lamps,portable(scene))
        for u,ids in groups.items():
            if len(ids)<2:continue
            # Several physical lights can share one logical key (e.g. Space).
            x,y=(sum(lamps[i][a] for i in ids)/len(ids)/1000. for a in ('x','y'))
            self.fx.interactive.keys[u]=(x,y)
            self.fx.from_key[u]=[math.hypot(p['x']/1000.-x,
                                 p['y']/1000.-y if p['lamp_purposes']==1 else 0) for p in lamps]
        self.apply(scene)

    def apply(self,scene):
        doc=portable(scene)
        if not self.model['aux'] and doc['audio']['range']=='ambient':
            doc['audio']['range']='all'
        self.doc=doc
        self.fx.apply(doc)
        if not self.fx.touch_gain:self.fallback[0]=-100.
        if not self.fx.mouse_enabled:self.fallback[1]=-100.

    def press(self,usage,now):
        if not self.fx.touch_gain:return
        if usage==50 and 49 in self.keys:usage=49
        elif usage==49 and 49 not in self.keys and 50 in self.keys:usage=50
        if usage in self.keys and self.model['spatial']:
            self.fx.press(usage,now)
        elif not self.keys or not self.model['spatial']:
            self.fallback[0]=now

    def click(self,button,now):
        fx=self.fx
        if button in ('left','right') and fx.mouse_enabled and fx.mouse_buttons in ('both',button):
            if self.model['spatial']:
                fx.click(button,now)
            else:
                self.fallback[1]=now

    def frame(self,now,*audio):
        if not audio:audio=(0.,)
        fx=self.fx
        rendered=fx.frame(now,*audio)
        if len(self.index)==self.total:result=rendered
        else:
            # Unlocated lamps have no artificial location. Mirror only the floor.
            floor=next((v for v,is_aux in zip(fx._base,fx.ambient) if not is_aux),(0,0,0))
            base=tuple(round(x*self.doc['key_level']*.01) for x in floor)
            accent=tuple(round(x*self.doc['values']['ambient_brightness']*.01) for x in floor)
            result=[accent if i in self.aux else base for i in range(self.total)]
            for idx,rgb in zip(self.index,rendered):result[idx]=rgb
        for ch,stamp in enumerate(self.fallback):
            age=(now-stamp)*(fx.mouse_speed if ch else fx.touch_speed)
            if not 0<=age<.85:continue
            v=(1.-age/.85)**3*(fx.mouse_gain if ch else fx.touch_gain)
            color=fx._mouse_crest if ch else fx._touch_crest
            for i,rgb in enumerate(result):
                if ch and i in self.aux and not fx.mouse_strip:continue
                cap=round(255*fx.brightness*(self.doc['values']['ambient_brightness'] if i in self.aux else self.doc['key_level'])*.01)
                result[i]=tuple(max(0,min(255,round(x+(cap-x)*v*y))) for x,y in zip(rgb,color))
        if self.model['mono']:
            result=[(max(rgb),)*3 for rgb in result]
        return result


class FrameBus:
    """Latest frame in volatile session memory. No user input or frame log."""
    header=struct.Struct('<QH')
    size=header.size+4096*3

    def __init__(self,target,signature):
        name='LumaFlow3.'+layout.digest([target,signature])
        self.lock=Mutex(name)
        self.mem=mmap.mmap(-1,self.size,tagname='Local\\'+name)

    def publish(self,frame):
        raw=b''.join(map(bytes,frame))
        if len(raw)!=len(frame)*3 or not 1<=len(frame)<=4096:
            raise ValueError('灯珠帧无效')
        data=self.header.pack(time.monotonic_ns(),len(frame))+raw
        with self.lock.locked():
            self.mem[:len(data)]=data

    def read(self,after=''):
        with self.lock.locked():
            seq,n=self.header.unpack_from(self.mem)
            if not 0<n<=4096 or not 0<=time.monotonic_ns()-seq<5_000_000_000:
                return dict(state='offline')
            data=self.mem[self.header.size:self.header.size+3*n] if str(seq)!=str(after) else None
        result=dict(state='live',seq=str(seq))
        if data:result['rgb']=base64.b64encode(data).decode('ascii')
        return result

    def close(self):
        self.mem.close()
        self.lock.close()
