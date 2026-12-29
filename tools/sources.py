"""List and check the skill source files that may be installed or distributed."""
from pathlib import Path
import ast
import json
import re

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ('research-biology-3d', 'build-frog-3d-from-views', 'build-reptile-3d-from-views')
DESIGNS = {SKILLS[1]: {'design'}, SKILLS[2]: {'lizard', 'snake', 'turtle', 'crocodilian'}}


def check_text(path):
    text = path.read_text(encoding='utf-8')
    if '\0' in text or re.search(r'[A-Za-z0-9+/]{300,}|data:[\w.+/-]+;base64,', text):
        raise ValueError(f'Unexpected binary or encoded data in {path}')
    if path.suffix == '.py':
        ast.parse(text, filename=str(path))
    if path.suffix == '.html' and 'type="application/octet-stream">@DATA@</script>' not in text:
        raise ValueError(f'Expected an empty viewer template in {path}')
    if path.suffix == '.json':
        cfg = json.loads(text)
        if cfg.get('views') or cfg.get('projection'):
            raise ValueError(f'Remove project-specific references from {path}')
    if path.suffix == '.md':
        for ref in re.findall(r'\]\(([^)\s]+)\)', text):
            local = ref.split('#', 1)[0]
            if local and '://' not in local and not (path.parent / local).is_file():
                raise ValueError(f'Broken local link in {path}: {ref}')
    return text


def sources():
    for name in SKILLS:
        folder = ROOT / 'skills' / name
        required = {'SKILL.md', 'agents/openai.yaml'}
        designs = {'references/' + stem + '.json' for stem in DESIGNS.get(name, ())}
        required |= designs
        if designs:
            required |= {'templates/viewer.html', 'scripts/check.py', 'references/from-species.md'}
        if folder.is_symlink() or not (folder / 'SKILL.md').is_file():
            raise ValueError(f'Invalid skill directory {folder}')
        for path in sorted(folder.rglob('*')):
            if path.is_symlink() or not path.resolve().is_relative_to(folder.resolve()):
                raise ValueError(f'Unexpected link {path}')
            if not path.is_file() or '__pycache__' in path.parts:
                continue
            entry = path.relative_to(folder).as_posix()
            if entry not in required and not re.fullmatch(r'scripts/[\w-]+\.py|references/[\w-]+\.md', entry):
                raise ValueError(f'Keep extra files outside the distributed skill: {path}')
            required.discard(entry)
            text = check_text(path)
            if entry == 'SKILL.md' and f'\nname: {name}\n' not in text:
                raise ValueError(f'Unexpected skill name in {path}')
            yield path
        if required:
            raise ValueError(f'Missing from {name}: {sorted(required)}')


if __name__ == '__main__':
    files = list(sources())
    for item in ['README.md', 'LICENSE', '.gitignore', 'requirements.txt']:
        check_text(ROOT / item)
    for item in (ROOT / 'tools').glob('*.py'):
        check_text(item)
    print(f'Checked {len(files)} source files for {len(SKILLS)} skills.')
