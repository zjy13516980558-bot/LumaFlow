"""Generate the panel's trusted build identities after packaging the worker."""
from pathlib import Path
import sys
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'backend'))
from game_files import GAME_FOLDER, GAME_EXE, file_digest, tree_digest

if __name__ == '__main__':
    game = root / 'dist' / GAME_FOLDER
    assert (game / GAME_EXE).is_file()
    regular = Path(sys.argv[1])
    if regular.name != 'MADE90-Lighting.exe':
        raise ValueError('Expected a normal MADE90 renderer path')
    code = ('# Generated from the two matching renderer builds.\n'
            f'GAME_DIGEST = "{tree_digest(game)}"\n'
            f'NORMAL_DIGEST = "{file_digest(regular)}"\n')
    (root / 'backend' / 'game_seal.py').write_text(code, encoding='ascii')
    print(code)
