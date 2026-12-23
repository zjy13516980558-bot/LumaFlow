"""Original vectorized RGB effects for an irregular keyboard and three-row light curtain.
A prepared recipe has one colour lookup and a spatial mask. Time is in seconds.
"""
import math, colorsys
import numpy as np
from numpy import sin,cos,abs as ab,exp,sqrt,maximum as mx,minimum as mn
from catalog import PALETTES, REACTIVE, MUSICAL
from light_texture import LightMap,W,H
import struct

T=math.tau
def clip(a):return np.clip(a,0.,1.)
def wave(z):return .5+.5*cos(T*z)
def frac(z):return z-np.floor(z)
def noisy(z):return frac(sin(z*127.1+311.7)*43758.5453123)
def bell(z,b):return exp(-((z/b)**2))
def near(z):return ab(frac(z+.5)-.5)
def beam(z,width):return bell(near(z),width)
def trail(z,width):return exp(-frac(z)/width)
def table(colors,hue=0):
    stops=[colorsys.hsv_to_rgb((h+hue/360)%1.,s,v) for h,s,v in
           (colorsys.rgb_to_hsv(*(i/255. for i in bytes.fromhex(col[1:]))) for col in colors)]
    return np.stack([np.interp(np.linspace(0,1,512),np.linspace(0,1,len(stops)),cs) for cs in zip(*stops)],axis=1)
def saturate(rgb,factor):
    if factor==1:return rgb
    gray=(rgb[:,0]*.2126+rgb[:,1]*.7152+rgb[:,2]*.0722)[:,None]
    return clip(gray+(rgb-gray)*factor)

class Surface:
    def __init__(self,lamps):
        self.i=np.arange(len(lamps))
        self.x=np.asarray([l['x']/1000 for l in lamps],dtype=float)
        self.y=np.asarray([l['y']/1000 for l in lamps],dtype=float)
        self.key=np.array([l['lamp_purposes']==1 for l in lamps])
        self.strip=~self.key
        self.x=(self.x-self.x.min())/max(1.,np.ptp(self.x))
        y=self.y[self.key]
        self.y=(self.y-y.min())/max(1.,np.ptp(y))
        self.row=np.where(self.i<165,0,np.where(self.i<230,1,2))
        self.y=np.where(self.key,self.y,self.row/2)
        self.mediaY=np.where(self.key,.25+.75*self.y,.015+.075*self.row)
        self.seed=noisy(self.i+.38)
        self.zeros=np.zeros(len(lamps))
    def mask(self,z,pixels=()):
        if z=='custom':return np.isin(self.i,pixels)
        if z=='key':return self.key
        if z=='ambient':return self.strip
        return np.ones(len(self.i),dtype=bool)

