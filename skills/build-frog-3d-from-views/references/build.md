# 制作と実行

## 作業の始め方

このスキルが置かれたフォルダを基準にする。元画像のない新規制作では先に [5方向の参照画像を作る](from-species.md)。この実行例は成体のカエル用。特殊な体形や別の動作には作業用のスクリプトや専用リグを使う。新規制作では作業用に design.json を複製して編集する。モデル本体、画像、出力先は案件ごとに分ける。スクリプトを改造するときは templates と scripts を一緒に作業用に複製する。

Python 3.10 以上と NumPy、SciPy、Pillow、scikit-image、xatlas、fast-simplification を使う。リポジトリ直下の requirements.txt で導入できる。Blender 版の出力には Blender 5.1 で確認した studio.py を使う。既に入っている実行環境を優先する。PowerShell で次のように実行できる。実際の配置に合わせてパスを選ぶ。

```powershell
$root = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$skill = Join-Path $root 'skills/build-frog-3d-from-views'
New-Item -ItemType Directory -Force -Path work | Out-Null
Copy-Item -LiteralPath (Join-Path $skill 'references/design.json') -Destination work/design.json
```

設計例は汎用の仮値なので、以下を読み、資料を測って書き換えてから生成する。既存の設定を編集する場合はコピーを省く。

```powershell
python -B (Join-Path $skill 'scripts/frog.py') work/design.json work/pass01
python -B (Join-Path $skill 'scripts/check.py') work/pass01
$blender = 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P (Join-Path $skill 'scripts/studio.py') -- work/pass01 --preview --width 1440 --samples 12
```

- frog.py は frog.glb と viewer.html を生成する。studio.py はそのGLBを読み、アクションを並べた frog.blend を保存して再読込する。--preview で preview.png も出力する。--frame、--az、--el で確認場面と角度を変えられる。既存ビルドを保護するので再試作は pass02 など新しい出力先にする。
- 追加の視点は保存済みの .blend を別々に開いて、カメラの位置とフレームだけを変えて描画する。写真の角度に合わせて輪郭を重ねる。特に口の正面と後肢の裏側を見る。

## 実行時に形状と動きを生成する仕組み

- anatomy.py と meshmath.py の断面、四肢、指の曲線を基準に、sculpt.py が距離場から皮膚の連続面を生成する。surface.py が面数を調整し、UVと皮膚の凹凸を作る。
- procedural.py が顎と口腔、眼球、眼瞼、舌を生成し、各部にウェイトを割り当てる。movement.py と behavior.py が呼吸や歩行などの関節運動を計算する。shape.py は形態に合わせて骨格と動きを調整する。
- skin.py と eyes.py が色と表面の反射を作り、buffer.py が接地を補正し、GLBに書き込む。templates/viewer.html は実行時にモデルを埋め込むための空のテンプレート。
- texture が 512 または 1024 のときは形状も試作用の解像度になる。最終版は 2048 以上で生成し、細部や接地を再確認する。

## 設計データ

UTF-8のJSON。例は [design.json](design.json) にある。label に表示名、scientific に確認できた学名を入れる。学名不詳は空文字。svl_mm は分かるときだけ吻端から総排泄孔までのミリ値を指定する。null のときは作業用に32 mmを仮定し、モデルにも仮寸フラグが付く。脚を伸ばした全長と混同しない。

| 項目 | 使い方 |
|---|---|
| body、head、height、snout | 胴幅、頭幅、体の厚み、吻の長さの倍率。1を基準に写真と比較して少しずつ変える |
| leg、muscle、disc、eye | 四肢の相対的長さ、筋肉の太さ、指先の円盤、眼球と眼窩の倍率。手足と眼を変えたら動作を再確認 |
| gland、ridge、brow | 目の後方の隆起、背側の稜、眼の上の突起。0で追加なし、1で明瞭。素体固有の起伏は残る |
| web | 元の薄い水かきに後足の膜を追加する場合は0.5超〜1。小さい値では追加しない。膜の切除、指ごとの深さ、前肢の大きな膜は個別造形 |
| back、belly、mark | 必須の背・腹・濃い模様の色。各色は0〜255のRGB配列。光沢、影、白背景を外した中間調を使う |
| limb、pad、fleck、iris | 四肢、趾端、明るい散点、虹彩の色。pupil は horizontal、slit、vertical、round |
| marking、amount、bands、mottle | plain、mottle、speckle、bands、reticulate から模様を選ぶ。続く3値は模様、脚の帯、細かな斑点の強さを0〜1で指定 |
| stripe、stripe_color | 背中の線の中心からの距離を素体座標で指定。負値で無効、0で正中線、正値で左右一対。色はRGB |
| wetness、relief | 水膜の強さは0〜1、粒子の起伏は1が基準。湿潤な個体なら0.8〜1、乾いた部分が多ければ0.2〜0.5から照明を動かして比較 |
| texture、seed | 試作512か1024、仕上げ2048か4096。ランダムな細部を比較時に固定する整数シード |
| actions | Idle、Walk、Jump、Feed から必要な名前を配列で指定。空配列で静止モデル。専用ビューアーは収録した動きだけを表示し、複数なら連続再生もできる |

