"""LumaFlow · spatial floor. A separate layer below all existing reactions.

Every pattern loops continuously with a deterministic phase. No input state
is consumed and no user layer slots are occupied.
"""
import colorsys
import math
import numpy as np

MODES={
    'solid':('常亮','保持同一种颜色和亮度。'),
    'breathe':('呼吸','柔和明暗，左右两侧可错开时间。'),
    'tide':('潮汐流光','两道宽阔的光带横向流过。'),
    'aurora':('极光漫游','两种颜色交叠成舒缓的弧形光幕。'),
    'starlit':('星河微闪','星点在不同键位依次亮起、淡去。'),
    'pond':('湖心涟漪','细柔的同心圆从键盘中心向外荡开。'),
    'heartbeat':('心跳双拍','一强一弱，两次柔和脉动后稍作停顿。'),
    'dawn':('晨昏渐变','底色与副色在整个键盘上渐变交替。'),
    'comets':('彗星穿梭','两道带着长尾的亮光沿对角线掠过。'),
    'mist':('云雾浮动','大小不同的光斑像云雾一样缓慢漂移。'),
}
EXTRA=dict(accent='#64D5FF',auto_accent=True,reverse=False,density=50)
DYNAMIC=tuple(MODES)[2:]
TAU=math.tau


def rgb(color):
    return np.array(list(bytes.fromhex(color[1:])),dtype=float)/255.


def accent_for(color):
    r,g,b=rgb(color)
    h,s,v=colorsys.rgb_to_hsv(r,g,b)
    # Select a neighbouring hue, favouring the blue / violet family.
    turn=.145 if h<.7 else -.145
    return '#%02X%02X%02X'%tuple(round(c*255) for c in
                  colorsys.hsv_to_rgb((h+turn)%1.,max(.38,s*.86),v))


def normalize(arr):
    return (arr-arr.min())/max(1.,np.ptp(arr))


class Floor:
    def __init__(self,x,y,keys):
        x=np.asarray(x,dtype=float)
        y=np.asarray(y,dtype=float)
        k=np.asarray(keys,dtype=bool)
        self.x=normalize(x)
        self.y=np.where(k,(y-y[k].min())/max(1.,np.ptp(y[k])),-.19)
        width=max(19.,np.ptp(x[k]))
        height=max(19.,np.ptp(y[k]))
        self.d=np.hypot((self.x-.5)*width,(self.y-.5)*height)/max(width,height)
        i=np.arange(len(x))
        self.noise=np.mod(np.sin(i*13.161+.351)*71436.199,1.)
        self.rate=1+np.floor(np.mod(np.cos(i*33.074+.29)*23171.87,1.)*3)
        self.t0=None
        self.tick=None
        self.mode='solid'

    def configure(self,doc):
        self.mode=doc['mode']
        self.tick=None
        self.seconds=doc['period_seconds']
        self.sign=-1 if doc.get('reverse') else 1
        self.freq=.45+1.10*doc.get('density',50)*.01
        self.level=doc['brightness']*.01
        self.depth=doc['depth']*.01
        self.a=rgb(doc['color'])
        self.b=rgb(accent_for(doc['color']) if doc.get('auto_accent',True) else doc['accent'])
        self.mono=self.mode in ('solid','breathe') or not doc['brightness']

    def field(self,t):
        x,y,f=self.x,self.y,self.freq
        rad=TAU*t
        s=np.sin;c=np.cos
        if self.mode=='tide':
            a=.5+.5*c(TAU*(1.8*f*x+.21*y)-rad)
            return a**1.5,a
        if self.mode=='aurora':
            fold=.29*s(TAU*x*f+rad)+.13*c(TAU*y+2*rad)
            a=.5+.5*s(TAU*(fold+.73*y-f*x)+rad)
            b=.5+.5*c(TAU*(.56*f*x+.41*y)+rad)
            return .64*a+.36*b,.15+.85*b
        if self.mode=='starlit':
            a=(.5+.5*c(TAU*(self.noise+t*self.rate)))**(23.-12*f)
            return .19+.81*a, a*.9
        if self.mode=='pond':
            a=.5+.5*c(TAU*(4.6*f*self.d-t))
            return a**2.3,.15+.85*a**1.45
        if self.mode=='heartbeat':
            beat=(.5+.5*c(rad-.63))**18+.65*(.5+.5*c(rad-1.81))**26
            return np.full_like(x,beat),np.full_like(x,beat*.66)
        if self.mode=='dawn':
            a=.5-.5*c(rad)
            return np.full_like(x,.5+.5*s(rad)),np.full_like(x,a)
        if self.mode=='comets':
            p=np.mod(t-1.36*f*x-.29*y,1.)
            head=np.minimum(p,(1.-p)*3.7)
            a=np.exp(-((head/.18)**1.5))
            return a,a
        if self.mode=='mist':
            a=.5+.18*s(TAU*.83*(x+y)*f+rad)+.17*c(TAU*1.58*(x-y*.65)*f+rad*2)+.15*c(TAU*2.1*x*f-rad)
            return a,.5+.5*s(5*x-2.7*y+rad)
        raise ValueError('未知底光模式')

    def intensity(self,field):
        if not self.level:return np.zeros_like(field)
        # At extreme brightnesses the light still moves on the available side.
        lo=max(.01,self.level-self.depth)
        hi=min(1.,self.level+self.depth)
        return lo+(hi-lo)*np.clip(field,0,1)

    def render(self,now,cap):
        if self.mono:return None
        if self.t0 is None:self.t0=now
        frame=math.floor((now-self.t0)*24+1e-7)
        if frame==self.tick:return None
        self.tick=frame
        field,blend=self.field((self.sign*frame/(24*self.seconds))%1.)
        mix=self.a+(self.b-self.a)*np.clip(blend[:,None],0,1)
        return np.rint(np.clip(mix,0,1)*self.intensity(field)[:,None]*cap).astype(int).tolist()
