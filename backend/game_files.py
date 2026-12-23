"""Integrity check for the specific locally built MADE90 game renderer (GPL-3.0)."""
import hashlib
import os
from pathlib import Path
import stat

GAME_FOLDER = 'MADE90-Game'
GAME_EXE = 'MADE90-Game.exe'
REGULAR_EXE = 'MADE90-Lighting.exe'


def check_entry(p):
    if p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError('不能使用重定向的程序文件')


def file_digest(p):
    check_entry(p)
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def _raise_os_error(err):
    raise err


def tree_digest(root):
    check_entry(root)
    result = hashlib.sha256()
    for folder, dirs, names in os.walk(root, onerror=_raise_os_error):
        for label in sorted(dirs):
            check_entry(Path(folder) / label)
        dirs.sort()
        for name in sorted(names):
            p = Path(folder) / name
            result.update(p.relative_to(root).as_posix().encode('utf8') + b'\0')
            result.update(bytes.fromhex(file_digest(p)))
    return result.hexdigest()
