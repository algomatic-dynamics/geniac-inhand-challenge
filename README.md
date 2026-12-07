<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png">
    <img src="assets/banner.png" alt="落とさずに回し続けろ　多指ハンドによる in-hand manipulation チャレンジ　シミュレーション上での強化学習からSim2Realまで" width="100%">
  </picture>
</p>

<p align="center">
  <b>シミュレーションで鍛えた方策を、本物のロボットハンドへ。</b><br>
  GENIAC-PRIZE 2026 テーマ2 自由参加課題　｜　課題提供：株式会社Algomatic Dynamics
</p>

<p align="center">
  <img alt="応募締切 12/11（金）12:00" src="https://img.shields.io/badge/%E5%BF%9C%E5%8B%9F%E7%B7%A0%E5%88%87-12%2F11%EF%BC%88%E9%87%91%EF%BC%8912%3A00-BC4C00?style=for-the-badge">
  <img alt="定員 20名" src="https://img.shields.io/badge/%E5%AE%9A%E5%93%A1-20%E5%90%8D-0969DA?style=for-the-badge">
  <img alt="学習用GPU 事務局が提供" src="https://img.shields.io/badge/%E5%AD%A6%E7%BF%92%E7%94%A8GPU-%E4%BA%8B%E5%8B%99%E5%B1%80%E3%81%8C%E6%8F%90%E4%BE%9B-1F883D?style=for-the-badge">
  <img alt="決勝 実機のハンドを貸与" src="https://img.shields.io/badge/%E6%B1%BA%E5%8B%9D-%E5%AE%9F%E6%A9%9F%E3%81%AE%E3%83%8F%E3%83%B3%E3%83%89%E3%82%92%E8%B2%B8%E4%B8%8E-8250DF?style=for-the-badge">
</p>

LEAP V1 Kaizen の手のひらに、物体がひとつ。16関節の指で持ち替えながら、落とさずに回し続けてください。

予選はシミュレーションで方策を鍛えて、リーダーボードで競います。上位3チームは本物のハンドを受け取り、その方策を実機に持ち込みます。最後は、事務局のハンドで実機の性能を計測し、技術レポートと合わせて順位を決めます。

<!-- TODO: シミュレーションで物体を回している様子の GIF（assets/demo.gif）をここに置く -->

> [!NOTE]
> ルールブックとシミュレーション環境などは、初回公開版（v0.1）です。正式版（v1.0）はキックオフ（1月上旬）で公開し、それまでに内容が変わることがあります。

## お知らせ

