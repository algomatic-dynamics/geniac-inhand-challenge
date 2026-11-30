"""予選の課題の設定。

評価に関わる値を、ここにまとめる。ルールブックで【未定】の項目には仮の値を入れ、【仮】と書いた。
決まったら、ルールブック（rules/）と合わせて差し替える。
落下（物体が床に触れたら試行を終える）の判定は、env.py にある。
"""

import math

# 制御周期（Hz）。方策は 1/CONTROL_HZ 秒ごとに、16関節の目標角を出す。【仮】R3.2
CONTROL_HZ = 20

# 1回の試行の制限時間（秒）。R3.4
EPISODE_SECONDS = 60.0

# 回転軸（ワールド座標）。手のひらの法線（鉛直）で、上向き。上から見て反時計回りを正とする。R2.2
ROTATION_AXIS = (0.0, 0.0, 1.0)

# 試行の始め（R2.4）。関節角をすべて 0（指を伸ばした姿勢。ghand の GHAND_HAND_JOINTS の順）にし、
# 物体を手のひらの中央に、鉛直な軸まわりの向きと水平の位置をランダムにずらして、手のひらから
# SPAWN_GAP_M 浮かせて置く。SETTLE_SECONDS 秒後に試行を始める。
INITIAL_JOINT_POS = (0.0,) * 16
SPAWN_YAW_RANGE_RAD = (-math.pi, math.pi)
SPAWN_XY_JITTER_M = 0.005
SPAWN_GAP_M = 0.002
SETTLE_SECONDS = 0.5

# ハンドの上限（R2.5）。実機では、16個のサーボ（XC330-T288-T）にこの値を設定する。
# sim は、同じ電流の上限と速度のプロファイルを再現する。値は ghand の既定をもとにした。【仮】
OPERATING_MODE = 5  # Operating Mode(11)。電流制御付き位置制御（Current-based Position Control）
CURRENT_LIMIT_MA = 200  # Current Limit(38)。電流の上限（mA）。トルクにして約 0.23 N·m
PROFILE_VELOCITY = 120  # Profile Velocity(112)。速さの上限。単位 0.229 rev/min で、約 2.9 rad/s
PROFILE_ACCELERATION = 80  # Profile Acceleration(108)。加速度の上限。単位 214.577 rev/min² で、約 30 rad/s²

# ローカル評価で、公開物体1つあたりに行う試行の回数。【仮】R3.5
EVAL_TRIALS_PER_OBJECT = 10
