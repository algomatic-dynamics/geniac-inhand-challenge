# シミュレーション

予選で使うシミュレーション環境です。ghand の MuJoCo のシーン（`cube_face_up`）をもとに、手のひらを上に向けた LEAP Hand V1 Kaizen の上に物体を置き、物体を回し続ける課題を、[Gymnasium](https://gymnasium.farama.org/) の環境として実装しています。

> [!WARNING]
> 初回公開版です。【仮】と書いた値は、ルールブックで【未定】の項目に入れた仮の値で、キックオフ（1月上旬）までに変わることがあります。課題の設定は [task.py](task.py) にまとめています。

## 使い方

```python
from sim import InHandRotationEnv

env = InHandRotationEnv()  # objects/ の公開物体をすべて使う
obs, info = env.reset(seed=0)
while True:
    action = obs["joint_target"]  # 16関節の目標角（rad）。ここでは姿勢を保つだけ
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated or truncated:
        break
print(info["rotation"])  # 累積回転角（rad）
```

初めて使うときは、ghand がシーンを `~/.cache/ghand/mujoco/` に書き出すので、数秒かかります。

方策を評価するスクリプトは [eval/](../eval/README.md) にあります。

## 課題の設定

| 項目 | 値 |
| --- | --- |
| 制御周期 | 20 Hz【仮】。物理の時間刻みは 2 ms |
| 制限時間 | 60 秒（1200 ステップ）。R3.4 |
| 回転軸 | 手のひらの法線（鉛直。ワールド座標の +z）。上から見て反時計回りを正とする。R2.2 |
| 落下 | 物体が床（手のひらの約 13 cm 下）に触れたら落下とし、その時点で試行を終える。物理の時間刻みごとに調べる。R3.4 |
| 試行の始め | 指を伸ばした姿勢（関節角がすべて 0）で、物体を手のひらの中央に置き、0.5 秒待ってから始める。物体の向き（鉛直な軸まわり）と位置（前後左右に ±5 mm）は、ランダムに決める。R2.4 |

物理のパラメータは、ghand の既定のプロファイル（`DEFAULT_MUJOCO_PHYSICS_PROFILE`）のままです。ただし、アクチュエータの力の上限だけは、次の「ハンドの上限」に合わせています。

## ハンドの上限

シミュレーション、貸与機、基準機には、同じ電流と速度の上限をかけます（ルールブック R2.5）。実機では、16個のサーボ（XC330-T288-T）に次の値を設定します。値は【仮】です（[task.py](task.py)）。

| サーボの設定 | 値 | 意味 | sim での再現 |
| --- | --- | --- | --- |
| Operating Mode | 5 | 電流制御付き位置制御。電流の上限が効く | 関節ごとの位置制御 |
| Current Limit | 200 mA | 電流の上限 | トルクの上限 0.23 N·m（停動トルク 1.00 N·m / 停動電流 0.88 A で換算） |
| Profile Velocity | 120 | 関節の速さの上限（約 2.9 rad/s） | 目標角を、速さと加速度の上限のある台形の速度プロファイルで追う |
| Profile Acceleration | 80 | 関節の加速度の上限（約 30 rad/s²） | 同上 |

方策が目標角を急に変えても、関節は速さ 2.9 rad/s、加速度 30 rad/s² を超えずに目標角へ向かいます。物体を押したときなどに関節がトルクの上限に達すると、目標角に届かないことがあります。実機での設定の確かめ方は、[hardware/](../hardware/README.md) にあります。

## 観測・行動・報酬

関節は、ghand の関節名（`sim.JOINT_NAMES`）の順に並べます。実機で ghand の `Hand.set_joint_positions()` に渡す関節名と同じで、角度の向きも同じです（指を曲げる向きが負）。

| 項目 | 内容 |
| --- | --- |
| 観測 `joint_pos` | 関節角（rad、16個） |
| 観測 `joint_target` | 前のステップで出した目標角（rad、16個）。可動範囲に切り詰めた後の値。試行の始めは、始めの姿勢 |
| 行動 | 16関節の目標角（rad）。可動範囲（`env.action_space`）の外の値は、範囲に切り詰める |
| 報酬 | そのステップで、物体が回転軸まわりに回った角度（rad）。逆向きに回ると負になる。1回の試行の報酬の合計が、累積回転角になる |
| `terminated` | 物体が落下した（床に触れた） |
| `truncated` | 制限時間が来た |

評価のときに方策が受け取れる観測は、この2つ（`joint_pos` と `joint_target`）だけです【仮】（ルールブック R3.2）。

`info` には、次の値が入ります。

| キー | 内容 |
| --- | --- |
| `rotation` | 試行を始めてからの累積回転角（rad） |
| `dropped` | 物体が落下したか |
| `object` | 物体の名前 |
| `object_pos` | 物体の位置（m、ワールド座標） |
| `object_quat` | 物体の姿勢（クォータニオン。w, x, y, z の順） |

観測に含まれない情報（物体の位置や姿勢など）を、学習に使うことはできます。評価のときに方策に渡すことはできません（ルールブック R3.3【案】、R6.6）。物体の状態は、`info` のほかに `env.data` からも読めます。物体の body と freejoint の名前は `object` で、たとえば `env.data.joint("object").qvel` が物体の速度です。

### 回転角の数え方

ステップごとに、物体の姿勢の変化（ワールド座標）を回転ベクトルにし、回転軸に射影した角度を足していきます。計算は `sim.rotation_about_axis` です。

## 物体を選ぶ

`InHandRotationEnv(objects=[...])` に、`objects/` の物体の名前か、物体のファイルのパスを並べると、使う物体を選べます。`env.reset(options={"object": "cube"})` で、試行ごとに物体を指定することもできます（指定しないと、ランダムに選びます）。物体のファイルの書き方は [objects/](../objects/README.md) を見てください。

## 学習するときに

- 多くの強化学習のライブラリは、行動の範囲が [-1, 1] だと扱いやすくなります。`gymnasium.wrappers.RescaleAction(env, -1.0, 1.0)` で変換できます。
- 観測を1つの配列にするには、`gymnasium.wrappers.FlattenObservation` が使えます。
- 1つの環境は、CPU 1コアで1秒あたり約280ステップ進みます（Apple M シリーズで計測）。並列に動かすには、`gymnasium.vector.AsyncVectorEnv` を使ってください。

強化学習のベースライン（PPO）は [baseline/](../baseline/README.md) にあります。学習用の環境の作り方（行動を目標角の変化にする、報酬を変える、価値関数に特権情報を入れる）の見本にもなります。

## 描画

`InHandRotationEnv(render_mode="rgb_array")` で作ると、`env.render()` で画像（640×480）が得られます。画面のない Linux のサーバーでは、環境変数 `MUJOCO_GL=egl` を設定してください。

## ハンドのモデルを書き出す

ハンドの MJCF と ghand のシーンだけを見たい場合は、次のコマンドで書き出せます。`build/mujoco/` に、ハンドの MJCF（`ghand_right_hand.xml`）とシーンの XML が書き出されます。詳しくは [ghand の MuJoCo のドキュメント](https://github.com/algomatic-dynamics/ghand/blob/main/docs/en/simulation/mujoco.md)を見てください。

```bash
uv run ghand export mujoco --out build/mujoco --validate
```

## ファイル

| ファイル | 内容 |
| --- | --- |
| [env.py](env.py) | 環境（`InHandRotationEnv`） |
| [task.py](task.py) | 課題の設定（制御周期、制限時間、回転軸、試行の始めの状態など） |
