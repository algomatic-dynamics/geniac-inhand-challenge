"""ハンドの上限（ルールブック R2.5）を、サーボの設定から確かめる。上限の設定を書き込むこともできる。

    uv run hardware/limits.py check   # 16個のサーボの設定を読み出し、上限と同じか確かめる
    uv run hardware/limits.py apply   # 上限の設定を書き込む（書き込む前にトルクを切る）

シリアルポートは、USB シリアルアダプタが1つだけなら自動で選ぶ。複数あるときは --port で指定する。
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from typing import Protocol

from ghand.hand import GHAND_HAND_JOINTS, GHAND_RIGHT_MOTOR_IDS
from ghand.hardware import (
    DEFAULT_BAUDRATE,
    DynamixelBus,
    DynamixelBusError,
    SerialPortError,
    resolve_serial_port,
)

from sim import task


class Bus(Protocol):
    def read1(self, dxl_id: int, address: int) -> int: ...
    def read2(self, dxl_id: int, address: int) -> int: ...
    def read4(self, dxl_id: int, address: int) -> int: ...
    def write1(self, dxl_id: int, address: int, value: int) -> None: ...
    def write2(self, dxl_id: int, address: int, value: int) -> None: ...
    def write4(self, dxl_id: int, address: int, value: int) -> None: ...
    def set_torque_enabled(self, dxl_id: int, enabled: bool) -> None: ...


@dataclass(frozen=True)
class Setting:
    """サーボ（XC330-T288-T）のコントロールテーブルの1項目と、その正しい値。"""

    name: str
    address: int
    size: int  # バイト数
    value: int
    mask: int = -1  # 確かめるビット

    def matches(self, raw: int) -> bool:
        return (raw & self.mask) == (self.value & self.mask)


SETTINGS = (
    # 電流の上限が効くモード
    Setting("Operating Mode", 11, 1, task.OPERATING_MODE),
    # Profile Velocity と Profile Acceleration を、時間ではなく速さと加速度で解釈する（bit 2 が 0）
    Setting("Drive Mode", 10, 1, 0, mask=0b100),
    Setting("Current Limit", 38, 2, task.CURRENT_LIMIT_MA),
    # 過負荷、電気的な衝撃、過熱で止まる（サーボの既定）
    Setting("Shutdown", 63, 1, 0b110100),
    # RAM の項目。電源を切ると 0 に戻り、ghand で接続すると ghand の既定の値が書き込まれる
    Setting("Profile Acceleration", 108, 4, task.PROFILE_ACCELERATION),
    Setting("Profile Velocity", 112, 4, task.PROFILE_VELOCITY),
)
MOTORS = tuple(zip(GHAND_HAND_JOINTS, GHAND_RIGHT_MOTOR_IDS, strict=True))


def read(bus: Bus, dxl_id: int, setting: Setting) -> int:
    reader = {1: bus.read1, 2: bus.read2, 4: bus.read4}[setting.size]
    return reader(dxl_id, setting.address)


def check(bus: Bus) -> list[str]:
    """上限と違う設定を、1項目1行で返す。"""

    problems = []
    for joint, dxl_id in MOTORS:
        for setting in SETTINGS:
            raw = read(bus, dxl_id, setting)
            if not setting.matches(raw):
                problems.append(
                    f"{joint}（ID {dxl_id}）{setting.name}: {raw}（正しくは {setting.value}）"
                )
    return problems


def apply(bus: Bus) -> None:
    """トルクを切って、上限の設定を書き込む。"""

    for _, dxl_id in MOTORS:
        bus.set_torque_enabled(dxl_id, False)
        for setting in SETTINGS:
            raw = read(bus, dxl_id, setting)
            value = (raw & ~setting.mask) | (setting.value & setting.mask)
            writer = {1: bus.write1, 2: bus.write2, 4: bus.write4}[setting.size]
            writer(dxl_id, setting.address, value)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ハンドの上限（ルールブック R2.5）を、サーボの設定から確かめます。"
    )
    parser.add_argument(
        "command",
        choices=("check", "apply"),
        help="check：設定を確かめる。apply：上限の設定を書き込む（トルクを切る）",
    )
    parser.add_argument("--port", help="シリアルポート。省略すると自動で選ぶ")
    args = parser.parse_args()

    try:
        port = resolve_serial_port(args.port)
        with DynamixelBus(port=port, baudrate=DEFAULT_BAUDRATE) as bus:
            if args.command == "apply":
                apply(bus)
                print("上限の設定を書き込みました。トルクは切れています。")
            problems = check(bus)
    except (SerialPortError, DynamixelBusError) as exc:
        sys.exit(f"サーボと通信できません: {exc}")

    if problems:
        print("上限と違う設定があります。")
        for problem in problems:
            print(f"  {problem}")
        sys.exit(1)
    print(f"{len(MOTORS)} 個のサーボの設定は、すべて上限のとおりです。")


if __name__ == "__main__":
    main()
