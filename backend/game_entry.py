"""UAC-approved MADE90 renderer. Only one operation and no file/command arguments.
Local extension to Yaogan 2.0.0 for Windows. GPL-3.0, 2026-12-23.
"""
from contextlib import ExitStack
import re
import sys

from shared import game_signals as sig


def main(argv):
    if len(argv) != 1 or not re.fullmatch('[0-9a-f]{32}', argv[0]) or not sig.elevated():
        return 2
    prefix = sig.PREFIX + argv[0]
    with ExitStack() as handles:
        # The ordinary panel creates a fresh handover. No settings paths or
        # commands are accepted by this entry point.
        ready = handles.enter_context(sig.opened(prefix + '.Ready', sig.MODIFY))
        go = handles.enter_context(sig.opened(prefix + '.Go'))
        active = handles.enter_context(sig.opened(sig.ACTIVE, sig.MODIFY))
        from desktop_runtime import work
        sig.signal(ready)
        if not sig.wait(go, 20000):
            return 3
        stop = handles.enter_context(sig.opened(sig.STOP))
        if sig.wait(stop):
            return 4
        work(stop, lambda: sig.signal(active))
    return 0


if __name__ == '__main__':
    try:
        code = main(sys.argv[1:])
    except Exception:
        code = 5  # Regular panel displays the failure and recovers normal mode.
    raise SystemExit(code)
