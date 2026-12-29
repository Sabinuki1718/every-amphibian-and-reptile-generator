"""Render the GitHub gallery from the same records as the standalone viewer."""
import argparse
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'examples'


def render():
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    data = json.loads(html.split('<script type="application/json" id="catalog">', 1)[1].split('</script>', 1)[0])
    items = data['animals']
    groups = {'amp': '両生類', 'rep': '爬虫類'}
    labels = {'text': 'テキスト起点', 'images': '提供画像あり', 'refined': '提供画像で改良'}
    for field in ('name', 'key', 'viewer', 'poster'):
        if len({(a['group'], a[field]) for a in items}) != len(items):
            raise ValueError(f'Duplicate gallery entry for {field}')
    for a in items:
        if a['start'] not in labels or a['group'] not in groups:
            raise ValueError(f"Check the labels for {a['name']}")
        if not re.fullmatch(r'[a-z0-9-]+', a['key']):
            raise ValueError('Invalid atlas key')
        for field, ext in [('viewer', 'html'), ('poster', 'webp')]:
            if not re.fullmatch(r'(herps/)?[a-z0-9-]+\.' + ext, a[field]):
                raise ValueError(f"Use a relative {field} path for {a['name']}")
    counts = '・'.join(f"{title}{sum(a['group'] == k for a in items)}種" for k, title in groups.items())
    lines = [
        '# 3Dモデル作例集', '',
        f'**{counts}**　画像または種名を選ぶと、公開中の立体図鑑でモデルを回転したり、動きを再生したりできます。', '',
        '[テキスト起点](#テキスト起点)　·　[提供画像を活用](#提供画像を活用)　·　[スキルの使い方](../README.md)', '',
        '検索や分類の絞り込みには [ブラウザー版](index.html) を使えます。'
        'リポジトリ内の `examples/index.html` をブラウザーで開いてください。画像と3D表示にはインターネット接続が必要です。', ''
    ]
    for text, title, intro in [
        (True, 'テキスト起点', '**写真提供なし。** 種名から制作を始めた作例です。制作中には、公開資料の調査や参照図の生成も行います。'),
        (False, '提供画像を活用', '提供された画像を体形や模様の参考にした作例です。画像を使って既存モデルを改良したものも含みます。')
    ]:
        lines.extend(['## ' + title, '', intro, '', '| 立体図鑑で見る | 見どころ |', '| :---: | :--- |'])
        for a in items:
            if (a['start'] == 'text') != text:
                continue
            host = data['atlases'][a['group']]
            link = host + '#all/' + a['key']
            name, latin, note = [escape(a[k]) for k in ('name', 'latin', 'note')]
            label = labels[a['start']]
            image = f'<a href="{link}"><img src="{host}{a["poster"]}" alt="{name}の3Dモデル" width="310"></a>'
            detail = (f'**[{name} ↗]({link})**<br>*{latin}*<br>'
                      f'{groups[a["group"]]} · **{label}**<br><br>{note}')
            lines.append(f'| {image} | {detail} |')
        lines.append('')
    lines.extend(['---', '', '画像とモデルは公開図鑑を参照しています。リポジトリの配布物には含まれません。', ''])
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if the GitHub page is out of date')
    args = parser.parse_args()
    target = ROOT / 'README.md'
    markdown = render()
    if args.check:
        if target.read_text(encoding='utf-8') != markdown:
            raise SystemExit('Run python tools/gallery.py to update examples/README.md')
        print('Gallery pages agree.')
    else:
        target.write_text(markdown, encoding='utf-8', newline='\n')
