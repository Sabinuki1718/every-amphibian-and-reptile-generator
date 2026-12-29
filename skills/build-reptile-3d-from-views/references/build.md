# 制作と出力

## 作業を始める

既存モデルの色変更には [配色の追加手順](variants.md) を優先する。専用の接続・動作には [動きの確認項目](behaviours.md) を使う。

Python 3.10 以上、NumPy、SciPy、Pillow を使用する。スキルに同梱した scripts と templates を同じ親フォルダにコピーし、選んだ references/*.json をその親の design.json として編集する。プログラムと設定は直接パス指定でもよい。試作と本番は別フォルダで実行する。scripts/package_glb.py、scripts/variants.py と templates/viewer.html はビューア・検査・出力で共用するため、一緒にコピーする。

~~~sh
python scripts/make.py design.json draft --source views --quality 0.25
python scripts/check.py draft
python scripts/make.py design.json final --source views --quality 1
python scripts/check.py final --record
~~~

views が空でも素体だけの試作は可能。元画像のない新規依頼では先に [5方向の参照画像を作る](from-species.md)。実測した比率を設定と形状に反映し、対応する投影を設定する。直接投影できない方向も形状と完成後の照合に使う。--source 省略時は設定ファイルの親を基準に画像を探す。実行結果は reptile.glb と viewer.html。quality はテクスチャの寸法倍率で 0.18〜1.5、1 は 6144 × 4096。鱗の数は別設定。試作で数を抑えるには scale_spacing を大きくする。最終版を作る前に、部位ごとの鱗の寸法に戻す。

## 座標と編集

- 設計座標は [s, y, z]。吻端 s=70、総排泄孔の目安 s=570、横方向 y は中心から正負、床 z=0、上が正。1単位は svl_mm / 500 mm。ratio は尾長÷頭胴長。指定や実測の寸法がある場合は scale_estimated を false にする。甲長や全長をそのまま頭胴長に入れない。
- profile は [s, 半幅, 上端高さ, 下端高さ] を s 昇順に並べる。前後端は半幅0、上下端を同じ高さとする。トカゲ型の尾先は s=1299 に固定し、曲げる際に ratio を反映する。ほかの型は末端を s=570+500×ratio にする。平面に投影した中心線を基準にするので姿勢によって外接寸法は変わる。
- eye は眼の中心 [s, 正の横距離, z]、eye_radius は半径。pupil_width、pupil_height は縦横の倍率。limbs.front、limbs.hind の4点は付け根、中間関節、手首または足首、掌または足の中心。toes は前後それぞれ掌からの [前後差, 外側への差] の配列。toes の数と爪のある指を区別し、claws で先頭から爪を付ける本数を前後別に指定できる。
- label は表示名、scientific は分かるときだけ設定。pigment は RGB 0〜255。mattness は粗さ、plate_relief は立体鱗の高さ倍率、scale_spacing は間隔倍率、scale_profile は [s, 基準間隔] の配列。region_height と region_spacing で skin、lid、arm、toe の倍率を個別に調整できる。keel は中央の稜の強さ、overlap は後縁の出方を調整する。元のキノボリトカゲの値をすべての種に適用しない。
- focus.head と focus.macro は [s, y, z, 横の視野幅]。変形前の実際の座標を使う。単色とカラーの拡大中心をそろえる。actions は必要な動きだけを配列に入れ、静止は []。各型の名称は scripts/make.py の FORMS にある。reel は通常 auto、トカゲの4動作の編集例に限り tree。

## 色を資料に合わせる

写真は色の転写を補助する。寸法の自動推定は行わない。前景の位置と撮影方向を見て、側面像の高さ、上面像の幅を個別に合わせる。背景の白抜き用の近似マスクは scripts/scales.py の photo にある。白い個体、無彩色、複雑な背景では、透過画像、または同じ寸法のマスク画像を指定する。たとえば "masks":{"side":"mask.png"} とし、白を対象・黒を除外領域とする。マスク、透過、簡易判定の順で使用する。画角の異なる写真を同じ位置に重ねない。映り込みや目の重複があれば部位マスクを調整し、色が取れない面は指定色を使う。

### トカゲ型

最初の作例と同じ4方向に対応する。views には使用するキーだけを置く。側面・上面は縦横比を保ち幅1344に換算。横向きの顔が逆なら x の出力を降順にする。projection は元の設計位置から新しい画像の位置への区分線形補間。配列の各組は [設計上の基準画素, 資料上の画素]。

~~~json
{
  "views": {"side":"side.jpg","top":"top.jpg","front":"front.jpg","rear":"rear.jpg"},
  "projection": {
    "lateral_x":[[70,70],[157,157],[570,570],[1299,1299]],
    "lateral_y":[[0,0],[540,540]],
    "dorsal_x":[[53,53],[136,136],[575,575],[1291,1291]],
    "dorsal_y":[[0,0],[378,378],[756,756]]
  }
}
~~~

側面の基準は [s,540−z]、上面の基準は吻53、眼136、腰543、尾端1291、中心線の高さ378。正面と後面は幅1024換算、中心512にある喉と尾の下側を補う。別構図では scales.py の throat と band の位置も合わせ直す。側面で四肢が重なる場合は limbs.py の色の転写範囲を限定する。

### ヘビ・カメ・ワニ型

side、top、belly に対応し、提供された方向にだけ投影する。正面と後面は立体の採寸に使う。幅1344換算。使用する画像ごとに projection を指定する。各行は [s, 中心x, 中心y, 正方向の端x, 正方向の端y]。側面は中心から背の端、上面・腹面は中心から同じ解剖学的側の端へ向かう。反対側は中心を挟んで補間する。曲がった胴や尾は中心線と法線の対応点を増やす。端2点だけで全体を塗らない。以下は構文例。

~~~json
{
  "views":{"top":"dorsal.png"},
  "projection":{"top":[[70,68,382,68,383],[155,217,310,218,335],[348,583,450,596,480],[570,1060,317,1061,333],[690,1290,353,1290,354]]}
}
~~~

## 検査と出力

- check.py はこの生成器のGLBに対応する。画像、法線、索引、ウェイト、各鱗と甲板の頂点範囲・厚み・閉じた辺、各クリップの最低点、HTML内のGLBとのバイト一致を検査する。統合版では色名、材質の割当、色ごとのアニメーション対象も検査する。Pythonの最適化オプションは使わない。負の最低点の警告や不自然な浮きが出たら該当する部位と時刻を調べる。検査だけでは形の似方や貫通は判定できない。
- 単体HTMLはWebGL 2で再生する。全身・接写・真上・腹側・鱗または甲板・単色・回転・スロー再生を確認する。表示が重い場合は部位別に密度を調整した軽量版を用意する。元モデルの立体を一律に消さない。
- Blender 5.1 で下記のように背景実行する。環境に合わせて実行ファイルのパスを指定する。--save でテクスチャ内蔵の reptile.blend を保存、再読込する。--preview で全身を出すときは --save も付ける。shots は名前、方位角、仰角、画角計算の始点と終点、横縦比の順。head、macro、clay で始まる名前は focus を使い、clay は単色。負の仰角で床を消す。姿勢指定は --frame を使う。

~~~sh
blender -b --factory-startup --python-exit-code 1 -P scripts/studio.py -- final --save --preview --width 2160 --samples 24 --shots head:56:14:0:1500:1.6,macro:55:28:0:1500:1.7,clay:55:28:0:1500:1.7,side:90:6:0:1500:2.4,belly:90:-88:0:1500:2
~~~

- 動画には ModernGL、OpenGL 3.3、imageio-ffmpeg を使う。GLBを再出力するたびに check.py final --record で姿勢を更新する。次の1行目で構図を確認し、必要なら scripts/motion.py を作業用に調整後、2行目で 1920×1080、60fps の無音の motion.mp4 を作る。静止モデルには不要。動画の別経路として Blender のタイムラインも使える。

~~~sh
python scripts/motion.py final --sheet
python scripts/motion.py final
~~~

- HTML・GLB・Blenderで同じ種、同じ版の動きが再生できるか確認する。MP4の冒頭、中盤、最後と、Blenderを開き直した後のタイムライン、内蔵画像、動作色を確認する。最終ファイルにだけ種名などの一意な接頭辞を付ける。中間の npz と sheet.png は作業用。

### 色別の編集と動画

統合版の HTML はすべての色を含む。Blender と動画には --variant に表示名を指定して1色ずつ出す。省略時は先頭色。別の色も保存するときは、出力済みの reptile.blend、sheet.png や motion.mp4 を改名しておくか、色ごとに別ディレクトリで実行する。通常のモデルに --variant は不要。

~~~sh
python scripts/check.py collection --record
python scripts/motion.py collection --sheet --variant スーパーレッド
python scripts/motion.py collection --variant スーパーレッド
blender -b --factory-startup --python-exit-code 1 -P scripts/studio.py -- collection --variant トランスルーセント --save --preview
~~~

新しい動作は、同梱の設計に合わせて1クリップ内で共通の昇順時刻を用い、動画に合わせる場合は60fpsの等間隔で作る。GLBには1動作ずつ名前、長さとルートの前進量を保存する。色のアニメーションには各色の該当材質に同じ係数のトラックを付ける。Blender用スクリプトは選択した色を固定し、材質の動作色を実時間に合わせてシェーダーに移す。トラックは通常の乗数 [1,1,1,1] で開始・終了し、対象の材質には識別できる短い一意な名を付ける。ほかの動作への遷移でも元の色に戻るか再確認する。