class Recipe:
    def __init__(self,g,a,palette):
        self.g=g;self.a=a;self.mode=m=a['mode']
        self.mask=g.mask(a['zone'],a['pixels'])
        if m=='paint':
            self.paint=np.zeros((len(g.x),3))
            self.mask&=np.isin(g.i,[int(i) for i in a['paint']])
            for i,col in a['paint'].items():
                self.paint[int(i)]=np.array(list(bytes.fromhex(col[1:])))/255.
        self.alpha=(a['opacity']*.01*self.mask)[:,None]
        self.blend=a['blend'];self.gain=a['amount']*.01
        self.speed=a['speed']*.01
        self.sat=a['saturation']*.01
        self.rate=0 if not self.speed else (.042+1.24*self.speed**1.55)*(-1 if a['reverse'] else 1)
        self.scale=.27+a['scale']*.024
        self.width=.026+a['width']*.0032
        self.arms=a['arms']
        x=(g.x-a['x']*.01);y=(g.y-a['y']*.01)*np.where(g.key,.44,.205)
        angle=math.radians(a['angle'])
        self.x=x*cos(angle)+y*sin(angle)+.5
        self.y=(-x*sin(angle)+y*cos(angle))*2.27+.5
        self.r=np.hypot(x,y)
        self.phi=np.arctan2(y,x)/T-angle/T
        self.rand=g.seed
        self.col=np.floor(self.x*(12+18*self.scale))
        scheme=a['scheme']
        if scheme=='跟随水波':colors=[z[1] for z in palette]
        elif scheme=='随机':colors=PALETTES['彩虹']
        else:colors=PALETTES.get(scheme,a['colors'][:{'单色':1,'双色':2}.get(scheme,3)])
        self.colors=table(colors,a['hue'])
        self.media=None
        if m=='image' and a['media']:
            try:self.media=LightMap(a['media'])
            except (ValueError,OSError,struct.error):pass
        uv=(g.x,g.mediaY) if a['zone']=='all' else (g.x,g.y)
        zoom=a['zoom']*.01
        u=(uv[0]-.5)/zoom+a['panx']*.01
        v=(uv[1]-.5)/zoom+a['pany']*.01
        self.inside=((u>=0)&(u<=1)&(v>=0)&(v<=1))[:,None]
        self.u=np.rint(clip(u)*(W-1)).astype(int)
        self.v=np.rint(clip(v)*(H-1)).astype(int)

    def render(self,clock,fx,screen):
        g=self.g;m=self.mode
        t=clock*self.rate
        x=self.x;y=self.y;r=self.r;q=self.phi;z=self.rand
        k=self.scale;w=self.width;n=self.arms
        dx=x-.5;dy=y-.5
        p=x*k-t;v=y*k-t
        chroma=frac(p*.7+.15*y)
        a=1.
        if m=='paint':return saturate(self.paint,self.sat)*self.gain
        if m in ('screen','image'):
            if m=='screen':picture=screen
            elif self.media is None:picture=None
            else:picture=self.media.frame(clock*self.speed*2*(-1 if self.a['reverse'] else 1))
            if picture is None:return None
            return saturate(picture[self.v,self.u,:]/255.,self.sat)*self.gain*self.inside
        if m in REACTIVE:
            a=g.zeros.copy();chroma=g.zeros.copy()
            for start,dist,mouse in fx.contacts:
                age=clock-start
                if not 0<=age<3.6:continue
                # distance is a projected millimetre map, normalised to board width.
                d=dist[0];xx=dist[1];yy=dist[2]
                progress=age*(.38+self.speed*1.5)
                if progress>=1:continue
                fade=1-progress**2
                radius=progress*(.14+.32*k)
                if m=='reverseRipple':radius=(1-progress)*(.14+.32*k)
                if m=='bloom':power=(bell(d-radius,w*.34)+.52*bell(d-radius*.6,w*.16)+.85*bell(d,w*.54)*fade)
                elif m=='respond':power=bell(d,w*(1+.5*progress))*fade
                elif m=='press':power=1.*(d<.011)
                elif m=='shadow':power=bell(d,w*.8)
                elif m=='emission':power=bell(d-radius,w*.5)*wave(np.arctan2(yy,xx)*n/T)**3
                elif m=='cross':power=bell(mn(ab(xx),ab(yy)),.012)*bell(d-radius,w*.48)
                elif m=='keyTrail':power=bell(yy,.02+w*.1)*bell(xx-(-1 if self.a['reverse'] else 1)*radius,w*.65)
                elif m=='rainbowTap':power=beam((d-radius)*4,w*1.3)*clip(1-d*1.6)
                else:power=bell(d-radius,w*.4)
                b=clip(power)*fade
                if mouse and not fx.mouse_strip:b[g.strip]=0.
                hue=frac(2*d-progress+.06*start) if m=='rainbowTap' else clip(d*2.4+.46*progress)
                chroma=np.where(b>a,hue,chroma);a=mx(a,b)
            if m=='shadow':a=1.-a
        elif m in MUSICAL:
            en=fx.energy
            vals=fx.spectral
            pos=clip(x)*2
            amp=np.interp(pos,(0,1,2),vals)
            height=1-clip(y)
            direction=getattr(self,'direction','up')
            if direction=='both':height=ab(2*height-1)
            elif direction=='down':height=1-height
            span=getattr(self,'span',1.)
            if m=='spectrum':
                a=clip((amp*span-height)*(2.5+1.5/w)+.5)*clip(amp*3)
                chroma=clip(height+.07*amp)
            elif m=='diffuse':
                a=bell(r-en*.47*span,w*.68)*clip(en*3)+.5*en*clip(1-r*2)
                chroma=clip(r*2.1)
            elif m=='fireworks':
                a=g.zeros.copy()
                for j,(s,intensity) in enumerate(fx.attacks[-8:]):
                    age=(clock-s)*(.6+2*self.speed)
                    if 0<=age<1:
                        xx=x-noisy(s);yy=(y-noisy(s+.6))*.43
                        a=mx(a,clip(intensity*1.8)*(1-age)*bell(np.hypot(xx,yy)-age*.5*span,w*.4)*(.25+.75*wave(np.arctan2(yy,xx)*n/T)))
                a=mx(a,.6*en*wave(q*n-t)*bell(r-en*.3,w*.5))
                chroma=frac(q+.3*t) if getattr(self,'random',True) else clip(r*2)
            elif m=='kaleido':
                petal=wave(n*q-1.6*t+r*k*3)
                a=clip(en*1.75)*(.15+.85*petal)*bell(r-.25*en*span-.1*petal,w*1.6)
                chroma=clip(petal*.7+.3*en)
            elif m=='bars':a=clip(amp*2)*wave(x*n+amp*2-t)**4;chroma=clip(amp+.1*y)
            elif m=='voice':a=en;chroma=g.zeros
            else:a=en*(.6+.4*wave(p));chroma=frac(p+en)
        elif m=='solid':chroma=g.zeros
        elif m=='breathe':chroma=g.zeros;a=.08+.92*wave(t)
        elif m=='gradient':chroma=clip(x)
        elif m=='gradBreath':chroma=clip(x);a=.1+.9*wave(t)
        elif m=='cycle':chroma=g.zeros+wave(t)
        elif m=='rainbow':chroma=frac(x*k+.2*t)
        elif m=='flow':chroma=frac(p)
        elif m=='wave':chroma=frac(p+.16*sin(T*(y+k*.5*x-t)));a=.7+.3*wave(v)
        elif m=='mood':chroma=frac(.17*x+.45*t)
        elif m=='duo':chroma=(frac(x*8+y*4+t)>.5).astype(float)
        elif m=='blink':chroma=g.zeros;a=.15+.85*clip((wave(t)-.45)*10.)
        elif m=='rgb':chroma=g.zeros+(math.floor((t%1)*3)/2)
        elif m=='twinkle':a=.075+.925*wave(z*3+t*(1+z))**12;chroma=z
        elif m=='holiday':chroma=(frac(3*x*k+.25*dy+t)>.5).astype(float);a=.7+.3*wave(t+z)**2
        elif m=='charge':a=clip((frac(t)-x)*30);chroma=clip(x)
        elif m=='water':a=.1+.9*beam(r*4*k-t,w);chroma=wave(r*2*k-t)
        elif m=='halo':a=bell(r-.52*frac(t),w*.52);chroma=clip(1-r*1.9)
        elif m=='center':a=clip(w/(r+.02))*wave(r*10*k+2*t)**.6;chroma=frac(r*2+t)
        elif m=='electric':a=beam(r*5*k-t+.06*sin(11*q*T+t*5),w*.68);chroma=wave(q+t)
        elif m=='sine':a=bell(dy-.39*sin(p*T),w*1.45);chroma=wave(p)
        elif m=='electro':a=.1+.9*wave(2*v+1.2*sin(p*T))**4;chroma=frac(v*.5+.3*cos(p*T))
        elif m=='colorwave':a=.4+.6*wave(2*p+.5*y);chroma=wave(p+y*.27)
        elif m=='spiral':a=.15+.85*wave(q*n+r*3*k-t)**3;chroma=frac(q+r*3*k-t*.4)
        elif m=='vortex':chroma=frac(2*q+3*r*k+t);a=.18+.82*wave(q*n+3*r*k+t)
        elif m=='swirl':chroma=frac(q-r*k*.9-t)
        elif m=='field':a=beam(r*6*k+.43*cos(T*(2*q+t)),w)*(.6+.4*wave(q*2));chroma=wave(2*q+t)
        elif m=='pinwheel':chroma=frac(q*n-t+r*.85);a=.4+.6*wave(q*n-t+r*.85)
        elif m=='windmill':a=beam(q*n-t,w);chroma=clip(r*2)
        elif m=='dual':chroma=wave(q-t+r*k);a=.4+.6*wave(2*q-2*t)
        elif m=='rings':
            d1=np.hypot(dx-.19,dy*.42);d2=np.hypot(dx+.19,dy*.42)
            a=mx(beam(d1*4*k-t,w),beam(d2*4*k-t,w));chroma=wave((d1-d2)*1.6)
        elif m=='lissajous':
            a=g.zeros.copy()
            for dt in np.linspace(0,.23,16):
                a=mx(a,bell(dx-.43*sin((t-dt)*T*2),w*.43)*bell(dy-.44*sin((t-dt)*T*3+.68),w)*(1-3*dt))
            chroma=frac(t+x)
        elif m=='heart':
            xx=dx*3.1;yy=-dy*2.3+.23
            a=clip(1-((xx*xx+yy*yy-1)**3-xx*xx*yy**3)*20)*(.38+.62*wave(t)**3);chroma=clip(r*2)
        elif m=='arrow':a=beam(p+.42*ab(dy),w);chroma=clip(1-ab(dy)*2)
        elif m=='beam':a=trail(t-x*k-.3*y,w)*(.35+.65*wave(y*4-t)**6);chroma=wave(x+t)
        elif m=='flight':a=trail(t-x*k-noisy(np.round(y*5)),w*.62);chroma=frac(y+.4*t)
        elif m=='shuttle':a=beam(p+(np.round(y*5)%2)*2*t,w*.44);chroma=clip(y)
        elif m=='diagonal':chroma=frac(p+y*k*.53);a=.22+.78*wave(chroma)
        elif m=='rush':chroma=frac(p+.16*sin(T*(2*p+y)));a=.55+.45*wave(p*2)
        elif m=='advance':chroma=frac(np.floor(x*16-8*t)/6+.28*y);a=wave(x*4-t)**.35
        elif m=='loop':chroma=frac(x*k-t*.7);a=.09+.91*beam(p,w*1.5)
        elif m=='river':chroma=frac(p*.8+.1*sin(y*5+t*3));a=.53+.47*wave(v+p+.3)
        elif m=='bounce':a=bell(x-wave(t),w*.7);chroma=clip(y*.52+x*.48)
        elif m=='snake':a=trail(t-x*.62-.1*np.floor(y*5),w)*wave(y+2*x-t);chroma=frac(t-y)
        elif m=='knight':a=bell(x-wave(t),w)+.34*bell(x-wave(t-.06),w);chroma=wave(x-.15*t)
        elif m=='laser':a=beam(x*k-.4*y-t,w*.38);chroma=clip(x)
        elif m=='sineWalk':a=bell(x-wave(t),w)*bell(y-wave(2*t+.1),w*1.8);chroma=wave(y+t)
        elif m=='wander':a=bell(x-.5-.26*sin(t*4)-.17*cos(t*2.3),w*1.2);chroma=frac(.22*y+t*.6)
        elif m=='refraction':chroma=frac(p+.82*ab(dy));a=.35+.65*wave(p-.82*ab(dy))
        elif m=='saw':chroma=frac(p*3);a=.16+.84*frac(p*3)
        elif m=='dna':a=mx(bell(dy-.37*sin(T*p),w),bell(dy+.37*sin(T*p),w));chroma=clip(.5+dy*sin(T*p))
        elif m=='zebra':chroma=clip(wave(p*4+.56*sin(6*y))*8-3);a=.32+.68*chroma
        elif m=='grid':a=.12+.88*wave(y*k*2-t)*wave(x*k*5+t);chroma=frac(x+y+t*.33)
        elif m=='aurora':
            ribbon=.28*sin(x*5*k+1.42*t)+.16*sin(x*12*k-4*t)
            a=.15+.66*bell(dy-ribbon,.15+w*1.6)+.17*wave(p*3+y)
            chroma=clip(.48+.28*sin(5*x+1.5*t)+.24*sin(3*y+3*t))
        elif m=='cloud':chroma=clip(.52+.23*cos(p*6+y*3)+.23*sin(11*x-1.6*t+sin(v*2)));a=.32+.68*chroma
        elif m=='flame':
            hot=.66+.27*sin(18*x+4*t)+.09*sin(30*x-t)+.18*wave(z+2*t)
            a=clip((y+hot-1)*2);chroma=clip(a*.9+wave(z+t)*.18)
        elif m=='lava':chroma=clip(.5+.28*cos(r*17-3*t)+.22*sin(k*8*x+cos(5*y+t)));a=.2+.8*chroma
        elif m=='rain':a=trail(t*(.64+noisy(self.col))-y*.86-noisy(self.col+.1),w*.7);chroma=wave(self.col*.13+.3*t)
        elif m=='matrix':a=trail(t*(1+noisy(self.col))-y*.68-noisy(self.col),w)*(.24+.76*wave(z+2*t));chroma=clip(a+.17)
        elif m=='meteor':a=trail(t-x*.81-y*.34,w*.69)*bell(y-.5-.36*sin(3*t),.22);chroma=clip(1-a)
        elif m=='comet':a=trail(t-x*.84,w);chroma=clip(a)
        elif m=='stars':a=.09+.91*wave(z-t*(.43+z))**(12+k*6);chroma=frac(z+.21*t)
        elif m=='storm':
            strike=wave(t)**10
            a=strike*(.18+.82*bell(x-noisy(np.floor(t+.5))-.17*sin(y*12+4*t),w*.5));chroma=clip(.3+strike*.6+z*.1)
        elif m=='spark':a=wave(t*1.27+z)**24*wave(z*3+t*.4);chroma=frac(z+2*t)
        elif m=='mist':a=.18+.82*wave(x*k+sin(3*y+t)*.3-t*.5)*wave(y*.4+t*.4);chroma=wave(x*.7+t*.15)
        elif m=='orb':a=bell(r,.12+w*wave(t));chroma=clip(2.3*r)
        elif m=='orbs':
            left=bell(x-wave(t),w*1.29);right=bell(x-wave(t+.41),w*1.29)
            a=clip(left+right);chroma=clip(.5+.5*(left-right))
        elif m=='celestial':a=wave(t+z)**18+.13*beam(p,w);chroma=frac(2*z-.14*t)
        elif m=='shadows':a=.08+.92*wave(q*2+r*3-t)*wave(y+.7*t);chroma=wave(1.2*x+.2*t)
        elif m=='prism':chroma=frac(ab(dx)*3*k+ab(dy)*.68-t);a=.45+.55*wave(q*4+t)
        elif m=='weave':chroma=frac(p+.73*v);a=.15+.85*mx(wave(p*4)**6,wave(v*2)**6)
        elif m=='fusion':chroma=clip(.5+.24*sin(7*p+3*y)+.24*cos(5*v+x));a=.47+.53*wave(p*.6-v*.33)
        elif m=='drift':chroma=clip(.5+.29*cos(T*p)+.21*sin(T*v));a=.44+.56*wave(x+.3*y-t)
        elif m=='neon':a=.2+.8*beam(r*5*k-t+.2*sin(q*T*4),w);chroma=frac(q+.33*t)
        elif m=='graffiti':a=wave(z+.27*t)**3*.76+wave(2*p+y)*.24;chroma=frac(x+v*.61+.7*z)
        elif m=='random':chroma=noisy(g.i+np.floor(t*2)*5.1);a=.25+.75*wave(z+t)
        elif m=='flicker':chroma=frac(z+t*.33);a=.09+.91*wave(z*2+t*1.73)**5
        elif m=='pixel':chroma=noisy(np.floor(6*x*k)+11*np.floor(y*3)+.75*np.floor(1.6*t));a=.35+.65*chroma
        elif m=='juggle':
            a=g.zeros.copy()
            for i in range(min(n,8)):
                a=mx(a,bell(x-wave(t+i*.13),w*.64)*bell(y-ab(sin((t+i*.13)*T)),w))
            chroma=frac(x+y*.44+t)
        elif m=='dots':a=beam(x*k*2+y*.44-t,w*.54)*beam(y*.9+.23*x,w*2);chroma=frac(y+t)
        elif m=='jitter':a=wave(z*4+1.1*t+sin(z+t))**11;chroma=frac(z+.5*wave(t))
        elif m=='ball':a=bell(x-wave(t),w)*bell(y-(1-ab(sin(3*T*t))),w*1.3);chroma=wave(x+y+t)
        elif m=='particle':a=trail(t-noisy(self.col+.5)-.54*x-.28*y,w)*(.45+.55*z);chroma=frac(.65*z+x)
        elif m=='confetti':a=.08+.92*wave(t*(1+z)+3*z)**19;chroma=noisy(z*6+.54*np.floor(t))
        else:raise ValueError('未知灯效')
        if self.a['scheme']=='随机':chroma=frac(chroma*.73+noisy(np.floor(t*.85))*.51)
        idx=(clip(chroma)*511).astype(int)
        rgb=self.colors[idx].reshape(-1,3)*np.asarray(clip(a)).reshape(-1,1)
        return saturate(rgb,self.sat)*self.gain
