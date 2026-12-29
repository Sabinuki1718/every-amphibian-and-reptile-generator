"""Install the three sibling skills from this checkout, without overwriting existing work."""
import argparse
import os
from pathlib import Path
import shutil

from sources import ROOT, SKILLS, sources


def install(dest):
    files = list(sources())
    dest = dest.expanduser().resolve()
    if dest.is_relative_to(ROOT / 'skills'):
        raise SystemExit('Choose a destination outside the source skills.')
    conflicts = [dest / name for name in SKILLS if (dest / name).exists() or (dest / name).is_symlink()]
    if conflicts:
        raise SystemExit('Nothing copied. Destination already exists: ' + ', '.join(map(str, conflicts)))
    for name in SKILLS:
        (dest / name).mkdir(parents=True, exist_ok=False)
    for path in files:
        target = dest / path.relative_to(ROOT / 'skills')
        target.parent.mkdir(exist_ok=True)
        with path.open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src, dst)
    print(f'Installed {len(SKILLS)} skills in {dest}. Restart Codex to load them.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    parser.add_argument('--dest', type=Path, default=home / 'skills', help='Parent of the three skill directories')
    install(parser.parse_args().dest)
