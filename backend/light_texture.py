"""Panel produces downsampled LED colour fields. Workers only read fixed-size RGB.
No image parsers or screen capture APIs are needed in the administrator worker.
"""
import mmap,struct,time,os
from pathlib import Path
import numpy as np
from made90_ipc import Mutex
from scene_store import MEDIA

W,H=68,20
BYTES=W*H*3
MAX=240
SIG=b'LPX1'
HEADER=struct.Struct('<4sI')
FRAME=struct.Struct('<Q')
class LightMap:
    def __init__(self,token):
        if len(token)!=32 or any(c not in '0123456789abcdef' for c in token):raise ValueError('无效素材')
        p=MEDIA/(token+'.lpx')
        if p.is_symlink() or os.path.isjunction(MEDIA):raise ValueError('请使用本地素材目录')
        with p.open('rb') as f:
            sig,count=HEADER.unpack(f.read(HEADER.size))
            if sig!=SIG or not 1<=count<=MAX:raise ValueError('无效灯图')
            durations=np.frombuffer(f.read(count*2),dtype='<u2')
            if len(durations)!=count or np.any(durations<20):raise ValueError('无效帧时长')
            self.ends=np.cumsum(durations)*.001
            self.frames=np.frombuffer(f.read(count*BYTES),dtype='u1').reshape(count,H,W,3)
            if f.read(1):raise ValueError('无效灯图大小')
    def frame(self,t):
        return self.frames[np.searchsorted(self.ends,t%self.ends[-1],side='right')%len(self.ends)]

class ScreenColors:
    """Only 68 x 20 RGB averages in RAM. Invalid after 1.6 s, or immediately on stop."""
    def __init__(self):
        self.m=Mutex('Desktop.TintGuard')
        self.map=mmap.mmap(-1,FRAME.size+BYTES,tagname=r'Local\LightingDesktop.Tint.1')
    def send(self,small=None):
        buf=FRAME.pack(time.monotonic_ns() if small is not None else 0)+(small.tobytes() if small is not None else bytes(BYTES))
        if len(buf)!=len(self.map):raise ValueError('错误色块尺寸')
        with self.m.locked():self.map[:]=buf
    def read(self):
        with self.m.locked():buf=self.map[:]
        if 0<=time.monotonic_ns()-FRAME.unpack_from(buf)[0]<1_600_000_000:
            return np.frombuffer(buf[FRAME.size:],dtype='u1').reshape(H,W,3)
    def close(self):
        self.map.close();self.m.close()
