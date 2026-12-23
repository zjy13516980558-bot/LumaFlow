"""MADE90 bottom layer controls for the local IceBreath renderer (GPL-3.0).
Only this sidecar is modified. The renderer owns the wireless connection.
"""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep

from made90_ipc import Mutex
from made90_settings import SETTINGS_FILE, color

BASE_FILE = SETTINGS_FILE.with_name('idle-light.json')
DEFAULT = dict(color='#3CA8FF', brightness=22, mode='breathe', depth=6,
               period_seconds=8, delay_seconds=1.2, follow_profile=False,
               last_brightness=22)
FIELDS = frozenset(DEFAULT) - {'last_brightness'}


def _check(value):
    def valid_num(key, lo, hi, kinds=(int,)):
        v = value[key]
        return type(v) in kinds and lo <= v <= hi
    if not (color(value['color']) and value['mode'] in ('solid', 'breathe')
            and valid_num('brightness', 0, 100) and valid_num('last_brightness', 1, 100)
            and valid_num('depth', 0, 50)
            and valid_num('period_seconds', 4, 60, (int, float))
            and valid_num('delay_seconds', 0, value['period_seconds']/2, (int, float))
            and type(value['follow_profile']) is bool):
        raise ValueError('底光参数超出范围')
    value['color'] = value['color'].upper()
    if value['brightness']:
        value['last_brightness'] = value['brightness']
    return value


def _load():
    try:
        raw = json.loads(BASE_FILE.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        raw = dict(enabled=True, brightness=0, outward_wave=True, mode='breathe')
    if not isinstance(raw, dict) or type(raw.get('enabled')) is not bool:
        raise ValueError('无法读取底光配置，请检查 idle-light.json')
    if type(raw.get('outward_wave', True)) is not bool:
        raise ValueError('水波设置无效')
    state = {k: raw.get(k, v) for k, v in DEFAULT.items()}
    state['mode'] = raw.get('mode', 'solid')
    if not raw['enabled']:
        state['brightness'] = 0
    return raw, _check(state)


def _replace(raw):
    BASE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = NamedTemporaryFile('w', encoding='utf-8', dir=BASE_FILE.parent,
                             prefix='.idle-', suffix='.tmp', delete=False)
    try:
        with tmp:
            json.dump(raw, tmp, ensure_ascii=False, allow_nan=False, indent=2)
            tmp.write('\n')
        for attempt in range(5):
            try:
                os.replace(tmp.name, BASE_FILE)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                sleep(.02 * (attempt + 1))
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def read_base():
    return _load()[1]


def save_base(changes):
    if not isinstance(changes, dict) or not changes or not changes.keys() <= FIELDS:
        raise ValueError('无效的底光选项')
    lock = Mutex('IdleLight')
    try:
        with lock.locked():
            raw, state = _load()
            new = _check({**state, **changes})
            if new != state:
                # Disabling the floor must not disable the expanding ripple effect.
                raw.update(new, enabled=True)
                raw.setdefault('outward_wave', True)
                _replace(raw)
            return new
    finally:
        lock.close()
