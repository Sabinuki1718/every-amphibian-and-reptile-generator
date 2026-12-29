"""Compare five registered, shadow-free views. Originals are read only. Requires NumPy, SciPy, Pillow."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

VIEWS = dict(front="正面", side="側面", rear="背面（後方）", top="真上", belly="腹面")
TITLES = dict(reference="生成した参照画像", renders="新モデル", previous="旧モデル")
N = 1024


def silhouette(path, threshold, visual, keep_holes):
    on_white = False
    with Image.open(path) as im:
        im.load()
        w, h = im.size
        rec = dict(file=path.parent.name + "/" + path.name, size=[w, h])
        if visual:
            rec["reason"] = "目視比較のみ"
            return rec, None, None
        mask_file = path.with_suffix(".mask.png")
        if mask_file.is_file():
            with Image.open(mask_file) as m:
                if m.size != im.size:
                    raise ValueError(f"{mask_file} の寸法が元画像と異なります")
                mask = np.asarray(m.convert("L")) >= 128
            rec["mode"] = "mask"
        elif ("A" in im.getbands() or "transparency" in im.info) and im.convert("RGBA").getchannel("A").getextrema()[0] < 128:
            mask = np.asarray(im.convert("RGBA").getchannel("A")) >= 128
            rec["mode"] = "alpha"
        else:
            on_white = True
            mask = np.asarray(im.convert("RGB")).min(axis=2) < threshold
            rec["mode"] = f"min(R,G,B) < {threshold}"
    if not mask.any():
        rec["reason"] = "輪郭を検出できません"
        return rec, None, None
    labels, _ = ndimage.label(mask)
    areas = np.bincount(labels.ravel())[1:]
    if areas.max() / areas.sum() < .96:
        rec["reason"] = "前景が分離しています。姿勢や背景を点検"
        return rec, None, None
    mask = labels == areas.argmax() + 1
    rec["filled_holes"] = on_white and not keep_holes
    if rec["filled_holes"]:
        mask = ndimage.binary_fill_holes(mask)
    y, x = np.nonzero(mask)
    x0, x1, y0, y1 = int(x.min()), int(x.max()), int(y.min()), int(y.max())
    rec["box_xyxy"] = [x0,y0,x1,y1]
    if x0 == 0 or y0 == 0 or x1 == w-1 or y1 == h-1:
        rec["reason"] = "輪郭が画像端に接触しています"
        return rec, None, None
    # Recenter the silhouette and preserve its aspect ratio. Do not warp local landmarks.
    span = max(x1-x0+1, y1-y0+1)
    u = ((np.arange(N)+.5)/N-.5)*span
    rows = np.floor(u+(y0+y1+1)*.5).astype(int)
    cols = np.floor(u+(x0+x1+1)*.5).astype(int)
    normalized = mask[np.ix_(rows.clip(0,h-1),cols.clip(0,w-1))]
    return rec, normalized, mask


def overlap(a, b):
    if a is None or b is None or not a.any() or not b.any():
        return None
    return round(100 * int((a & b).sum()) / int((a | b).sum()), 1)


def percent(value):
    return "目視確認" if value is None else f"{value:.1f}%"


def report(groups, result):
    rows = []
    for view, label in VIEWS.items():
        cells = []
        for group in groups:
            item = result["images"][group][view]
            file = item["file"]
            w, h = item["size"]
            subtitle = f"{w} × {h}" if group == "reference" else percent(item["iou_pct"])
            note = item.get("reason", "")
            photo_style = ""
            if "box_xyxy" in item and not note:
                x0, y0, x1, y1 = item["box_xyxy"]
                scale = 91 * w / max(x1-x0+1, y1-y0+1)
                photo_style = (f' style="position:absolute;width:{scale:.4f}%;height:auto;left:50%;top:50%;'
                               f'transform:translate({-50*(x0+x1+1)/w:.4f}%,{-50*(y0+y1+1)/h:.4f}%)"')
            cells.append(f'<figure><a href="{file}"><img{photo_style} loading="lazy" src="{file}" alt="{TITLES[group]}の{label}"></a>'
                         f'<figcaption>{TITLES[group]}　{subtitle}<small>{note}</small></figcaption></figure>')
        rows.append(f'<h2 id="{view}">{label}</h2><section>{"".join(cells)}</section>')
    nav = "　".join(f'<a href="#{k}">{v}</a>' for k,v in VIEWS.items())
    score = percent(result["top_vs_mirrored_belly_pct"])
    raw_score = result.get("same_canvas_top_vs_mirrored_belly_pct")
    raw_text = f"同じ画素枠のままで {percent(raw_score)}。" if raw_score is not None else ""
    method = "白背景では反射などで生じた輪郭内の穴を埋めています。指の隙間は原画像でも確認してください。" if any(
        q.get('filled_holes') for group in result['images'].values() for q in group.values()) else ""
    return f"""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>5方向の形態比較</title>
