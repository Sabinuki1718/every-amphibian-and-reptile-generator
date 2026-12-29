"""Generate and validate local previews with no photos, saved meshes or prebuilt animations."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from sources import ROOT, SKILLS, sources


def run(path, *args):
    subprocess.run([sys.executable, '-B', str(path), *map(str, args)], check=True)


def test(output, forms, skills):
    list(sources())
    output = output.expanduser().resolve()
    if output.is_relative_to(skills.resolve()) or output.is_relative_to(ROOT / 'skills'):
        raise SystemExit('Choose an output directory outside the skills.')
    output.mkdir(parents=True, exist_ok=False)
    for form in forms:
        frog = form == 'frog'
        folder = skills / SKILLS[1 if frog else 2]
        script = folder / 'scripts'
        cfg = folder / 'references' / ('design.json' if frog else form + '.json')
        target = output / form
        print(f'Building {form}', flush=True)
        if frog:
            design = json.loads(cfg.read_text(encoding='utf-8'))
            design['texture'] = 512
            preview = output / 'draft.json'
            preview.write_text(json.dumps(design), encoding='utf-8')
            run(script / 'frog.py', preview, target)
        else:
            run(script / 'make.py', cfg, target, '--quality', '0.25')
        run(script / 'check.py', target)
    print(f'Validated {len(forms)} forms. Local previews: {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    forms = ['frog', 'lizard', 'snake', 'turtle', 'crocodilian']
    parser.add_argument('output', type=Path, help='New local directory for test results')
    parser.add_argument('--forms', nargs='+', choices=forms, default=forms)
    parser.add_argument('--skills', type=Path, default=ROOT / 'skills', help='Installed skills root to test')
    args = parser.parse_args()
    test(args.output, args.forms, args.skills.resolve())
