# 実機の動作確認

決勝に進んだチームは、LEAP Hand V1 Kaizen を受け取ったら、受け取った日の翌日までに、この手順で動作を確認し、結果を事務局に報告してください（ルールブック R4.2）。

ここに書いていない操作や詳しい設定は、[ghand のハードウェアのセットアップ](https://github.com/algomatic-dynamics/ghand/blob/main/docs/en/getting-started/hardware-setup.md)を参照してください。

## 1. つなぐ前に

- 指、ケーブル、工具をハンドの可動部から離しておく
- 電源と USB をすぐに抜ける状態にしておく
- 指先が、指先セットのうち使うものになっているか確認する

## 2. シリアルポートを確認する

| OS | ポート名の例 |
| --- | --- |
| Linux | `/dev/ttyUSB0`、または `/dev/serial/by-id/...` |
| macOS | `/dev/cu.usbserial-...` |

Linux（Ubuntu）では、USB のレイテンシタイマとポートの権限を設定します。

```bash
echo 1 | sudo tee /sys/bus/usb-serial/devices/ttyUSB0/latency_timer
sudo chmod 666 /dev/ttyUSB0
```

この設定は、USB を挿し直すと元に戻ります。

## 3. `ghand doctor` を実行する

ハンドの電源を入れ、USB をつないだ状態で実行します。このコマンドはハンドを動かしません。

```bash
uv run ghand doctor
```

次の項目を確認し、すべて `OK` なら `All checks passed.` と表示されます。

- シリアルアダプタ、ポートの権限、USB のレイテンシタイマ
- 16 個のモータがすべて応答するか
- ファームウェアのバージョン、Homing Offset
- 電源電圧（12 V ±10%）、温度、ハードウェアエラー

## 4. 結果を報告する

`ghand doctor` の出力をそのまま、事務局（geniac-hand@algomatic-dynamics.com）に送ってください。`FAIL` がある場合は、ハンドを動かさずに事務局の指示を待ってください。自分で修理してはいけません（ルールブック R4.4）。

## ハンドの上限

貸与機と基準機のサーボには、事務局が電流と速度の上限を設定しています（ルールブック R2.5）。値はシミュレーションと同じで、[sim/](../sim/README.md) の「ハンドの上限」にあります。上限を変えてはいけません。

### 設定を確かめる

```bash
uv run hardware/limits.py check
```

16個のサーボの設定を読み出し、上限と違う設定があれば表示します。ハンドは動かしません。最終審査では、事務局が各チームの計測の前後に、このコマンドで基準機の設定を確かめます（ルールブック R5.2）。

Profile Velocity と Profile Acceleration は、電源を切ると 0 に戻り、ghand で接続したときに書き込まれます。電源を入れた直後に確かめると、この2つは違うと表示されます。

### ghand でハンドを動かすとき

電流の上限が効くように、電流制御付き位置制御で接続してください。

```python
from ghand import Hand

with Hand.connect(control_mode="current_position") as hand:
    ...
```

- `control_mode` を省略すると（既定は `"position"`）、ghand がサーボを位置制御モードに書き換え、電流の上限が効かなくなります。上限を変えたことになるので、必ず `"current_position"` を指定してください。
- `profile_velocity` と `profile_acceleration` は、既定の値（上限と同じ）のまま使ってください。
- `default_current_limit_ma` を指定するときは、200 以下にしてください。サーボの電流の上限より大きい値は書き込めず、エラーになります。
- ghand は、目標角の変化の速さをソフトでも制限します（`target_velocity_limit`、既定 2 rad/s）。シミュレーションと同じ速さで動かすには、サーボの上限（約 2.9 rad/s）以上にしてください。

### 設定を書き込み直す

設定が上限と違っていたら、次のコマンドで書き込み直せます。書き込む前にトルクを切るので、指が重さで下がります。

```bash
uv run hardware/limits.py apply
```

## 指先セット

**【未定】** 指先セットの種類と交換のしかたは、キックオフで公開します。