<style>
body{{margin:4% auto;width:92%;max-width:1400px;font:15px/1.8 system-ui;color:#203631;background:#f6f6ef}}
h1,h2{{font-family:serif}}a{{color:#215b4c}}p{{max-width:58em}}
section{{display:grid;gap:14px;grid-template-columns:repeat({len(groups)},minmax(0,1fr))}}
figure{{background:white;border:1px solid #d4dacf;border-radius:12px;padding:13px;margin:0}}
figure a{{display:block;position:relative;width:100%;overflow:hidden;aspect-ratio:1}}
img{{display:block;width:100%;height:100%;object-fit:contain}}
figcaption{{padding:9px 3px 0;border-top:1px solid #d4dacf}}small{{display:block;color:#875631}}
@media(max-width:700px){{section{{grid-template-columns:1fr}}}}
</style><body><h1>5方向の形態比較</h1><nav>{nav}</nav>
<p>真上と{result["mirror"]}反転した腹面の重なり　{raw_text}　位置と大きさを合わせた結果　{score}。
画像を選ぶと原寸で開けます。</p>
<p>数値は、縦横比を保って外接枠の中心と長辺をそろえた輪郭の重なり（IoU）です。
各モデルは同じ方向の生成画像と比べています。実物の寸法精度は評価していません。{method}
向き、姿勢、背景の抽出に問題がある場合は数値を使わず、目や口、関節、模様を目視で確認してください。</p>
{"".join(rows)}<p><a href="#">先頭に戻る</a></p></body></html>"""


def main():
    parser = argparse.ArgumentParser(description="正面、側面、後方、真上、腹面の画像を比較")
    parser.add_argument("root", type=Path, help="reference/ と renders/ を置く作業フォルダ")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--references-only", action="store_true", help="造形前の5枚だけを検査")
    mode.add_argument("--previous", action="store_true", help="previous/ の旧モデルと比較")
    parser.add_argument("--visual-only", action="store_true", help="輪郭を数値化せず画像を並べる")
    parser.add_argument("--horizontal", action="store_true", help="真上と腹面で頭が同じ左右の端を向く場合に腹面を上下反転")
    parser.add_argument("--keep-holes", action="store_true", help="白背景で体に囲まれた空隙を維持")
    args = parser.parse_args()
    groups = ["reference"]
    if not args.references_only:
        groups.append("renders")
    if args.previous:
        groups.append("previous")
    result = dict(images={}, grid=N, method="bbox center, longest side, no rotation, intersection / union")
    masks, original = {}, {}
    for group in groups:
        images = result["images"][group] = {}
        masks[group] = {}
        for view in VIEWS:
            p = args.root / group / (view + ".png")
            try:
                rec, a, raw = silhouette(p, 226 if group=="reference" else 241, args.visual_only, args.keep_holes)
            except (OSError, ValueError) as e:
                parser.error(f"{p} の確認が必要です。{e}")
            if group == "reference" and view in ("top","belly"):
                original[view] = raw
            if rec.get("reason") and not args.visual_only:
                print(rec["file"], rec["reason"])
            if group != "reference":
                rec["iou_pct"] = overlap(masks["reference"][view], a)
            images[view] = rec
            masks[group][view] = a
    ref = masks["reference"]
    mirror = np.flipud if args.horizontal else np.fliplr
    result["mirror"] = "上下" if args.horizontal else "左右"
    result["top_vs_mirrored_belly_pct"] = overlap(ref["top"], None if ref["belly"] is None else mirror(ref["belly"]))
    dorsal, ventral = original["top"], original["belly"]
    if dorsal is not None and ventral is not None and dorsal.shape == ventral.shape:
        result["same_canvas_top_vs_mirrored_belly_pct"] = overlap(dorsal,mirror(ventral))
    stem = "reference-check" if args.references_only else "comparison"
    (args.root / (stem+".html")).write_text(report(groups,result), encoding="utf-8")
    (args.root / (stem+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(stem+".html", stem+".json", "真上と腹面", percent(result["top_vs_mirrored_belly_pct"]))
    for group in groups[1:]:
        print(TITLES[group], " ".join(k+" "+percent(rec["iou_pct"]) for k,rec in result["images"][group].items()))


if __name__ == "__main__":
    main()
