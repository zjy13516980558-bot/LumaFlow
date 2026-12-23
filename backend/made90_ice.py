"""Local GPL-3.0 extension to Yaogan v2.0.0, 2026-12-23, breathing edition.
Only composite RGB values. Input, audio, transport, panel and IPC stay upstream.
"""
import json
import math
from made90_effect import Effect as NativeEffect
from made90_settings import SETTINGS_FILE

IDLE_FILE = SETTINGS_FILE.with_name('idle-light.json')


def read_idle(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    return idle_spec(data)


def idle_spec(data):
    if not isinstance(data, dict) or type(data.get('enabled')) is not bool:
        raise ValueError('Expected an enabled flag')
    if not data['enabled']:
        return None
    color = data['color']
    percent = data['brightness']
    if not isinstance(color, str) or not color.startswith('#') or len(color) != 7:
        raise ValueError('Expected #RRGGBB')
    rgb = tuple(bytes.fromhex(color[1:]))
    if len(rgb) != 3 or type(percent) is not int or not 0 <= percent <= 100:
        raise ValueError('Invalid brightness or color')
    wave = data.get('outward_wave', True)
    if type(wave) is not bool:
        raise ValueError('Expected a wave flag')
    # Absence of these fields reproduces the original steady-light preset.
    mode = data.get('mode', 'solid')
    depth = data.get('depth', 6)
    seconds = data.get('period_seconds', 8)
    delay = data.get('delay_seconds', 1.2)
    if mode not in ('solid', 'breathe'):
        raise ValueError('Unknown idle mode')
    if type(depth) is not int or not 0 <= depth <= 50:
        raise ValueError('Depth is measured in percentage points')
    if type(seconds) not in (int, float) or not 4 <= seconds <= 60:
        raise ValueError('Choose a period of 4 to 60 seconds')
    if type(delay) not in (int, float) or not 0 <= delay <= seconds / 2:
        raise ValueError('Delay must be within half a cycle')
    # Never overshoot the master setting or black out the trough.
    swing = max(0, min(depth, percent-1, 100-percent)) if mode == 'breathe' else 0
    return rgb, percent / 100, wave, swing / 100, seconds, delay


class Effect(NativeEffect):
    """A gently travelling idle light independent of the original input clocks."""
    IDLE_FPS = 14
    def __init__(self, lamps, style=None, idle_path=IDLE_FILE):
        self.idle_path = idle_path
        self._spec = None
        self._stamp = None
        self._check_at = -math.inf
        self._base = None
        self._epoch = None
        self._base_tick = None
        xs = [l['x'] for l in lamps if l['lamp_purposes'] == 1]
        x0 = min(xs)
        span = max(1, max(xs)-x0)
        self._positions = [min(1.,max(0.,(l['x']-x0)/span)) for l in lamps]
        super().__init__(lamps, style)

    def configure(self, settings):
        super().configure(settings)
        self._refresh_base()

    def _refresh_base(self):
        if self._spec is None:
            self._base = None
            return
        color, amount, self._waves, swing, seconds, delay = self._spec
        self._base_tick = None
        self._offsets = [math.tau*delay*x/seconds for x in self._positions]
        self._scaled = [tuple(c*self.brightness*gain for c in color) for gain in self.gain]
        self._limit = [round(255 * self.brightness * gain) for gain in self.gain]
        self._base = [tuple(round(channel * self.brightness * gain * amount)
                            for channel in color) for gain in self.gain]
        # Follow the brightest point in the user's palette, not a fixed white.
        lightness = lambda c: 0.23*c[0] + 0.65*c[1] + 0.12*c[2]
        self._touch_crest = max(self.palette, key=lightness)
        self._mouse_crest = (max(self.mouse_palette, key=lightness)
                             if self.mouse_palette else self._touch_crest)

    def _advance_floor(self, now):
        _, center, _, swing, period, _ = self._spec
        if not swing or not self.brightness:
            return
        if self._epoch is None:
            self._epoch = now
        # Throttle only the low-contrast idle layer. The wireless renderer
        # continues to check inputs and evaluate bright crests at its native rate.
        tick = math.floor((now-self._epoch)*self.IDLE_FPS + 1e-7)
        if tick == self._base_tick:
            return
        self._base_tick = tick
        phase = math.tau * ((tick / (period*self.IDLE_FPS)) % 1.)
        result = []
        for (red, green, blue), offset in zip(self._scaled, self._offsets):
            intensity = center + swing * math.sin(phase - offset)
            result.append((round(red*intensity), round(green*intensity), round(blue*intensity)))
        self._base = result

    def _refresh_file(self, now):
        if now < self._check_at:
            return
        self._check_at = now + .75
        try:
            stamp = self.idle_path.stat().st_mtime_ns
            if stamp == self._stamp:
                return
            spec = read_idle(self.idle_path)
        except FileNotFoundError:
            stamp, spec = None, None
        except (OSError, ValueError, TypeError, KeyError):
            return  # Keep the previous working floor during an incomplete edit.
        if spec != self._spec:
            self._spec = spec
            self._refresh_base()
        self._stamp = stamp

    @staticmethod
    def _crest(pulses, now, speed, scale, gain, ambient, include_strip):
        # Match the stock lifetime and reach. The crest travels from radius 0
        # to the outside of the disc and fades there, without contracting.
        levels = [0.] * len(ambient)
        if not pulses or not gain:
            return levels
        reach = 103.0 * scale
        width = min(23., max(15., .118 * reach))
        for start, distances in pulses:
            phase = min(1., max(0., (now-start)*speed/.95))
            radius = reach * phase * (1.20 - .20*phase)
            fade = min(1., max(0., (1.-phase)/.30))
            peak = gain * (.95-.19*phase) * fade*fade*(3.-2.*fade)
            if peak <= 0.:
                continue
            behind = width * 1.48
            low = radius - behind
            high = radius + width
            for i, distance in enumerate(distances):
                if distance <= low or distance >= high or (ambient[i] and not include_strip):
                    continue
                delta = distance - radius
                u = 1.-abs(delta)/(width if delta >= 0 else behind)
                val = peak*u*u*(3.-2.*u)
                if val > levels[i]:
                    levels[i] = val
        return levels

    def frame(self, now, level, hits=(), detail=(0., 0., 0.), spectrum=(0., 0., 0.)):
        self._refresh_file(now)
        native = super().frame(now, level, hits, detail, spectrum)
        if self._base is None:
            return native
        self._advance_floor(now)
        if not self.touch and not self.clicks and not (self.music_gain and
                (self.energy or self.beats or any(self.band_energy))):
            return self._base
        touch = self.touch if self._waves and not self.warm_touch else ()
        clicks = [(t, self.mouse_distance_mm) for t in self.clicks] if getattr(self,'mouse_waves',self._waves) else ()
        keys = self._crest(touch, now, self.touch_speed, self.touch_range,
                           self.touch_gain, self.ambient, True)
        mouse_scale = self.mouse_range * (3.8 if self.mouse_shape == 'linear' else 1.7)
        mouse = self._crest(clicks, now, self.mouse_speed, mouse_scale,
                            self.mouse_gain, self.ambient, self.mouse_strip)
        rendered = []
        for i, rgb in enumerate(native):
            cap = self._limit[i]
            if not cap:
                rendered.append((0, 0, 0))
                continue
            base = self._base[i]
            kt, mt = keys[i], mouse[i]
            # Lighten instead of summing overlapping presses into a white flash.
            # 'cap' includes master brightness and the original strip gain.
            if kt == mt == 0. and rgb == (0, 0, 0):
                rendered.append(base)
                continue
            color = []
            for j, raw in enumerate(rgb):
                crest = max(kt*self._touch_crest[j], mt*self._mouse_crest[j])
                v = max(raw / cap, crest)
                color.append(min(cap, round(base[j] + (cap - base[j])*v)))
            rendered.append(tuple(color))
        return rendered
