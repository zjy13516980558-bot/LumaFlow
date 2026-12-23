"""One renderer used by both the paired receiver and the interactive preview."""
import math,struct
import numpy as np
from made90_ice import Effect as Ice, idle_spec
from recipes import Surface,Recipe,clip
from catalog import MUSICAL,REACTIVE
from interactions import Interactive
from floor_motion import Floor,DYNAMIC
import scene_store as store

class DesktopEffect(Ice):
    def __init__(self,lamps,scene,screen=None):
        self.surface=Surface(lamps)
        self.interactive=Interactive(lamps)
        self.floor=Floor(self.interactive.x,self.interactive.y,~self.interactive.strip)
        self.contact_map={}
        self.contacts=[];self.attacks=[]
        self.spectral=np.zeros(3);self.sampler=screen
        self._last_audio=None
        self._doc=None
        super().__init__(lamps)
        self.apply(scene)

    def _refresh_file(self,now):pass # the scene is validated and applied atomically

    def apply(self,doc):
        old=self._doc;self._doc=doc
        values=doc['values'].copy()
        interaction=doc.get('interaction',{})
        if interaction.get('mouse','native')!='native':
            values['mouse_shape']='spot'
        self.mouse_waves=(doc['idle']['outward_wave'] and not values['warm_touch']
                          if interaction.get('mouse')=='follow' else True)
        self.independent_mouse=interaction.get('mouse')!='follow'
        # All input-driven layers obey the same device switches.
        values['mouse_clicks']=values['mouse_clicks'] and bool(values['mouse_brightness'])
        if old and (old.get('interaction')!=interaction or
                    old['idle']['outward_wave']!=doc['idle']['outward_wave'] or
                    any(old['values'][k]!=values[k] for k in
                        ('mouse_buttons','mouse_side','warm_touch','mouse_clicks','mouse_strip')) or
                    bool(old['values']['touch_brightness'])!=bool(values['touch_brightness'])):
            self.touch.clear();self.clicks.clear();self.contacts.clear()
        idle=dict(doc['idle'],enabled=True)
        self.floor.configure(idle)
        if idle['mode'] in DYNAMIC:idle['mode']='solid'
        self._spec=idle_spec(idle)
        audio=doc['audio'];self.music=None
        self.wants_music=bool(values['music_brightness'] or any(a['mode'] in MUSICAL and a['on'] and a['opacity'] and a['amount'] for a in doc['layers']))
        if audio['style']!='native' and values['music_brightness']:
            m=store.layer()
            m.update(zone=audio['range'],mode=audio['style'],colors=audio['colors'],
                     scheme='自定义' if audio['custom'] else '跟随水波',arms=audio['arms'],
                     width=audio['size'],scale=audio['twist'],speed=round(values['music_speed']/2),
                     amount=values['music_brightness'],opacity=100)
            self.music=Recipe(self.surface,m,values['gradient_stops'])
            self.music.direction=audio['direction'];self.music.random=audio['random'];self.music.span=values['music_range']*.01
            values['music_brightness']=0
        self.configure(values)
        self.interactive.configure(doc,self)
        self.layers=[]
        self.screen_on=self.tap_on=False
        for layer in doc['layers']:
            if not layer['on'] or layer['opacity']==0:continue
            self.layers.append(Recipe(self.surface,layer,values['gradient_stops']))
            self.screen_on|=layer['mode']=='screen'
            self.tap_on|=layer['mode'] in REACTIVE
        self.zone_gain=np.where(self.surface.key,doc['key_level']*.01,1.)[:,None]
        self.caps=np.array(self._limit,dtype=float)[:,None]
        if old and old['values']['mouse_side']!=values['mouse_side']:self.contacts.clear()
        if not self.tap_on:self.contacts.clear()

    def _advance_floor(self,now):
        if self.floor.mono:
            return super()._advance_floor(now)
        updated=self.floor.render(now,self.caps)
        if updated is not None:self._base=list(map(tuple,updated))

    def _add(self,usage,d,now):
        if not self.tap_on:return
        if usage not in self.contact_map:
            idx=np.flatnonzero(self.surface.key)[np.argmin(np.asarray(d)[self.surface.key])]
            g=self.surface
            self.contact_map[usage]=(np.asarray(d)/382.,g.x-g.x[idx],np.where(g.key,.264*(g.y-g.y[idx]),0))
        self.contacts=self.contacts[-11:]+[(now,self.contact_map[usage],isinstance(usage,tuple))]

    def press(self,usage,now):
        if not self.touch_gain:return
        if not self.interactive.fire(0,usage,now):super().press(usage,now)
        if usage in self.from_key:self._add(usage,self.from_key[usage],now)

    def click(self,button,now):
        if self.mouse_enabled and button in ('left','right') and self.mouse_buttons in ('both',button):
            if not self.interactive.fire(1,None,now):super().click(button,now)
            self._add(('mouse',self._doc['values']['mouse_side'],self.mouse_shape),self.mouse_distance_mm,now)

    def frame(self,now,level,hits=(),detail=(0.,0.,0.),spectrum=(0.,0.,0.)):
        self.contacts=[x for x in self.contacts if now-x[0]<3.6]
        self.attacks=[x for x in self.attacks+list(hits) if 0<=now-x[0]<2.][:12]
        dt=.035 if self._last_audio is None else max(.001,now-self._last_audio)
        self._last_audio=now
        if self.wants_music:
            target=clip((np.maximum(0,np.asarray(spectrum)-.0015)*(.7+3.2*self.sensitivity))**.65)
            self.spectral+=(target-self.spectral)*(1-np.exp(-dt*self.music_speed/np.where(target>self.spectral,.035,.145)))
        native=super().frame(now,level,hits,detail,spectrum)
        motion=self.interactive.render(now)
        simple=not self.layers and not self.music and motion is None
        if simple and self._doc['key_level']==100:return native
        raw=np.asarray(native,dtype=float)
        if simple:return [tuple(x) for x in np.rint(raw*self.zone_gain).astype(int).tolist()]
        base=np.asarray(self._base,dtype=float)
        cap=self.caps
        # Recover highlights independently of the background, preserving the original ice renderer.
        pulse=clip((raw-base)/np.maximum(1,cap-base))
        if motion is not None:pulse=np.maximum(pulse,motion)
        floor=base/np.maximum(cap,1)
        tint=self.sampler.read() if self.screen_on and self.sampler else None
        for recipe in self.layers:
            source=recipe.render(now,self,tint)
            if source is None:continue
            if recipe.blend=='add':mix=clip(floor+source)
            elif recipe.blend=='lighten':mix=np.maximum(floor,source)
            elif recipe.blend=='screen':mix=floor+(1-floor)*source
            elif recipe.blend=='multiply':mix=floor*source
            else:mix=source
            floor=floor+(mix-floor)*recipe.alpha
        if self.music:
            music=self.music.render(now,self,None)*self.music.alpha
            floor=floor+(1-floor)*music
        # The strongest part of the wave is always on top, including over saturated layers.
        out=floor+(1-floor)*pulse
        if self.touch or self.clicks or motion is not None:
            strength=np.max(pulse,axis=1,keepdims=True)
            tint=pulse/np.maximum(.001,strength)
            out=out+np.clip((strength-.18)*1.07,0,.81)*(tint-out)*np.max(floor,axis=1,keepdims=True)
        return [tuple(x) for x in np.rint(clip(out)*cap*self.zone_gain).astype(int).tolist()]
