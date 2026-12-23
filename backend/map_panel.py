"""Data-only interface shared by the editor and LightingCtl."""
import base64
from threading import RLock
import math,time
import lighting_devices
import lighting_worker as worker
import lighting_layout as layout
import mapped_engine as mapped


class Panel:
    def __init__(self):
        self.lock=RLock()
        self.target=self.raw=self.model=self.bus=self.renderer=None
        self.noise=self.next_beat=0.

    def close(self):
        with self.lock:
            if self.bus:self.bus.close()
            self.bus=None
            self.target=self.raw=self.model=self.renderer=None

    def _open(self,target,initial):
        if target.startswith('demo:'):
            raw=layout.demo(target[5:])
            value=dict(model=layout.solve(raw),scene=mapped.portable(initial or mapped.store.standard()),revision='')
        else:
            worker.mapped_path(target)
            raw=lighting_devices.topology(target)
            with worker.guard():
                value=worker.configuration(target,raw,initial)
        fx=mapped.Renderer(value['model'],value['scene'])
        self.close()
        self.target,self.raw,self.model,self.renderer=target,raw,value['model'],fx
        self.noise=self.next_beat=0.
        if not target.startswith('demo:'):
            self.bus=mapped.FrameBus(target,raw['signature'])
        return value

    def preview(self,p):
        t=time.monotonic()
        fx=self.renderer
        if type(p.get('key')) is int:fx.press(p['key'],t)
        if p.get('button') in ('left','right'):fx.click(p['button'],t)
        if p.get('beat'):self.noise=t+3.2
        if self.noise>t or p.get('music'):
            bands=[.026+level*(.5+.5*math.cos(t*rate))**3
                    for level,rate in ((.32,10.8),(.23,8.5),(.17,12))]
            hits=[(t,.88)] if t>=self.next_beat else []
            if hits:self.next_beat=t+.58
            cols=fx.frame(t,sum(bands)/3,hits,bands,bands)
        else:cols=fx.frame(t,0.)
        return base64.b64encode(b''.join(map(bytes,cols))).decode('ascii')

    def call(self,p,initial=None):
        with self.lock:
            target=p.get('id')
            op=p['op']
            if op=='catalogue':return layout.catalogue()
            if op=='close':return self.close()
            if not isinstance(target,str):raise ValueError('设备无效')
            if op=='open':return self._open(target,initial)
            if target!=self.target or self.raw is None or p.get('signature')!=self.raw['signature']:
                raise ValueError('设备有变化，请重新选择键盘')
            if op=='frame':return self.bus.read(p.get('after','')) if self.bus else dict(state='offline')
            if op=='preview':return self.preview(p)
            if op=='inspect':return layout.solve(self.raw,p['edit'])
            demo=target.startswith('demo:')
            if op=='locate' and not demo:
                return worker.mapped_command(op,target,self.raw,p)
            if op not in ('save','start') or demo and op=='start':
                raise ValueError('此操作不适用于当前键盘')
            if demo:
                result=dict(scene=mapped.portable(p['scene']),model=layout.solve(self.raw,p['edit']),revision='')
            else:
                result=worker.mapped_command(op,target,self.raw,p)
            if result['model']['edit']!=self.model['edit']:
                self.renderer=mapped.Renderer(result['model'],result['scene'])
            else:
                self.renderer.apply(result['scene'])
            self.model=result['model']
            return result
