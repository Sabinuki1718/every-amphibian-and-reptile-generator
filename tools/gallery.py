"""Render the GitHub gallery from the same records as the GitHub Pages index."""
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
    host = data['pages']
    if host != 'https://sabinuki1718.github.io/every-amphibian-and-reptile-preview/':
        raise ValueError('Check the public preview site URL')
    for field in ('name', 'key'):
        if len({a[field] for a in items}) != len(items):
            raise ValueError(f'Duplicate gallery entry for {field}')
    for a in items:
        if a['start'] not in labels or a['group'] not in groups:
            raise ValueError(f"Check the labels for {a['name']}")
        if not re.fullmatch(r'[a-z0-9-]+', a['key']):
            raise ValueError('Invalid model directory')
        if not re.fullmatch(r'[a-z0-9-]+\.webp', a['poster']):
            raise ValueError(f"Check the poster for {a['name']}")
        if a['key'] in ('cranwell', 'leopard-gecko') and a['poster'] != 'normal.webp':
            raise ValueError(f"Use the normal morph for {a['name']}")
    counts = '・'.join(f"{title}{sum(a['group'] == k for a in items)}種" for k, title in groups.items())
    lines = [
        '# 3Dモデル作例集', '',
        f'**{counts}**　画像または種名を選ぶと、GitHub Pagesの種ごとのページで3Dモデルを回したり、動きを再生したりできます。', '',
        f'[すべての作例を検索・絞り込み ↗]({host})', '',
        '[テキスト起点](#テキスト起点)　·　[提供画像を活用](#提供画像を活用)　·　[スキルの使い方](../README.md)', '',
    ]
    for text, title, intro in [
        (True, 'テキスト起点', '**写真提供なし。** 種名から制作を始めた作例です。制作中には、公開資料の調査や参照図の生成も行います。'),
        (False, '提供画像を活用', '提供された画像を体形や模様の参考にした作例です。画像を使って既存モデルを改良したものも含みます。')
    ]:
        lines.extend(['## ' + title, '', intro, '', '| 3Dで見る | 見どころ |', '| :---: | :--- |'])
        for a in items:
            if (a['start'] == 'text') != text:
                continue
            link = host + 'models/' + a['key'] + '/'
            name, latin, note = [escape(a[k]) for k in ('name', 'latin', 'note')]
            label = labels[a['start']]
            morph = '（ノーマル）' if a['poster'] == 'normal.webp' else ''
            image = f'<a href="{link}"><img src="{link}{a["poster"]}" alt="{name}{morph}の3Dモデル" width="310"></a>'
            detail = (f'**[{name} ↗]({link})**<br>*{latin}*<br>'
                      f'{groups[a["group"]]} · **{label}**<br><br>{note}')
            lines.append(f'| {image} | {detail} |')
        lines.append('')
    lines.extend(['---', '', '画像と表示用の軽量3Dデータは別の公開サイトに置いています。スキルの配布物には含まれません。', ''])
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
