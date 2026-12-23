"""MADE90 output ownership and foreground effects. No keyboard input is recorded."""
from contextlib import ExitStack,suppress
import json,os,time
from pathlib import Path
from shared import game_signals as sig
from made90_audio import Playback
from made90_inputs import Keyboard
from made90_effect import read_geometry
from made90_ipc import FrameBus
from desktop_effect import DesktopEffect
from made90_wireless import WirelessLights
import scene_store as store
from light_texture import ScreenColors

def hive_sync_active(chip):
    if not chip:return False
    fn=Path(os.environ['APPDATA'])/'MelGeek/mghive/default/syncLight/syncLightType.json'
    try:return json.loads(fn.read_text('utf-8-sig')).get(chip,{}).get('type',-1)>=0
    except (OSError,AttributeError,TypeError,ValueError):return False

def release(receiver,other_active=False):
    if receiver:
        with suppress(OSError,TimeoutError):
            if other_active:receiver.handle.close()
            else:receiver.__exit__(None,None,None)

def work(stop,notify=None):
    bus=FrameBus()
    colors=ScreenColors()
    keyboard=playback=receiver=fx=None
    last_state=prior=stamp=doc=None
    paused=sync=False
    next_config=next_hive=retry=refresh=next_mouse=0
    try:
        chip,lamps=read_geometry()
        while not sig.wait(stop):
            tick=now=time.monotonic()
            if now>=next_config:
                paused=store.paused()
                try:
                    current=store.CURRENT.stat().st_mtime_ns if store.CURRENT.exists() else 0
                    if current!=stamp:
                        candidate=store.get()
                        if candidate!=doc:
                            if fx:fx.apply(candidate)
                            doc=candidate
                        stamp=current
                except (ValueError,TypeError,OSError,KeyError,AttributeError):
                    if doc is None:doc=store.standard()
                next_config=now+.125
            if now>=next_hive:
                if not chip:chip,_=read_geometry()
                sync=hive_sync_active(chip);next_hive=now+.45
            if sync or paused:
                release(receiver,sync)
                receiver=prior=fx=None
                if keyboard:
                    with suppress(OSError):keyboard.close()
                    keyboard=None
                if playback:playback.close();playback=None
                if last_state!='hive' or time.monotonic_ns()-bus.last>850_000_000:bus.publish('hive')
                last_state='hive';retry=0
                if sig.wait(stop,100):break
                continue
            if receiver is None and now>=retry:
                try:
                    receiver=WirelessLights(3).__enter__()
                    prior=None
                except (OSError,TimeoutError):retry=now+1.25
            if receiver is None:
                if last_state!='disconnected' or time.monotonic_ns()-bus.last>850_000_000:bus.publish('disconnected')
                last_state='disconnected'
                if keyboard:
                    with suppress(OSError):keyboard.close()
                    keyboard=None
                if playback:playback.close();playback=None
                fx=None
                if sig.wait(stop,120):break
                continue
            if fx is None:fx=DesktopEffect(lamps,doc,colors)
            if keyboard is None:keyboard=Keyboard()
            if keyboard.mouse_enabled!=fx.mouse_enabled and now>=next_mouse:
                try:keyboard.enable_mouse(fx.mouse_enabled)
                except OSError:next_mouse=now+1
            keyboard.poll(lambda usage:fx.press(usage,time.monotonic()),lambda button:fx.click(button,time.monotonic()))
            if fx.wants_music:
                if not playback:playback=Playback()
                audio=playback.poll(now,doc['values']['music_sensitivity'])
            else:
                if playback:playback.close();playback=None
                audio=(0.,)
            now=time.monotonic()
            frame=fx.frame(now,*audio)
            if frame!=prior or now>=refresh:
                try:
                    receiver.display(frame)
                    bus.publish('live',frame)
                    last_state='live'
                    if notify is not None:notify();notify=None
                    prior=frame;refresh=time.monotonic()+.86
                except (OSError,TimeoutError):
                    release(receiver)
                    receiver=prior=None;retry=now+1.2
            if sig.wait(stop,max(1,round(1000*(1/28-(time.monotonic()-tick))))):break
    finally:
        release(receiver,sync)
        if keyboard:
            with suppress(OSError):keyboard.close()
        if playback:playback.close()
        bus.publish('offline');bus.close();colors.close()

def normal():
    if sig.elevated():return 2
    try:
        with sig.create(sig.STOP) as stop,sig.create(sig.OWNED):
            work(stop)
    except sig.Busy:pass
    return 0

if __name__=='__main__':raise SystemExit(normal())