| 日付 | 内容 |
| --- | --- |
| 2026-11-30 | 応募の受付を開始しました（12月11日（金）12:00まで）。募集要項と応募は[応募フォーム](https://forms.cloud.microsoft/pages/responsepage.aspx?id=Cy_7LSFNaEKVWXKSYUTJGEB46qftq6NIt62ItbXoMB1UQVVUOTg4Rk1HTjlQVkY5TjVUWldZNUNQRC4u&route=shorturl)から |

ルールの変更履歴は [CHANGELOG.md](CHANGELOG.md) にまとめています。

## このチャレンジの魅力

- **本物の多指ハンドを動かせる**　決勝に進んだ3チームには、LEAP V1 Kaizen を1台お貸しします。最終審査では、事務局の基準機で実機の性能を計測します。
- **GPU は用意します**　学習用の計算資源は事務局が提供します。手元に GPU がなくても参加できます。
- **Sim2Real を最後までやり切る**　シミュレーションで学習した方策を、実機で動かすところまで取り組めます。未知の物体への汎化も評価します。
- **経験は問いません**　Python、強化学習、ロボットの経験は問いません。シミュレーション環境と評価スクリプト、強化学習のベースラインを配布します。
- **成果はあなたのもの**　コードやモデルなどの成果の知的財産権は、参加者に帰属します（成果は原則として公開されます）。GENIAC-PRIZE の懸賞金の対象で、額と受賞枠は募集要項（応募フォーム）に載っています。

## 課題

| 項目 | 内容 |
| --- | --- |
| ハンド | LEAP V1 Kaizen（16関節）。手のひらを上に向けて固定する |
| やること | 手のひらに置いた物体を、手のひらの法線まわりに回し続ける（上から見て反時計回り） |
| スコア | 1回60秒の試行で、物体を回した角度の合計。落としたら、その試行はそこまで |
| 物体 | 公開物体3つ（立方体、円柱、直方体）と、事前に知らせない未知物体 |

LEAP V1 Kaizen は、カーネギーメロン大学（CMU）の LEAP Hand v1 をもとに Algomatic Dynamics が改良したハンドで、CMU の公式品ではありません。

詳しくは[ルールブック](rules/rulebook.md)をご覧ください。

## 進め方

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/step1-dark.png">
    <img src="assets/step1.png" alt="STEP 1 予選（オンライン・約3週間）：シミュレーションの中で、強化学習で方策を鍛え、リーダーボードで競います" width="100%">
  </picture>
</p>
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/step2-dark.png">
    <img src="assets/step2.png" alt="STEP 2 決勝（上位3チーム・約1週間）：貸し出した LEAP V1 Kaizen で、シミュレーションの方策を実機に移します" width="100%">
  </picture>
</p>
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/step3-dark.png">
    <img src="assets/step3.png" alt="STEP 3 最終審査（東京都内）：事務局の基準機で実機の性能を計測し、技術レポートと合わせて審査します" width="100%">
  </picture>
</p>

| 時期 | 内容 |
| --- | --- |
| 11月30日（月）〜12月11日（金）12:00 | 応募期間 |
| 12月中旬 | 抽選（応募者が定員を超えた場合） |
| 12月下旬 | 結果のご連絡 |
| 1月上旬 | キックオフ、環境の配布（録画を共有します） |
| 1月中旬 | 中間チェック（未知の物体での評価） |
| 1月下旬 | 予選締切、決勝進出チームの発表。発表後、決勝進出チームにハンドを発送 |
| 2月上旬〜中旬 | 決勝（実機への移行） |
| 2月中旬 | 最終審査（東京都内） |
| 2月下旬 | 結果発表 |

確定した日付と会場は、決まり次第このページとCHANGELOGでお知らせします。会場への来場が必須なのは、決勝に進んだ場合の最終審査（チームから1名以上）だけです。

## 参加するには

| 項目 | 内容 |
| --- | --- |
| 対象 | GENIAC-PRIZE 2026 テーマ2 のスクリーニングを通過した方 |
| 定員 | 20名。応募者が定員を超えた場合は、参加条件を満たす方の中から抽選します |
| 参加の形 | 個人、またはチーム（3名まで）。チームで応募する場合は、メンバー全員がそれぞれ応募フォームから、同じチーム名と代表者（ハンドの受け取りと返却の窓口）を書いて応募してください。個人で応募された方は、必要に応じて事務局がチームを編成します |
| 応募期間 | 11月30日（月）〜12月11日（金）12:00 |
| 応募方法 | [応募フォーム](https://forms.cloud.microsoft/pages/responsepage.aspx?id=Cy_7LSFNaEKVWXKSYUTJGEB46qftq6NIt62ItbXoMB1UQVVUOTg4Rk1HTjlQVkY5TjVUWldZNUNQRC4u&route=shorturl)から。募集要項もフォームに載っています |

**提供するもの**

- シミュレーション環境と強化学習のベースライン
- 学習用の計算資源（GPU）
- LEAP V1 Kaizen（決勝に進んだチームに1台、郵送でお貸しします。交換用の指先セット付き）
- ハンドの発送と返送の送料

**ご用意いただくもの**

- LEAP V1 Kaizen を USB で接続する PC（チームで1台、OS は問いません）と通信環境
- 最終審査の会場までの交通費・宿泊費（各自のご負担となります）

## まず触ってみる

ハンドの制御とシミュレーションには、LEAP V1 Kaizen の SDK [ghand](https://github.com/algomatic-dynamics/ghand) を使います。ghand のバージョンは `pyproject.toml` で固定しています。

必要なもの：Python 3.11 または 3.12、[uv](https://docs.astral.sh/uv/)

```bash
git clone https://github.com/algomatic-dynamics/geniac-inhand-challenge.git
cd geniac-inhand-challenge
uv sync
uv run eval/evaluate.py template
```

公開物体ごとに10回ずつ試行して、予選と同じ指標（回した角度の合計）を表示します（数分かかります）。提出用のテンプレート（`template/`）の見本の方策は、指を伸ばしたまま動かないので、スコアはほぼ 0 です。ここから物体を回せるようにするのが、このチャレンジです。

方策の書き方と提出の形は [template/](template/README.md)、ローカル評価は [eval/](eval/README.md)、強化学習のベースラインは [baseline/](baseline/README.md)、シミュレーション環境は [sim/](sim/README.md)、実機の動作確認は [hardware/](hardware/README.md) にあります。

## ドキュメント

| 文書 | 内容 |
| --- | --- |
| [ルールブック](rules/rulebook.md) | 競技のルール（課題、評価、使ってよいもの、禁止事項） |
| 評価の詳細（`rules/scoring.md`） | 評価指標と計測方法の詳細。キックオフで公開します |
| [FAQ](rules/faq.md) | ルールについての質問への回答。随時追加します |
| 参加規約 | 機材の貸与、成果の扱い、個人情報などの条件。確定したら、応募フォームとこのページでお知らせします |
| [募集要項](https://forms.cloud.microsoft/pages/responsepage.aspx?id=Cy_7LSFNaEKVWXKSYUTJGEB46qftq6NIt62ItbXoMB1UQVVUOTg4Rk1HTjlQVkY5TjVUWldZNUNQRC4u&route=shorturl) | 参加条件、参加者の決定方法、応募方法（応募フォームに載っています） |

ルールブックと参加規約が食い違う場合は、参加規約を優先します。

## リポジトリの構成

```
.
├── README.md
├── CHANGELOG.md        # ルールと配布物の変更履歴
├── LICENSE             # Apache-2.0
├── pyproject.toml      # 依存パッケージ（ghandのバージョンを固定）
├── rules/              # ルールブック、評価の詳細、FAQ
├── hardware/           # 実機の動作確認、指先セット、取扱説明書と安全上の注意
├── sim/                # シミュレーション環境とタスク定義
├── objects/            # 公開物体のモデル
├── eval/               # ローカル評価スクリプト
├── template/           # 提出用のテンプレート
├── baseline/           # 強化学習のベースライン（提出と同じ形）
├── tests/              # 環境のテスト
└── assets/             # この README の画像
```

`sim/`、`objects/`、`eval/`、`template/`、`baseline/` は初回公開版で、キックオフ（1月上旬）までに変わることがあります。

## 配布物のライセンス

ghand（ハンドのモデルを含む）と、このリポジトリの配布物（シミュレーション環境、評価スクリプト、ベースライン、公開物体のモデル）は、Apache-2.0 で公開しています（[LICENSE](LICENSE)）。成果を公開するときに配布物を含める場合も、このライセンスに従ってください。このリポジトリの外で事務局が別に配るものは、配るときにお知らせする条件に従ってください（詳しくは参加規約をご確認ください）。

## 質問・連絡

質問と連絡は、すべて窓口のメール（geniac-hand@algomatic-dynamics.com）で受け付けます。ルール、配布物の不具合、機材、個人情報、参加の辞退など、内容は問いません。

ルールについての質問では、ルールブックの条文番号（例：R3.3）を示してください。ルールの解釈にかかわる回答は、質問した人の名前を伏せて [FAQ](rules/faq.md) に載せます。

## 主催

- 課題提供：[株式会社Algomatic Dynamics](https://algomatic-dynamics.com/)
- GENIAC-PRIZE 2026（経済産業省・NEDO）
