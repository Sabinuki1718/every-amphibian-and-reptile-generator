# Every Amphibian and Reptile Generator

**Codex にこのリポジトリのURLと種名を渡すだけで、両生類・爬虫類の動く3Dモデルを作れます。** 写真は任意です。

## Codex への頼み方

次の2行をコピーし、「ニホンアマガエル」を作りたい種名に変えて Codex に送ってください。

```text
https://github.com/Sabinuki1718/every-amphibian-and-reptile-generator
このリポジトリを使って、ニホンアマガエルを3Dで作ってください。
```

**事前のスキル登録は不要です。** リポジトリの取得や Python 環境の準備、必要なライブラリのインストールも Codex に任せられます。

3Dモデル（GLB）と一緒に、ブラウザーで開けるビューアー（HTML）も生成します。好きな角度から眺めたり、動きを再生したりできます。

> GitHub にアクセスしてコードを実行できる Codex 環境でお試しください。設定によってはダウンロードや実行の許可を求められます。実物の調査にはウェブ検索を、写真がない場合の参照図づくりには画像生成を使います。

**[3Dモデル作例集を開く →](https://sabinuki1718.github.io/every-amphibian-and-reptile-preview/)**　両生類5種・爬虫類9種。種名から制作したキボシイシガメや、提供画像を使ったニホンスッポン、リュウキュウカジカガエルなどを見比べられます。[制作の起点別に見る](examples/README.md)

### 動きを指定する

見たい動きがあれば、種名に続けて書き添えてください。

```text
https://github.com/Sabinuki1718/every-amphibian-and-reptile-generator
このリポジトリを使って、ニホンイシガメを3Dで作ってください。歩く動きと、頭・脚・尾を甲羅に引っ込める動きを付けてください。
```

### 写真を添えて個体の特徴を再現する

種名だけでも制作できますが、特定の個体の体形や模様は推定になります。写真を1枚添えるだけでも、写っている特徴を反映できます。同じ個体を横と真上から撮った写真があれば、体の厚みと幅を別々に確認でき、再現精度が上がります。

```text
https://github.com/Sabinuki1718/every-amphibian-and-reptile-generator
このリポジトリを使って、添付写真のアカハライモリを3Dで作ってください。背中の凹凸とお腹の斑紋を再現してください。歩く動きと泳ぐ動きも見たいです。
```

## 3つのスキル

| スキル | 役割 |
| --- | --- |
| [生物調査](skills/research-biology-3d/SKILL.md) | 分類、解剖、行動の根拠を調べ、造形・関節・接地・検品の条件にまとめます。 |
| [両生類の制作](skills/build-frog-3d-from-views/SKILL.md) | カエルの皮膚や指、水かき、跳躍と捕食を扱います。イモリやサンショウウオでは尾や外鰓の構造に合わせて設計します。 |
| [爬虫類の制作](skills/build-reptile-3d-from-views/SKILL.md) | トカゲ、ヘビ、カメ、ワニの体形を起点に、立体的な鱗や甲板、関節、種特有の動き、色違いを設計します。 |

### 制作の流れ

1. 指定した種と、必要に応じて成長段階やモルフを確認し、実物写真や文献から特徴と動きを調べます。
2. 写真がある場合は、写っている個体の輪郭や模様を優先します。種名だけの場合は調査に基づいて正面・側面・後方・真上・腹面の5方向の参照画像を生成します。
3. 各方向の比率、指の本数、関節の位置、模様のつながりを比較します。生成した参照画像は実物資料と照合し、見えない部分の推定を区別します。
4. 体形と表面を造形し、骨格と動きを組み込みます。写真や生成参照図から色を投影する際は、対応点と部位を指定します。眼球を別に作る場合は、画像ごとに `exclude_eyes` で目の範囲を指定し、皮膚や鱗への二重写りを防ぎます。
5. GLBを書き出して読み直し、複数の視点と動作の途中で、接地や体のめり込みを確認します。

種名を受け取って調査と設計を進めるのは Codex です。Python の生成スクリプトは設計用の JSON を入力にします。標準の生成例はカエル成体・トカゲ・ヘビ・硬い甲羅のカメ・ワニの5体形です。有尾類、幼生、特殊な体形や収納・威嚇などの動作には、対象に合わせた追加の造形・リグ・コード調整が必要です。

観察用のHTMLは WebGL 2 対応ブラウザーで開けます。編集用の出力には別途 Blender が必要です。動画の作成方法は制作手順に記載しています。

## 手動でスキルを登録する場合（任意）

毎回URLを渡さずに使いたい場合は、3つのスキルを Codex に登録できます。冒頭の依頼例を試すときは、この手順を省けます。

このリポジトリを取得し、ルートで以下を実行します。Python 3.10 以上を使います。検証環境は Windows、Python 3.10、Blender 5.1 です。

```sh
python -m venv .venv
```

PowerShell では `.\.venv\Scripts\Activate.ps1`、macOS / Linux では `source .venv/bin/activate` で仮想環境を有効にします。

```sh
python -m pip install -r requirements.txt
python tools/sources.py
python tools/install.py
```

- 3つのスキルを `$CODEX_HOME/skills` にコピーします。未設定時は `~/.codex/skills` を使います。同名のフォルダーが1つでもあればコピーを始めません。別の場所で試すときは `--dest` で親フォルダーを指定します。
- 登録後に Codex を再起動します。制作時も依存ライブラリを入れた仮想環境の Python を使うように伝えてください。
- 登録したスキルを明示的に選ぶ場合は、依頼の先頭に `$build-frog-3d-from-views` または `$build-reptile-3d-from-views` を付けます。

## 設計例を使ってローカルで動作確認する（任意）

以下は設計例からローカルで新しく形状と動きを生成し、GLBの構造、スキニング、動作、HTMLに埋め込んだデータの一致を検査します。検索・画像生成や個体の再現性を評価するテストは別に行います。

```sh
python tools/smoke_test.py work/first --forms frog snake
```

`work/first/frog/viewer.html` と `work/first/snake/viewer.html` をブラウザーで開くと、視点や動作を切り替えられます。`--forms` を省略すると5体形すべてを検証します。毎回新しい出力先を指定してください。立体鱗の多い例ではファイルが大きくなるため、空き容量に余裕を持たせてください。

`python tools/test_eye_projection.py` で目の除外範囲と境界、部位別の投影を検査できます。テスト用の色はメモリ上で作るため、写真は不要です。

- [両生類の設計と写真の対応点](skills/build-frog-3d-from-views/references/build.md)
- [爬虫類の設計と写真の投影](skills/build-reptile-3d-from-views/references/build.md)
- [モルフや色違いの追加](skills/build-reptile-3d-from-views/references/variants.md)

作例を更新するときは `examples/index.html` の `catalog` を編集し、`python tools/gallery.py` でGitHub用の一覧を再生成します。`python tools/gallery.py --check` で両方の掲載内容を照合できます。作例の専用ページと閲覧用データは[公開用リポジトリ](https://github.com/Sabinuki1718/every-amphibian-and-reptile-preview)の `models/<key>/` に分けて配置します。

## 配布範囲とライセンス

**配布するのは作り方だけです。** 調査・造形・検証の手順、生成コード、設定例、空のビューアーテンプレートを収録しています。写真、生成した参照画像、完成モデル、保存済みの素体、テクスチャ、リグやモーションのデータ、動画は含みません。

このリポジトリの自作コードと手順書には [MIT License](LICENSE) を適用します。各自で用意した写真や第三者の資料には、それぞれの利用条件があります。

写真・作業中の設定・生成物は `work/` などスキルの外に保存してください。`.gitignore` は配布対象のソースだけを登録できるようにしています。変更を送る前に `python tools/sources.py` と `git diff --cached --stat` で内容を確認してください。