## 写真の位置合わせ

views は次の例のように、使用する各画像の投影を配列で渡す。手元の画像の実際の位置を読み直す。ファイルのパスは design.json の親からの相対指定または絶対指定。添付元にアクセスできず手元に画素データがない場合、見えている模様を記述して生成し、直接投影していないことを伝える。

```json
{
  "views": [
    {
      "image": "back.jpg",
      "view": "top",
      "regions": ["body"],
      "strength": 0.78,
      "anchors": [[0,134,512,134],[-98,269,414,269],[98,269,610,269],[-155,565,357,565],[155,565,667,565],[0,824,512,824]]
    }
  ]
}
```

- anchors の各行は「基準素体の平面座標2値、写真の横ピクセル、縦ピクセル」。写真はEXIF回転適用後の左上が原点。3点以上の非共線な対応から三角形ごとに補間する。四隅だけで済ませず、眼、鼓膜、肩、膝などの一致点を追加する。凸包外は補助色になる。
- 基準素体は +X がサンプルの斜め表示で手前に来る側、+Y が吻から尻へ、+Z が床から上。変形させる前の座標を使う。top と belly は X,Y、side+ と side- は Y,Z、front と rear は X,Z。カメラ位置で side+ と side- を選び、左右の写真がなければ左右対称と決めつけない。
- 1枚の斜め写真では、よく見える面から小さな範囲を投影する。異なる部位の重なりを除くには、同じ画像で投影設定を分ける。regions は body、fore、hind、pads の配列。指定なしは body のみ。mask に元写真と同じ解像度の白黒マスクを指定すると白だけが有効。透過PNGのアルファも反映する。strength は0〜1。white は白飛び抑制の閾値で既定236。白い斑紋が消えるときはマスクを使い、white を280程度に上げる。
- アンカーの目安は次表。± は左右それぞれ符号を選ぶ。厳密な数値は frog.py 内の procedural.generate(c) が返す src の p2、f2、uv2 と skin を参照する。解像度を変えると頂点番号が変わるので、位置で対応を取る。

| 部位 | X | Y | Z |
|---|---:|---:|---:|
| 吻端 | 0 | 134 | 266 |
| 鼻孔 | ±39 | 169 | 290 |
| 眼 | ±98 | 269 | 312 |
| 鼓膜 | ±129 | 350 | 254 |
| 肩 | ±130 | 415 | 152 |
| 肘 | ±222 | 464 | 103 |
| 手首 | ±237 | 332 | 15 |
| 胴の外側 | ±155 | 565 | 157 |
| 膝 | ±253 | 607 | 75 |
| 踵 | ±84 | 870 | 101 |
| 後足の付け根 | ±266 | 680 | 14 |
| 尻 | 0 | 824 | 102 |

## 検証と納品

1. check.py の結果を読み、数値異常、床下に出る頂点、動きのないジャンプ、埋め込んだGLBの不一致を調べる。再読込した実物でも、眼窩・手首・膝・口の境界と投影のつなぎ目を確認する。頂点検査だけでは隠れた貫通や不自然なポーズを検出しきれない。
2. 生成したGLBは移動量をルートに保持し、HTMLとBlenderはカメラで追う。4本の場合は60 fpsで Walk が1、Jump が205、Feed が325、Idle が505フレームから始まる。全長18.4秒。アクションを絞ったときはタイムラインのマーカーに従う。動きの検証は足裏の接地、舌と獲物の接触、切替前後の位置を優先する。
3. 動画が必要なときは、Blenderで範囲を決めて連番PNGを書き出し、利用可能な FFmpeg で60 fps、H.264、yuv420p、faststartのMP4にする。等速を含め、見やすければ跳躍と捕食のスロー再生を後から加える。最後までデコードし、足先や獲物が切れていないか確認する。
4. WebGL 2 対応のビューアーで回転、ズーム、視点ボタン、個別再生、連続再生、停止、速度、シークを利用できる範囲で試す。足したクリップが選択肢にあるかも見る。ファイル名を変える場合もビルド一式を同じ版で揃える。
