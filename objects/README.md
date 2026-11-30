# 物体

公開物体のモデルです（ルールブック R2.3）。シミュレーション用の MuJoCo の MJCF と、実物を作るための 3D プリント用の STL があります。

| 物体 | 大きさ | 重さ | MJCF | STL |
| --- | --- | --- | --- | --- |
| 立方体 | 一辺 72 mm | 100 g | [cube.xml](cube.xml) | [stl/cube.stl](stl/cube.stl) |
| 円柱（底面を下にして置く） | 直径 60 mm、高さ 70 mm | 100 g | [cylinder.xml](cylinder.xml) | [stl/cylinder.stl](stl/cylinder.stl) |
| 直方体（いちばん広い面を下にして置く） | 80 × 50 × 40 mm | 80 g | [cuboid.xml](cuboid.xml) | [stl/cuboid.stl](stl/cuboid.stl) |

シミュレーションでは、どの物体も中身の詰まった一様な物体として計算し、摩擦係数は ghand の `cube_face_up` シーンの立方体と同じにしています。上面の白い印は見た目だけで、回転を見やすくするためのものです。

最終審査では、このうち事務局が事前に知らせる2つを、同じ寸法と重さの実物で使います。

## 実物を作る

STL の単位は mm です。中身を詰めて PLA（密度 1.24 g/cm³）で印刷すると、立方体は約 460 g、円柱は約 250 g、直方体は約 200 g になり、どれも重すぎます。充填率を下げて、表の重さに合わせてください。

- 壁を 0.8 mm（ノズル 0.4 mm で2周）、上面と底面を 0.8 mm にしたときの充填率の目安は、立方体が 15%、円柱と直方体が 35% くらいです。スライサーや充填のパターンで重さが変わるので、印刷したら秤で重さを確かめ、充填率を調整してください。
- 重心が中心からずれないよう、充填のパターンは全体で一様なもの（ジャイロイドなど）にしてください。

## 物体を追加する

学習のために、自分で物体を追加できます。次の形の MJCF を書き、`InHandRotationEnv(objects=["cube", "path/to/my_object.xml"])` のように、ファイルのパスを渡してください。物体の名前は、ファイル名（拡張子を除く）になります。

```xml
<mujoco model="my_object">
  <worldbody>
    <body name="my_object">
      <geom type="box" size="0.03 0.02 0.02" mass="0.08" friction="1.4 0.04 0.002"/>
    </body>
  </worldbody>
</mujoco>
```

- `worldbody` には、body を1つだけ書きます。joint は書きません（環境が freejoint を付けます）。
- 重さは `mass` で指定してください。指定しないと、密度 1000 kg/m³ として計算されます。
- 物体は、ファイルに書いた向きのまま（傾けずに）手のひらに置きます。置く向きは、geom の向きで決めてください。
- ハンドや床とぶつかるように、環境が geom の衝突の設定（`contype`、`conaffinity`）を書き換えます。見た目だけの geom は、`contype="0" conaffinity="0"` にしてください。
- メッシュも使えます（`<asset><mesh file="meshes/my_object.stl"/></asset>`。パスは物体のファイルからの相対パス）。MuJoCo は、メッシュの凸包でぶつかりを計算します。くぼみのある形は、凸な部品に分けて、geom を複数書いてください。
