"""Six physical wavefronts for the MADE90. No changes to HID or input capture.

Time is measured in seconds and distances in millimetres. Events are ephemeral,
bounded wavefronts, never a history of the keys that produced them.
"""
from math import pi
import numpy as np

MOTIONS = {
    'echo': ('双环回声', '前后两道光圈，像水滴落在湖面。'),
    'return': ('潮汐回弹', '先扩散到远处，再沿原路收回。'),
    'diamond': ('菱形扩散', '四条斜边从中心向外推开。'),
    'petals': ('花瓣绽放', '五瓣光晕边旋转边展开。'),
    'spiral': ('螺旋光臂', '三束弯曲的光沿着螺旋向外转动。'),
    'embers': ('星火飞散', '光点向四周散开，留下渐暗的余辉。'),
}


def _sat(x):
    return np.clip(x, 0., 1.)


def _smooth(x):
    x = _sat(x)
    return x*x*(3.-2.*x)


def _ridge(delta, width):
    # A narrow leading edge and a longer, softer trailing edge.
    x = delta / width
    return _smooth(1.-np.maximum(x, -.63*x))


class Distances:
    """Per-source lookup, prepared once when first needed."""
    def __init__(self, dx, dy, seed):
        self.radius = np.hypot(dx, dy)
        self.taxicab = (.93*(np.abs(dx)+np.abs(dy))+.07*self.radius)
        self.angle = np.arctan2(dy, dx)
        # Sparse groups of fragments travel along rays at different speeds.
        self.drift = np.mod(.13+seed*.68+.29*np.cos(11*self.angle), 1.)
        self.petal = 5.*self.angle
        self.twist = 3.*self.angle+.062*self.radius


class Interactive:
    """Independent mouse and keyboard channels sharing geometry and rendering."""
    def __init__(self, lamps):
        self.keys = {a['input_Binding']:(a['x']/1000.,a['y']/1000.) for a in lamps
                     if a['lamp_purposes']==1 and a['input_Binding']}
        self.x = np.array([a['x'] for a in lamps], dtype=float)/1000.
        self.y = np.array([a['y'] for a in lamps], dtype=float)/1000.
        self.strip = np.array([a['lamp_purposes']!=1 for a in lamps])
        self.side = {'left': self.x[~self.strip].min(), 'right': self.x[~self.strip].max()}
        self.line = self.keys.get(87,(0.,self.y[~self.strip].mean()))[1]
        self.seed = np.mod(np.sin(np.arange(len(lamps))*127.1+.133)*43758.545,1.)
        self.cache = {}
        self.channels = [[], []]
        self.kinds = ('native', 'native')
        self.position = None

    def configure(self, doc, fx):
        cfg = doc.get('interaction',{})
        key, mouse = cfg.get('key','native'), cfg.get('mouse','native')
        kinds = (key, key if mouse=='follow' else mouse)
        v = doc['values']
        self.gains = (fx.touch_gain, fx.mouse_gain if fx.mouse_enabled else 0.)
        self.rates = (fx.touch_speed, fx.mouse_speed)
        self.mask_strip = not fx.mouse_strip
        self.reach = (103.*fx.touch_range, 175.1*fx.mouse_range)
        self.palettes = np.asarray([fx.palette, fx.mouse_palette or fx.palette])
        # Preserve palette hue. Dark schemes still need a readable crest.
        anchors = np.asarray([fx._touch_crest, fx._mouse_crest])
        self.highlights = anchors/np.maximum(.001,np.max(anchors,axis=1,keepdims=True))
        self.highlights *= np.minimum(1.,1.7*np.max(anchors,axis=1,keepdims=True))
        spot = (v['mouse_side'],v['mouse_buttons'])
        for ch in range(2):
            if (self.kinds[ch] != kinds[ch] or not self.gains[ch] or
                    (ch and spot!=self.position)):
                self.channels[ch].clear()
        self.position = spot
        self.kinds = kinds

    def fire(self, channel, usage, now):
        if self.kinds[channel]=='native':
            return False
        if not self.gains[channel]:
            return True
        point = (self.side[self.position[0]], self.line) if channel else self.keys.get(usage)
        if point is None:
            return True
        if point not in self.cache:
            x,y = point
            # Project the key's x coordinate onto the top strip; do not treat
            # the 201 ambient lamps as an extra 90 mm of physical key travel.
            self.cache[point] = Distances(self.x-x,np.where(self.strip,0.,self.y-y),self.seed)
        events = self.channels[channel]
        events.append((now,self.cache[point]))
        del events[:-16]
        return True

    @staticmethod
    def _field(kind, g, p, reach):
        d = g.radius
        width = min(22.,max(14.,reach*.093))
        # A short, common contact at t=0 makes each gesture originate exactly
        # at the pressed key, including sparse shapes on a six-row layout.
        point = _smooth(1.-d/18.)*max(0.,1.-p/.145)**2
        fade = min(1.,max(0.,(1.-p)/.21))
        fade *= fade*(3.-2.*fade)
        r = reach*p*(1.18-.18*p)
        if kind=='echo':
            leader = _ridge(d-reach*(p/.78),width) if p<.91 else 0.
            second = _ridge(d-reach*((p-.245)/.79),width*.86)*min(1.,(p-.217)/.028) if p>.217 else 0.
            power = np.maximum(leader*min(1.,max(0.,(.91-p)/.18)),second*.86)
        elif kind=='return':
            # Ease through the turning point instead of abruptly reversing.
            r = reach*np.sin(pi*p)
            delta = (d-r) if p<.50 else (r-d)
            power = _ridge(delta,width*1.14)
            fade = min(1.,max(0.,(1.-p)/.08))
        elif kind=='diamond':
            power = _ridge(g.taxicab-r,width*1.08)
        elif kind=='petals':
            flower = .77+.23*np.cos(g.petal-4.6*p)
            power = _ridge(d-r*flower,width*(.8+.23*flower))
        elif kind=='spiral':
            fronts = (.5+.5*np.cos(g.twist-12.8*p))**2
            swept = _smooth(1.-(d-r)/width)*_smooth(1.+(d-r)/(width+.68*r))
            power = fronts*swept + .20*_ridge(d-r,width)
        elif kind=='embers':
            delta = d-r*(.56+.59*g.drift)
            sparks = (.21+.79*_smooth((g.drift-.19)*2.1))
            power = sparks*_ridge(delta,width*.87)
            power = np.maximum(power,.42*sparks*_ridge(delta+width,width*1.47))
        else:
            raise ValueError('未知互动样式')
        return _sat(np.maximum(point,power)*fade)

    def render(self, now):
        out = None
        for ch,events in enumerate(self.channels):
            if not events:
                continue
            rate = self.rates[ch]/1.14
            events[:] = [(t,g) for t,g in events if (now-t)*rate<1.]
            if not events:
                continue
            strength = np.zeros(len(self.x))
            for t,g in events:
                if t>now:continue
                np.maximum(strength,self._field(self.kinds[ch],g,(now-t)*rate,self.reach[ch]),out=strength)
            if ch and self.mask_strip:
                strength[self.strip] = 0.
            gradient = self.palettes[ch,np.rint(strength*255).astype(int)]
            glint = _smooth((strength-.38)*1.72)[:,None]*.79
            rgb = (gradient*(1.-glint)+self.highlights[ch]*glint)*(strength*self.gains[ch])[:,None]
            out = rgb if out is None else np.maximum(out,rgb)
        return out
