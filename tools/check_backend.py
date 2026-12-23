"""Run unit tests with process-local, throwaway application data."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def main():
    os.chdir(ROOT)
    sys.path[:0]=[str(ROOT),str(ROOT/'backend'),str(ROOT/'backend/g610')]
    with tempfile.TemporaryDirectory(prefix='Lighting-Tests-') as sandbox:
        os.environ.update(LOCALAPPDATA=sandbox, APPDATA=sandbox, ICE_SRC=str(ROOT/'backend'))
        tests = unittest.defaultTestLoader.discover('tests', pattern='test*.py')
        return not unittest.TextTestRunner(verbosity=1).run(tests).wasSuccessful()

if __name__=='__main__':
    raise SystemExit(int(main()))
