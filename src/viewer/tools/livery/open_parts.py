"""開く部品（ドア・ボンネット・トランクなど）の記録を、車の ZIP から作る（準備の段、2026-12-07）。

ページで開けて見るための、データの段。ページの段（ボタン・回す・模様・支柱）は別に作る。

読む物（車の ZIP の中、読むだけ）：
- `Scene/animations/Mojo/MojoConfig.xml` の AutovistaEvent の名前（doorLF・doorRF・hood・trunk・後ろのドア・
  リトラクタブルのライト・屋根など）
- 車全体の骨格 `Scene/<車名>_skeleton.modelbin` の骨（名前・親・閉じた姿勢の行列。行ベクトルの形、位置は行 3）
- 動きの記録 `Scene/animations/Mojo/clip/carclips_<ID>.clipd` の、圧縮した骨の動きの塊（clip_pose_decode で展開）。
  塊のすぐ後に「数（u32）＋骨の名前の FNV-1a 64 の並び」があり、その順が塊の骨の順。
- ゲームのガレージ（Autovista）での開け方（記録の版 3）：車の ZIP の `<車名>.avpins`（操作の点。Template の
  `media/cars/_library/<名前>.avpins` に重ねる）、`media/Cinematics.zip` の演出（`<イベント>:open` と暗転の FadeA）、
  MojoConfig.xml の AutovistaEvent の `ToggleOnExplode`（全部開ける操作で一緒に開くか）。

決め方：
- 塊ごとに、閉じた姿勢の回転が単位（0.5° 未満）の骨を「主な骨」の候補にし、最初と最後の標本の回転の差が
  一番大きい骨（3° より大きく回る骨が無ければ、位置の差が一番大きい骨）を主な骨にする。最初の標本が閉じた姿勢と
  一致し（1° 未満・1 mm 未満）、最後の標本で 3° より大きく回るか 1 cm より大きく動く塊を「開ける」動き、その逆を
  「閉める」動きとする（記録するのは開ける動きだけ）。
- イベントの名前と主な骨の名前を「bone＋名前」（大文字・小文字を区別しない）で結ぶ。
- 主な骨（閉じた姿勢の回転が単位）の開いた姿勢は、骨格の行列の回転を塊の回転で置き換え、位置は骨格の位置に塊の
  位置を足す（塊の位置は骨格からの差。回して開く動きでは 0。ボンネットを外して隠す車・屋根をしまう車では位置だけが
  動く：240Z のボンネットは下へ 5.9 m、ベントレーの屋根は骨格の原点へ）。
  この読み方は 6 台の確かめ（ドアの外への開き・左右の鏡）で裏付けた（confirmed）。
- 閉じた姿勢の回転が単位でない骨（支柱・ダンパー・ワイパー）は、塊の回転を「骨格の姿勢からの差」として
  掛けると推定しているが、掛ける順は確かめていない。記録はするが confirmed を False にし、世界の動きは
  「骨の中で差を先に掛ける」仮の読み方（assumed）で書く。
  ただし、塊が動かさない子の骨（部品を載せる骨）を持ち、この仮の読み方で世界の回転の軸が、どの標本でも主な骨の
  軸と平行（同じ面の中で回るリンク）になる骨は、確かめた物として扱う（confirmed、`confirmed_by: parallel_axis`。
  記録の版 6）。逆の順では軸が直角へずれ、ふたの動きとしてあり得ないため（1397 Agera のエンジンの覆いを載せる
  trunkSlaveBase は、仮の読み方で横の軸の回りに 83.5°、逆の順では縦の軸の回りに回る）。子を持たない支柱・ヒンジ・
  Aim の骨は、軸が平行でも今までどおり確かめていない物とする。
- 骨の世界の動き（閉じた → 開いた）は、骨の位置（蝶番）の回りの回転になる。その骨の子孫の骨（ミラーなど）も
  同じ動きで動く（bone_part）。塊が動かす主な骨でない骨（リンクの骨）の子孫も、その部品に入れ、部品の
  `bone_follow`（子孫の骨 → 値を使う動く骨）で、どの骨の値で動かすかを書く（記録の版 6。Agera のふた・ガラス・
  紋章・テールランプは trunkSlaveBase の子孫 boneTrunkSpindle・boneTrunkFollow に載り、boneTrunk の子孫ではない）。
- 支柱・ダンパー・ヒンジの骨（閉じた姿勢が回っている骨）は、仮の読み方の世界の動きで、骨格のほかの骨（支柱のもう一端の
  付け先）をどの標本でも指し続けるなら確かめた物にする（記録の版 8、`confirmed_by: aim`・`aim_target`）。ゲームの支柱は
  両端を向き合わせる作りで、塊にはその結果が入っている。3960 Vivio のハッチの支柱は仮の読み方で差 0.00°、逆の順では
  16〜46° ずれる。決め方は `_aim_targets`。
- 2 つの部品の塊が、骨格の親子の連なりの別々の骨を動かす骨（3616 のトランクのふたの子孫のウイング）は、記録の
  `bone_stack` に内側の部品から外側の部品の順で書く（記録の版 8）。ページは動きを重ねる。決め方は `_bone_stacks`。
- ここまでで確かめられない骨（4 節リンクの腕・ヒンジ・ウイングの腕など）は、腕の両端の付け先から確かめるか解く
  （記録の版 13、`confirmed_by: linkage`・`link_kind`）。塊の値のままで遠い端がほかの部品と 1 cm 以内で一緒に動けば塊の値を
  使い（clip_joint）、そうでなければ付け先（骨の軸の先の骨・腕の通る骨の位置・遠い端が触れる面・塊の値で 3 cm 以内に保たれる
  継ぎ目・膝）へ蝶番の軸の回りで向け、開け途中のどの標本でも遠い端が付け先から 1 cm 以内の物だけを使う。決め方は `_solve_linkages`。

座標：car は車全体の骨格の座標（X 右・Y 上・Z 前、m）。glb は Viewer の GLB の頂点の座標（X を反転）。
四元数は (x, y, z, w)、列ベクトルに掛ける向き（ページの Three.js の Quaternion と同じ）。glb の四元数は
car の (x, −y, −z, w)。
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import struct
import tempfile
import threading
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from .clip_pose_decode import CLIP_TAG, TRACK_TYPE_TRANSFORM, ClipDecodeError, clip_poses, fnv1a_64

FORMAT = "lo4fh6.open-parts.v1"
# 記録の作り方の版。変えたら上げる（名前の版が違う記録は remove_obsolete が消す）
# 2（2026-12-08）：閉じた姿勢が回っている骨でも、塊の回転が単位のまま（位置だけ動く）なら主な骨にする（2616 のウイング）。
#   部品にゲームの開ける演出の種類（open_action：plain・fade・none、.avpins の Cinematic）を足した。
# 3（2026-12-08）：ゲームのガレージでの開け方を、テンプレートを重ねた .avpins の点と Cinematics.zip の演出の中身で決める
#   （open_action の決め方を直した）。部品に explode・use・fade_hide・hidden_when_open・open_pins・fade_timing、記録に
#   explode_events を足した。
#   置き場の名前の識別に、共通の置き場（Cinematics.zip・_library の .avpins）を入れた。
# 4（2026-12-08）：画面の操作を隠す演出の点（ShouldHideUI="1"）を開け方に数えない、とした（誤り）。
# 5（2026-12-08）：4 を戻した。ShouldHideUI="1" の点も個別に選べば使われる（1477 のトランクは暗転して上に開く。利用者の確かめ）。
#   点の hide_ui は説明のためだけに残す。
# 6（2026-12-08）：主な骨でない動く骨（リンクの骨）の子孫も部品に入れ（bone_part・部品の bone_follow）、世界の回転の軸が
#   主な骨と平行なリンクの骨を確かめた物にした（1397 Agera のトランクの外側のふたが動かなかった）。
# 7（2026-12-08）：(1) リンクの骨の向きを、載せた部品（原本の ModelBin の頂点）が閉じた姿より下へ沈まないかで確かめる
#   （1397 Agera のふたは塊の値どおりだと車体へめり込む。逆の向きで沈まないときだけ逆の向きにする。どちらでも沈むなら
#   確かめていない物）。(2) イベントの名前を、主な骨でない骨の名前でも引く。(3) 閉じた姿勢が回っている骨でも、反対側の
#   部品（右のドア等）の動きの鏡写しと一致すれば確かめた物にする（1397 の左のドアが clip1 のまま動かなかった）。
# 8（2026-12-09）：確かめていない骨（支柱・ダンパー・ヒンジ）でも、仮の読み方の世界の動きで骨格のほかの骨（支柱のもう一端の
#   付け先）をどの標本でも指し続ける骨は確かめた物にする（confirmed_by: aim、aim_target）。ページは開けている間も隠さずに
#   動かす（ゲームでは開けると支柱が伸びて見える）。
# 9（2026-12-09）：利用者がゲームで確かめた結果から、開け方の決まりを 2 つ足した。(1) 印の出る点の付け先（Visibility の
#   Locator）が車の Locators.xml に無ければ、その点は使わない（3289 Aventador SVJ のトランクはゲームで開ける操作が無い）。
#   (2) 開ける点が全部暗転の部品は、全部開けるに入れない（2792 GT40 Mk II のボンネット）。
# 10（2026-12-09）：確かめていない骨のうち、(1) 塊の回転と閉じた姿勢の回転が交換できる骨（order_free。2290 918 Spyder の
#   ウイングの板が開けると消えた）と、(2) 主な面を載せ、今の読み方で沈まない骨（surface。Jesko のドア・Hummer EV の
#   テールゲートなど）を確かめた物にする。点の条件（PreConditions・PostConditions）の部品の排他を exclusive に書く。
# 11（2026-12-09）：要る部品を開けると閉じる物を closed_by_open に分けた（要る部品の塊と同じ骨を動かす物だけ）。前の条件
#   （requires_closed）は開けられるかどうかにだけ使う（2290 918 Spyder の屋根は右のドアを開けても戻らない。利用者の確かめ）。
# 12（2026-12-09）：部品にゲームの「全部閉める」で閉じるか（implode）を足した。ページの「全部閉める」はこの部品だけを閉じる
#   （918 の暗転して外した屋根は閉じない。利用者の確かめ）。ひっくり返す・入れ替え・6 方向の保存の内部の閉じ方は全部を閉じる。
# 13（2026-12-10）：確かめられない骨（4 節リンクの腕・ヒンジ・ウイングの腕・付け先の動きが塊の値と合わない支柱）を、両端の
#   付け先（骨の軸の先の骨・腕が通る骨の位置・腕の遠い端が触れる部品の面・膝）から解き、開け途中のどの標本でも長さが 1 cm より
#   変わらない物を確かめた物にする（confirmed_by: linkage、_solve_linkages）。確かめられない物は今までどおり開けている間は隠す。
# 14（2026-12-10）：ゲームの「全部閉める」の範囲を「全部開ける」で開く部品（explode）と同じにした（2792 GT40 Mk II の暗転の
#   ボンネットは、全部開けるにも全部閉めるにも入らず、どちらを押しても状態が変わらない。利用者の確かめ）。
# 15（2026-12-10）：利用者の #242 の確かめから。(1) 左右の片側だけ解けた骨は、双子の動きを X の鏡に写して使う（mirror）。
#   (2) 解けない骨でも、塊の値のままで継ぎ目が 5 cm 以内に保たれる物は塊の値を使う（clip_near）。(3) 同じ骨を 2 つの塊が動かす
#   骨も重ねる動き（bone_stack）にする（3617 SL63 でトランクを開けるとウイングが付いて来ず消えて見えた）。
# 16（2026-12-11）：位置の曲線（curve_move_glb）を、開け途中のどこかで位置が動く骨にも書く（前は開ききった姿で動く骨だけ）。
#   3617 SL63 のトランクのふたは開け途中に蝶番ごと持ち上がって最後に戻るので、ふたの持ち上がりがページに渡らず、ガス支柱が
#   開け始めにふたの上へ突き出た。突き抜けの機械の確かめ（pierce_m）は、車体の面をまたぐ頂点だけを数える（車の外へ出た
#   支柱の端を数えていた）。開口の升は、この塊が動かす骨の面すべて（NIS Pao の上下に分かれたテールゲート）。
# 17（2026-12-11）：利用者の #242 の 5 回目の確かめから。鏡写しの写し（mirror_copies）：(1) 左右の双子の骨で片側だけ
#   開け途中に車体から離れる物は、離れる側を開けている間は隠し、反対側のメッシュの鏡写しを見せる（3523 Supra GR の右の
#   蝶番）。
#   台と縦の腕（pedestal）：開けると台から離れる 2 本続きの腕は閉じた姿の向きで、台は腕の先に付けて動かす（2242 のウイング）。
#   両方向の排他（blocked_both_ways）：閉じている必要がある部品と動く範囲が重なる物は、その部品が開いている間は閉めることも
#   できない（3823 MX-5 RF・3087 650S Spider の屋根とトランク）。
# 18（2026-12-11）：片側にしか無い支柱に鏡写しを足す決まり（版 17 の (2)）を取り下げた。3891 Revuelto のボンネットの支柱は
#   ゲームでも実車でも左だけ（利用者の確かめ）。片側にしか情報が無い物は片側だけ描く。
#   重ねる動き（bone_stack）：互いに排他の部品が同じ骨を動かすときは両方の層を残す（2242 のウイングの腕は骨の部品が
#   トランクで、ウイングを開けても腕が動かなかった。本物の窓の確かめ）。
OPEN_PARTS_REVISION = 18
STORE_DIR = "open-parts"
FILE_RE = re.compile(r"^open-parts-r(\d+)-")
_RECORD_NAME_RE = re.compile(r"^open-parts-r\d+-(.+)-[0-9a-f]{16}\.json$")
MAX_RECORD_BYTES = 4 * 1024 * 1024
_TAG = struct.pack("<I", CLIP_TAG)
_CLIP_RE = re.compile(r"(?:^|/)carclips_(\d+)\.clipd$", re.IGNORECASE)
_SKELETON_RE = re.compile(r"^scene/([^/]+)_skeleton\.modelbin$", re.IGNORECASE)
_MOJO_RE = re.compile(r"(?:^|/)mojoconfig\.xml$", re.IGNORECASE)
_AVPINS_RE = re.compile(r"\.avpins$", re.IGNORECASE)
# 車の付け先（操作の点の印を置く所）の一覧。点の Visibility の Locator は、この中の名前を指す（記録の版 9）
_LOCATORS_RE = re.compile(r"(?:^|/)locators\.xml$", re.IGNORECASE)
_LOCATOR_NAME_RE = re.compile(r"<Name\s+value\s*=\s*\"([^\"]+)\"", re.IGNORECASE)
# ゲームの共通の置き場（media の下、読むだけ）：演出の定義と、操作の点のテンプレート
CINEMATICS_ARCHIVE = "Cinematics.zip"
TEMPLATE_DIR = "_library"
_EVENT_RE = re.compile(r"<AutovistaEvent\b[^>]*?\bName\s*=\s*\"([^\"]+)\"", re.IGNORECASE)
IDENTITY_DEGREES = 0.5
CLOSED_DEGREES = 1.0
OPEN_DEGREES = 3.0
# 位置の動き（m）：閉じた姿勢とみなす差・動いたとみなす差
CLOSED_METERS = 0.001
OPEN_METERS = 0.01
# 開ききった後に見えないとみなす、位置だけの動きの距離（m。車の大きさより遠い）
HIDDEN_METERS = 2.0
# 特別なドアの見分け（主な骨の世界の回転の軸と、車の軸の向きの余弦）
AXIS_COSINE = 0.9
# リンクの骨の確かめ：世界の回転の軸と主な骨の軸の向きの余弦（どの標本でも、この値以上なら平行とみなす）
LINK_AXIS_COSINE = 0.995
# リンクの骨に載せた部品が、閉じた姿の一番低い点より下へ沈んでよい量（m）。これより沈む向きは車体へめり込むとみなす
LINK_SINK_METERS = 0.05
# 鏡写しの確かめ：反対側の部品の確かめた骨のうち、骨の位置を X の鏡に写して近い物（m 以内）と、開いた動きの回転の差（°）・
# 骨の位置の動きの差（m）を比べる。左右の作りの小さな違い（1397 の左右のドアは 90.8° と 91.1°）を許す
MIRROR_PIVOT_METERS = 0.15
MIRROR_DEGREES = 4.0
MIRROR_MOVE_METERS = 0.03
_MIRROR_EVENT = (("LF", "RF"), ("LR", "RR"), ("LM", "RM"), ("L", "R"))
# 支柱の確かめ（記録の版 8）：仮の読み方で骨が相手の骨を指し続けるか。調べる標本の数（およそ）・許す向きの差（°）・
# 自分の回転が要る量（°。親の動きだけで向きが合う相手は数えない）・相手までの距離の上限（m）・一緒に固く動くとみなす差（m）
AIM_SAMPLES = 10
# 掛ける順によらない骨の確かめ：2 つの掛け方の回転の差（°）がどの標本でもこれ未満（記録の版 10）
ORDER_FREE_DEGREES = 0.5
# 主な面を載せる骨の確かめ（記録の版 10）：支柱・ヒンジ・ベルトなどの名前でない（主な面の）メッシュの頂点がこれ以上ある骨（小さなランプの面も入れる）
SURFACE_MIN_POINTS = 1
# 骨の名前は見ない（MX5 の屋根の板は armPivot、911 Turbo S のウイングは boneWingHinge01 に載る）。trut は名前の綴りの誤り
# （LAM_Countach_88 の doorRFRtrutLower）
_STRUT_NAME_RE = re.compile(r"strut|trut|piston|hinge|damp|shock|rod|arm|link|spring|gas|cyl|aim|lookat|target|cord|string|strap|"
                            r"buckle|clamp|latch|lever|stand|prop|bracket|hose|bolt|cable|chain|joint|support|pivot",
                            re.IGNORECASE)
AIM_DEGREES = 2.0
# 両端の付け先から解く骨（記録の版 13、_solve_linkages）：腕の長さの変化の上限（m。遠い端が付け先から 1 cm 以内）・閉じた姿勢で
# 触れているとみなす距離（m）・骨の軸の先とみなす向きの差（°）・膝の付け先が腕の面から離れてよい距離（m）・腕の短さの下限（m）・
# 骨の回る軸とこの余弦以上で並ぶ向きの相手は向きを決めないので使わない
LINK_LENGTH_METERS = 0.01
LINK_CONTACT_METERS = 0.01
LINK_AXIS_DEGREES = 2.0
LINK_PLANE_METERS = 0.01
LINK_MIN_REACH = 0.02
LINK_AXIS_COSINE_LIMIT = 0.7
# 蝶番の軸の向きの幅がこれ以下の細い支柱は、向きを自由に回してよい（幅の広い腕は軸の回りだけで回す）
LINK_NARROW_METERS = 0.05
# 付け先が親に対して動くとみなす距離（m）
LINK_MOVE_METERS = 0.01
# 塊の値のままの継ぎ目の確かめ：同じ点を親と一緒に固く動かしたときに、これより離れる（塊の回転が効いている）
LINK_EFFECT_METERS = 0.02
# 塊の値で継ぎ目がこの距離以内に保たれる所を、解くときの付け先の候補にする（m）
LINK_NEAR_METERS = 0.03
# 継ぎ目の点を最小二乗で求めるときに、頂点へ寄せる強さ（重みの平方根）
LINK_PIN_PULL = 0.05
# 解いた向きと塊の値（今の読み方）の向きの差の上限（°）。大きく違う解き方は付け先の取り違えとみなして使わない
LINK_CLIP_DEGREES = 30.0
# 塊の値のままで使ってよい継ぎ目の差の上限（m。解けない骨の最後の確かめ、記録の版 15）
LINK_CLIP_NEAR_METERS = 0.05
# ふたを突き抜ける支柱の確かめ：外の面より外へ出てよい量（m）と、面の高さを比べる升の大きさ（m）（記録の版 15）
LINK_PIERCE_METERS = 0.02
LINK_PIERCE_CELL = 0.02
# 鏡写しの写し（記録の版 17）：写しの骨の名前の後ろ・左右の側とみなす X の距離（m）・車体に付いたままとみなす距離（m）・
# 車体の面を探す範囲（m）・1 本の骨の頂点の数の上限
MIRROR_COPY_SUFFIX = "~mirror"
# 台と縦の腕（記録の版 17）：閉じた姿で腕の先が台に触れているとみなす距離（m）・開けると離れているとみなす距離（m）
PEDESTAL_TOUCH_METERS = 0.02
PEDESTAL_APART_METERS = 0.03
# 両方向の排他（記録の版 17）：2 つの部品の動く範囲の箱が重なるとみなす、どの向きでも超える重なり（m）
SWEEP_OVERLAP_METERS = 0.05
MIRROR_SIDE_METERS = 0.1
MIRROR_CONTACT_METERS = 0.01
MIRROR_REACH_METERS = 0.4
MIRROR_SAMPLE_POINTS = 150
AIM_STRICT_DEGREES = 0.5
AIM_SAME_METERS = 0.03
AIM_TURN_DEGREES = 3.0
AIM_REACH_METERS = 1.5
AIM_RIGID_METERS = 0.002
# 骨の名前の表記の違いを除く（bone・root_・LOD の段・_a・数字・区切り）。イベントの名前も同じ形にして比べる（記録の版 7）
_NAME_NOISE_RE = re.compile(r"(^root_)|(bone)|(_?lods?\d*)|[\d_]+")
_NAME_A_RE = re.compile(r"_a(?=[_\d]|$)")
# 名前の違うイベント：active_aero はウイング（ゲームの操作の点の演出も wing と同じ openaero）
_EVENT_ALIASES = {"activeaero": {"wing", "winga", "activeaero", "aero"}}


def _plain_name(name: str) -> str:
    return _NAME_NOISE_RE.sub("", _NAME_A_RE.sub("", name.casefold()))


class OpenPartsError(ValueError):
    """記録を作れない（車の ZIP に要る物が無い・読めない）。"""


def _angle_degrees(rotation: np.ndarray) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, (float(np.trace(rotation)) - 1.0) / 2.0))))


def quat_to_row(q) -> np.ndarray:
    """四元数 (x, y, z, w) の回転を、行ベクトルの形（v' = v @ R、骨格の行列と同じ）の 3×3 にする。"""
    x, y, z, w = (float(v) for v in q)
    column = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    return column.T


def row_to_quat(rotation: np.ndarray) -> tuple[float, float, float, float]:
    """行ベクトルの形の回転を、列ベクトルに掛ける向きの四元数 (x, y, z, w)（w ≥ 0）にする。"""
    m = np.asarray(rotation, dtype=np.float64).T
    trace = m[0, 0] + m[1, 1] + m[2, 2]
    if trace > 0:
        s = math.sqrt(trace + 1.0) * 2
        q = ((m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s)
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = (0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s)
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = ((m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s)
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = ((m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s)
    length = math.sqrt(sum(v * v for v in q))
    q = tuple(v / length for v in q)
    return q if q[3] >= 0 else tuple(-v for v in q)  # type: ignore[return-value]


def _axis_angle(rotation: np.ndarray) -> tuple[list[float], float]:
    """行ベクトルの形の回転の、列ベクトルの向きでの軸（長さ 1）と角度（度）。"""
    q = row_to_quat(rotation)
    angle = 2.0 * math.degrees(math.atan2(math.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2), q[3]))
    norm = math.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
    axis = [q[0] / norm, q[1] / norm, q[2] / norm] if norm > 1e-12 else [0.0, 0.0, 0.0]
    return axis, angle


def _glb_quat(q) -> list[float]:
    """車の座標の四元数を、X を反転した GLB の座標の四元数にする。"""
    return [q[0], -q[1], -q[2], q[3]]


def _round(values, digits: int = 6) -> list[float]:
    return [round(float(v), digits) + 0.0 for v in values]


def _read_skeleton(raw: bytes):
    from .independent_chassis.modelbin_geometry_decoder import parse_bundle
    from .independent_chassis.source_skeleton_pose import read_bones
    skels = [blob for blob in parse_bundle(raw) if blob.tag == "Skel"]
    if len(skels) != 1:
        raise OpenPartsError("骨格の ModelBin に骨格の塊が 1 つでありません")
    return read_bones(raw, skels[0])


def find_clip_blobs(data: bytes, by_hash: dict[int, str]) -> list[dict]:
    """clipd の中の塊（位置・大きさ・型・骨の数）と、すぐ後の骨の名前の並び（見つからなければ None）。

    並びの中に車全体の骨格に無い骨がある塊もある（BMW_M2_23 の左のドアの 2 本目など）。全部が骨格にある並びを
    先に探し、無ければ 1 本以上が骨格にある並びを使い、骨格に無い骨は None にする。"""
    found = []
    for match in re.finditer(re.escape(_TAG), data):
        start = match.start() - 8
        if start < 0 or start + 32 > len(data):
            continue
        size = struct.unpack_from("<I", data, start)[0]
        track_type = data[match.start() + 7]
        tracks = struct.unpack_from("<I", data, match.start() + 8)[0]
        end = start + size
        if size < 32 or end > len(data) or not 1 <= tracks <= 4096:
            continue
        names = partial = None
        for at in range(end, min(end + 256, len(data) - 4)):
            if struct.unpack_from("<I", data, at)[0] != tracks or at + 4 + 8 * tracks > len(data):
                continue
            hashes = struct.unpack_from(f"<{tracks}Q", data, at + 4)
            if all(value in by_hash for value in hashes):
                names = [by_hash[value] for value in hashes]
                break
            if partial is None and any(value in by_hash for value in hashes):
                partial = [by_hash.get(value) for value in hashes]
        if names is None:
            names = partial
        found.append({"offset": start, "size": size, "track_type": track_type, "tracks": tracks, "bones": names})
    return found


def _world(locals_: list[np.ndarray], parents: list[int]) -> list[np.ndarray]:
    world: list[np.ndarray | None] = [None] * len(locals_)

    def get(index: int) -> np.ndarray:
        if world[index] is None:
            parent = parents[index]
            world[index] = locals_[index] if parent < 0 else locals_[index] @ get(parent)
        return world[index]  # type: ignore[return-value]

    for index in range(len(locals_)):
        get(index)
    return world  # type: ignore[return-value]


def _door_style(axis_car: list[float]) -> str:
    ax, ay, az = (abs(v) for v in axis_car)
    if ay >= AXIS_COSINE:
        return "conventional"
    if az >= AXIS_COSINE:
        return "gullwing"
    if ax >= AXIS_COSINE:
        return "scissor"
    return "dihedral"


def build_open_parts(archive_path: Path | str) -> dict:
    """車の ZIP（読むだけ）から開く部品の記録を作る。要る物が無ければ OpenPartsError。"""
    archive_path = Path(archive_path)
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        skeleton_name = next((name for name in names if _SKELETON_RE.match(name)), None)
        clip_name = next((name for name in names if _CLIP_RE.search(name)), None)
        mojo_name = next((name for name in names if _MOJO_RE.search(name)), None)
        if skeleton_name is None or clip_name is None:
            raise OpenPartsError("骨格か動きの記録（clipd）がありません")
        skeleton_raw = archive.read(skeleton_name)
        clip_data = archive.read(clip_name)
        mojo = archive.read(mojo_name).decode("utf-8", "replace") if mojo_name else ""
        avpins_name = next((name for name in names if _AVPINS_RE.search(name)), None)
        avpins = archive.read(avpins_name).decode("utf-8", "replace") if avpins_name else ""
        locators_name = next((name for name in names if _LOCATORS_RE.search(name)), None)
        locators = (car_locators(archive.read(locators_name).decode("utf-8", "replace"))
                    if locators_name else None)
    # ゲームのガレージでの開け方（操作の点・演出・全部開ける。2026-12-08）
    rules = game_open_actions(avpins, mojo, archive_path, locators)
    rules["state_owners"] = state_owners(rules)
    car_name = _SKELETON_RE.match(skeleton_name).group(1)
    car_id = int(_CLIP_RE.search(clip_name).group(1))
    events = list(dict.fromkeys(_EVENT_RE.findall(mojo)))
    bones = _read_skeleton(skeleton_raw)
    index_of = {bone.name: index for index, bone in enumerate(bones)}
    by_hash = {fnv1a_64(bone.name): bone.name for bone in bones}
    parents = [bone.parent for bone in bones]
    rest_local = [np.asarray(bone.local, dtype=np.float64) for bone in bones]
    rest_world = _world(rest_local, parents)
    children: dict[int, list[int]] = {}
    for index, parent in enumerate(parents):
        children.setdefault(parent, []).append(index)
    carried_cache: dict = {}

    def carried(names: set[str]) -> np.ndarray:
        return _carried_points(archive_path, names, carried_cache)

    def surface_count(names: set[str]) -> int:
        return _surface_vertex_count(archive_path, names, carried_cache)

    def rigid_meshes() -> list:
        _carried_points(archive_path, set(), carried_cache)
        return carried_cache["meshes"]
    stats = {"clips": 0, "transform_clips": 0, "named_clips": 0, "decoded": 0, "failed": 0, "opening": 0,
             "closing": 0, "other": 0, "unknown_bones": 0}
    errors: list[str] = []
    openings: list[dict] = []
    for number, blob in enumerate(find_clip_blobs(clip_data, by_hash)):
        stats["clips"] += 1
        if blob["track_type"] != TRACK_TYPE_TRANSFORM:
            continue
        stats["transform_clips"] += 1
        if blob["bones"] is None:
            continue
        stats["named_clips"] += 1
        try:
            poses = clip_poses(clip_data[blob["offset"]:blob["offset"] + blob["size"]])
        except ClipDecodeError as exc:
            stats["failed"] += 1
            errors.append(f"塊 {number}（{', '.join(str(name) for name in blob['bones'])}）：{exc}")
            continue
        stats["decoded"] += 1
        tracks = []
        for track, name in enumerate(blob["bones"]):
            if name is None:
                stats["unknown_bones"] += 1
                continue
            index = index_of[name]
            rest = rest_local[index][:3, :3]
            first = quat_to_row(poses.values[0][track][:4])
            last = quat_to_row(poses.values[-1][track][:4])
            first_t = np.asarray(poses.values[0][track][4:7], dtype=np.float64)
            last_t = np.asarray(poses.values[-1][track][4:7], dtype=np.float64)
            # 塊の回転は閉じた姿勢からの差（単位なら閉じた姿勢の向きのまま）。閉じた姿勢が回っている骨（2616 の
            # ウイングは 120°）でも、全部の標本で塊の回転が単位なら向きは変わらず、位置の差だけが動く。この骨は掛ける順に
            # よらないので、主な骨の候補にし、確かめた読み方として扱う（still）
            still = (_angle_degrees(rest) >= IDENTITY_DEGREES and all(
                _angle_degrees(quat_to_row(poses.values[sample][track][:4])) < IDENTITY_DEGREES
                for sample in range(poses.samples)))
            tracks.append({
                "track": track, "name": name, "index": index,
                "identity_rest": _angle_degrees(rest) < IDENTITY_DEGREES,
                "still": still,
                "first_vs_rest": _angle_degrees(first if still else rest.T @ first),
                "last_vs_rest": _angle_degrees(last if still else rest.T @ last),
                "first_vs_last": _angle_degrees(first.T @ last),
                # 位置は骨格からの差（閉じた姿勢が 0）
                "first_move": float(np.linalg.norm(first_t)),
                "last_move": float(np.linalg.norm(last_t)),
                "first_vs_last_move": float(np.linalg.norm(last_t - first_t)),
            })
        candidates = [item for item in tracks if item["identity_rest"] or item["still"]]
        if not candidates:
            stats["other"] += 1
            continue
        # 主な骨：回して動く骨があればその中で一番大きく回る骨、無ければ一番大きく位置が動く骨（外して隠す・しまう動き）
        turning = [item for item in candidates if item["first_vs_last"] > OPEN_DEGREES]
        main = (max(turning, key=lambda item: item["first_vs_last"]) if turning
                else max(candidates, key=lambda item: item["first_vs_last_move"]))

        def closed(item, which: str) -> bool:
            return item[f"{which}_vs_rest"] < CLOSED_DEGREES and item[f"{which}_move"] < CLOSED_METERS

        def moved(item, which: str) -> bool:
            return item[f"{which}_vs_rest"] > OPEN_DEGREES or item[f"{which}_move"] > OPEN_METERS

        if closed(main, "first") and moved(main, "last"):
            stats["opening"] += 1
            openings.append({"number": number, "blob": blob, "poses": poses, "tracks": tracks, "main": main})
        elif closed(main, "last") and moved(main, "first"):
            stats["closing"] += 1
        else:
            stats["other"] += 1

    parts: list[dict] = []
    bone_part: dict[str, str] = {}
    used_events: set[str] = set()
    event_by_bone = {("bone" + event).casefold(): event for event in events}
    # 名前どおりに結べない塊を、表記の違いを除いた名前で結ぶ（記録の版 7）。結べていないイベントごとに、塊の骨の名前が
    # 一致する塊が 1 つだけのときだけ結ぶ（2 つ以上なら決めない）
    def direct_event(opening: dict) -> str | None:
        found = event_by_bone.get(opening["main"]["name"].casefold())
        if found is None:
            found = next((event_by_bone[item["name"].casefold()] for item in opening["tracks"]
                          if item["name"].casefold() in event_by_bone), None)
        return found
    direct = {id(opening): direct_event(opening) for opening in openings}
    loose: dict[int, str] = {}
    taken = {event for event in direct.values() if event}
    for event in events:
        if event in taken:
            continue
        wanted = _EVENT_ALIASES.get(_plain_name(event), {_plain_name(event)})
        hits = [opening for opening in openings if direct[id(opening)] is None and id(opening) not in loose
                and any(_plain_name(item["name"]) in wanted for item in opening["tracks"])]
        if len(hits) == 1:
            loose[id(hits[0])] = event
    for opening in openings:
        main = opening["main"]
        event = event_by_bone.get(main["name"].casefold())
        if event is None:
            event = next((event_by_bone[item["name"].casefold()] for item in opening["tracks"]
                          if (item["identity_rest"] or item["still"]) and item["name"].casefold() in event_by_bone), None)
        if event is None:
            # 閉じた姿勢が回っている骨の名前でも引く（記録の版 7。1397 Agera の左のドアは boneDoorLF が 11.2° 回っていて
            # 主な骨の候補に入らず、主な骨はガラスの boneGlassLF になり、イベント doorLF と結べなかった）
            event = next((event_by_bone[item["name"].casefold()] for item in opening["tracks"]
                          if item["name"].casefold() in event_by_bone and event_by_bone[item["name"].casefold()]
                          not in used_events), None)
        if event is None and loose.get(id(opening)) not in used_events:
            event = loose.get(id(opening))
        key = event if event is not None and event not in used_events else f"clip{opening['number']}"
        if event is not None:
            used_events.add(event)
        part = _part_record(key, event, opening, bones, parents, rest_local, rest_world, carried=carried,
                            surface_count=surface_count, meshes=rigid_meshes)
        _apply_game_rules(part, event, rules)
        parts.append(part)
        # 鏡写しの写しの骨（記録の版 17）は、この部品の値で動く
        for copy in part.get("mirror_copies", []):
            bone_part[copy["bone"]] = key
        # 主な骨とその子孫（ミラー・ガラス・内張りなど）は、この部品と一緒に動く
        stack = [main["index"]]
        while stack:
            index = stack.pop()
            bone_part.setdefault(bones[index].name, key)
            stack.extend(children.get(index, []))
        for item in opening["tracks"]:
            bone_part.setdefault(item["name"], key)
        # 主な骨でない動く骨（リンクの骨）の子孫も一緒に動く。値は一番近い動く祖先の骨の値（記録の版 6）
        animated = {item["index"] for item in opening["tracks"]}
        follow: dict[str, str] = {}
        for item in opening["tracks"]:
            if item["index"] == main["index"]:
                continue
            stack = list(children.get(item["index"], []))
            while stack:
                index = stack.pop()
                stack.extend(children.get(index, []))
                if index in animated or bone_part.setdefault(bones[index].name, key) != key:
                    continue
                ancestor = parents[index]
                while ancestor >= 0 and ancestor not in animated:
                    ancestor = parents[ancestor]
                if ancestor >= 0 and ancestor != main["index"]:
                    follow[bones[index].name] = bones[ancestor].name
        part["bone_follow"] = dict(sorted(follow.items()))
    _confirm_by_mirror(parts, parents, bones)
    # 排他の相手を、比べる形（小文字）から部品のイベントの名前にする（記録の版 10）
    event_by_normal = {_normal_event(event): event for event in events}
    for part in parts:
        part["requires_closed"] = [event_by_normal.get(name, name) for name in part.get("requires_closed", [])]
    # 要る部品を開けると、この部品が閉じる物（記録の版 10）：要る部品の塊が、この部品の塊と同じ骨を動かす物だけ。ゲームは
    # 要る部品の塊を流すと、共有の骨をその塊の値で上書きするので、この部品は閉じた姿に戻る（2175 RC F：トランクの塊と
    # 空力部品の塊がどちらも boneWingArmUpperAim を動かし、トランクを開けると空力部品が閉じる）。骨を共有しない物
    # （2290 918 Spyder の屋根←右のドア）は、前の条件で開けられないだけで、要る部品を開けても閉じない（利用者の確かめ）
    tracks_of = {part["key"]: {bone["bone"] for bone in part["bones"]} for part in parts}
    by_event = {part["event"].casefold(): part for part in parts if part.get("event")}
    for part in parts:
        part["closed_by_open"] = [name for name in part["requires_closed"]
                                  if name.casefold() in by_event
                                  and tracks_of[by_event[name.casefold()]["key"]] & tracks_of[part["key"]]]
    # 両方向の排他（記録の版 17）：閉じている必要がある部品（requires_closed）のうち、2 つの部品の動く範囲が重なる物は、
    # その部品が開いている間、この部品を閉めることもできない（3823 MX-5 RF・3087 650S Spider の屋根は、トランクを開けた
    # 状態で閉められてしまい、デッキとトランクのふたが同じ場所を通った。利用者の確かめ）。どちらも暗転でなく曲線で動かす
    # 部品だけ
    boxes = {part["key"]: _sweep_box(part, rigid_meshes()) for part in parts}
    by_event_name = {part["event"].casefold(): part for part in parts if part.get("event")}
    for part in parts:
        both = []
        for name in part.get("requires_closed", []):
            other = by_event_name.get(name.casefold())
            if (other is None or part.get("open_action", "plain") != "plain" or other.get("open_action", "plain") != "plain"
                    or boxes[part["key"]] is None or boxes[other["key"]] is None):
                continue
            low = np.maximum(boxes[part["key"]][0], boxes[other["key"]][0])
            high = np.minimum(boxes[part["key"]][1], boxes[other["key"]][1])
            if bool(np.all(high - low > SWEEP_OVERLAP_METERS)):
                both.append(name)
        part["blocked_both_ways"] = both
    _confirm_surfaces(parts)
    bone_stack = _bone_stacks(parts, [opening for opening in openings], bones, parents, bone_part)
    for part in parts:
        part.pop("_untrusted", None)
        part.pop("_chain", None)
        part.pop("_surfaces", None)
    return {
        "format": FORMAT,
        "revision": OPEN_PARTS_REVISION,
        "car": car_name,
        "car_id": car_id,
        "source": {"skeleton": skeleton_name, "clip": clip_name, "config": mojo_name, "pins": avpins_name,
                   "pin_template": rules["source"]["template"], "pin_template_found": rules["source"]["template_found"],
                   "cinematics": rules["source"]["cinematics"]},
        "coordinates": {"car": "車全体の骨格の座標（X 右・Y 上・Z 前、m）", "glb": "Viewer の GLB の頂点の座標（car の X を反転）",
                        "quaternion": "(x, y, z, w)、列ベクトルに掛ける向き"},
        "events": events,
        "parts": parts,
        "bone_part": dict(sorted(bone_part.items())),
        # 2 つ以上の部品の動きが重なる骨（記録の版 8）：骨 → [[部品, 値を使う動く骨], ...]（内側の部品から外側の部品の順）
        "bone_stack": bone_stack,
        "unmatched_events": [event for event in events if event not in used_events],
        # 全部開ける（explode）で一緒に開くイベント（MojoConfig の ToggleOnExplode が True）
        "explode_events": [event for event in events
                           if any(part.get("event") == event and part.get("explode") is True for part in parts)],
        # 付け先が車に無いので使わない点（点の名前 → 付け先。記録の版 9）
        "pins_without_locator": rules["missing_locator"],
        "stats": stats,
        "errors": errors,
    }


def _parse_xml(text: str) -> ET.Element | None:
    text = text.lstrip("﻿")
    start = text.find("<")
    if start < 0:
        return None
    try:
        return ET.fromstring(text[start:])
    except ET.ParseError:
        return None


def _normal_event(name: str) -> str:
    """イベントの名前を比べる形にする（演出の "active aero" と MojoConfig の "active_aero" を同じにする）。"""
    return re.sub(r"\s+", "_", name.strip()).casefold()


def _explode_events(mojo: str) -> dict[str, bool]:
    """MojoConfig.xml の AutovistaEvent の ToggleOnExplode（イベントの比べる形 → True／False）。"""
    root = _parse_xml(mojo)
    found: dict[str, bool] = {}
    if root is None:
        return found
    for item in root.iter("AutovistaEvent"):
        name, value = item.get("Name"), item.get("ToggleOnExplode")
        if name and value is not None:
            found[_normal_event(name)] = value.strip().casefold() == "true"
    return found


def game_media_files(archive_path: Path) -> dict[str, Path]:
    """車の ZIP（media/cars/<車>.zip）から見た、ゲームの共通の置き場（読むだけ）。"""
    cars = Path(archive_path).parent
    return {"cinematics": cars.parent / CINEMATICS_ARCHIVE, "templates": cars / TEMPLATE_DIR}


def _resolved_pins(avpins: str, templates: Path) -> tuple[dict[str, ET.Element], str | None, bool]:
    """操作の点（.avpins）を、Template の _library/<名前>.avpins に車の点を重ねた形にする。

    車の点は同じ名前のテンプレートの点を置き換え、OverrideMode="Remove" の点はテンプレートの点を消す。
    戻り値：(名前 → 点, テンプレートの名前, テンプレートを読めたか)。"""
    root = _parse_xml(avpins)
    if root is None:
        return {}, None, False
    template = (root.get("Template") or "").strip() or None
    pins: dict[str, ET.Element] = {}
    template_found = False
    if template is not None:
        path = templates / f"{template}.avpins"
        if not path.is_file() and templates.is_dir():
            path = next((item for item in templates.iterdir()
                         if item.name.casefold() == path.name.casefold()), path)
        try:
            template_root = _parse_xml(path.read_text(encoding="utf-8-sig", errors="replace"))
        except OSError:
            template_root = None
        if template_root is not None:
            template_found = True
            for pin in template_root.iter("PointOfInterest"):
                if pin.get("Name"):
                    pins[pin.get("Name")] = pin
    for pin in root.iter("PointOfInterest"):
        name = pin.get("Name")
        if not name:
            continue
        if (pin.get("OverrideMode") or "").casefold() == "remove":
            pins.pop(name, None)
        else:
            pins[name] = pin
    return pins, template, template_found


def _read_cinematic(archive: zipfile.ZipFile | None, members: dict[str, str], name: str) -> dict | None:
    """Cinematics.zip の演出（<名前>.xml）の、車の動き（Car1.AnimEvent）と暗転（ForzaDirector の FadeA）。"""
    member = members.get(f"{name}.xml".casefold())
    if archive is None or member is None:
        return None
    try:
        text = archive.read(member).decode("utf-8-sig", "replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    events = []
    fade: list[list[float]] = []
    for track in re.finditer(r'<Track\b[^>]*\bpath\s*=\s*"([^"]+)"[^>]*>(.*?)</Track>', text, re.S | re.I):
        keys = re.findall(r'<key\b[^>]*\btime\s*=\s*"([^"]+)"[^>]*\bvalue\s*=\s*"([^"]*)"', track.group(2), re.I)
        path = track.group(1).casefold()
        if path.endswith(".animevent"):
            for time, value in keys:
                match = _ANIM_EVENT_RE.match(value)
                if match:
                    events.append({"event": _normal_event(match.group(1)), "action": match.group(2).casefold(),
                                   "speed": float(match.group(3) or 1), "time": float(time)})
        elif path.endswith(".fadea"):
            fade = [[float(time), float(value)] for time, value in keys]
    return {"events": events, "fade": fade}


def _cinematic_by_name(name: str) -> dict:
    """Cinematics.zip が無いときの読み方：演出の名前（Fadeopentrunk・opendoorLF・openaero など）から推す。"""
    lowered = name.strip().casefold()
    match = re.match(r"(fade)?(open|close)(.+)$", lowered)
    if not match:
        return {"events": [], "fade": []}
    rest = re.sub(r"\d+seconds$", "", match.group(3))
    targets = _CINEMATIC_TARGETS.get(rest, (rest,))
    events = [{"event": target, "action": match.group(2), "speed": 50.0 if match.group(1) else 1.0,
               "time": 2.0 if match.group(1) else 0.1} for target in targets]
    return {"events": events, "fade": [list(key) for key in DEFAULT_FADE_KEYS] if match.group(1) else []}


# 演出の名前の後ろと、動かすイベントが違う物（Cinematics.zip が無いときだけ使う。中身は Cinematics.zip の openaero.xml 等）
_CINEMATIC_TARGETS = {
    "aero": ("active_aero", "wing"), "vents": ("vent",),
}
# 暗転の演出（Fadeopentrunk.xml 等）の FadeA の鍵：1.75 秒で黒へ、0.5 秒黒のまま、1.75 秒で戻す。2 秒の所で 50 倍の速さで開く
DEFAULT_FADE_KEYS = ((0.0, 0.0), (1.75, 1.0), (2.25, 1.0), (4.0, 0.0))
_ANIM_EVENT_RE = re.compile(r"\s*([^:@]+):(open|close)(?:@x(\d+(?:\.\d+)?))?\s*$", re.IGNORECASE)


def _event_matches(anim_event: str, event: str) -> bool:
    # "headlights" はリトラクタブルのライトの左右（headlightL・headlightR）を一緒に動かす
    return anim_event == event or (anim_event == "headlights" and event in ("headlightl", "headlightr"))


def car_locators(text: str) -> set[str]:
    """車の ZIP の Locators.xml の付け先の名前（比べる形、小文字）。"""
    return {name.strip().casefold() for name in _LOCATOR_NAME_RE.findall(text)}


def _pin_locator_missing(visibility, locators: set[str] | None) -> str | None:
    """印の出る点（Visibility Enabled が 0 でない）の付け先が車に無ければ、その名前（記録の版 9）。
    空白・root・付け先の一覧が無い車は確かめない。"""
    if visibility is None or locators is None or (visibility.get("Enabled") or "1").strip() == "0":
        return None
    locator = (visibility.get("Locator") or "").strip()
    if not locator or locator.casefold() in ("root", "<root>") or locator.casefold() in locators:
        return None
    return locator


def game_open_actions(avpins: str, mojo: str, archive_path: Path, locators: set[str] | None = None) -> dict:
    """ゲームのガレージ（Autovista）での開け方を、イベントごとにまとめる（2026-12-08、記録の版 3）。

    - 操作の点：テンプレートを重ねた .avpins の点のうち、Action の Cinematic が「<イベント>:open」を動かす点。演出に暗転
      （FadeA）があれば fade（暗転の間に 50 倍の速さで開ききる＝動きは見えない）、無ければ plain（動きを見せる）。
    - 全部開ける（explode）：MojoConfig の ToggleOnExplode が True のイベントだけが、点の Explode（CarEvents:Explode）で
      一緒に開く（普通の速さ）。
    戻り値：{"events": {イベントの比べる形: {...}}, "source": {...}}。"""
    media = game_media_files(archive_path)
    pins, template, template_found = _resolved_pins(avpins, media["templates"])
    explode = _explode_events(mojo)
    cinematics_archive = None
    members: dict[str, str] = {}
    try:
        if media["cinematics"].is_file():
            cinematics_archive = zipfile.ZipFile(media["cinematics"])
            members = {member.casefold(): member for member in cinematics_archive.namelist() if "/" not in member}
    except (OSError, zipfile.BadZipFile):
        cinematics_archive = None
    used_names = False
    actions: dict[str, dict] = {}
    # 付け先が車に無い点（印を置けないので、ゲームの画面に出ない。2289 Aventador SVJ の OpenTrunk は carLocator_trunk）
    missing_locator: dict[str, str] = {}
    try:
        for name, pin in pins.items():
            action = pin.find("Action")
            cinematic_name = (action.get("Cinematic") or "").strip() if action is not None else ""
            if not cinematic_name:
                continue
            # 案内（Interior_Panel_Tour・Drivetrain_Panel_Tour 等）は途中でドアを開けても、終わると元の姿勢に戻す
            # （RestoreAnimationState="1"）。開ける操作には数えない
            if (action.get("RestoreAnimationState") or "0").strip() == "1":
                continue
            cinematic = _read_cinematic(cinematics_archive, members, cinematic_name)
            if cinematic is None:
                if cinematics_archive is not None and f"{cinematic_name}.xml".casefold() not in members:
                    continue  # 案内（Tours\...）など、車を開けない演出
                cinematic = _cinematic_by_name(cinematic_name)
                used_names = True
            affects = [item.attrib for item in pin.iter("PartVisibilityAffect")]
            visibility = pin.find("Visibility")
            missing = _pin_locator_missing(visibility, locators)
            if missing is not None:
                missing_locator[name] = missing
                continue
            for item in cinematic["events"]:
                if item["action"] != "open":
                    continue
                entry = {
                    "pin": name,
                    "cinematic": cinematic_name,
                    "fade": bool(cinematic["fade"]),
                    # ゲームの画面に印（アイコン）が出る点か。0 は印を出さず、別の操作で呼ぶ点
                    "shown": visibility is None or (visibility.get("Enabled") or "1").strip() != "0",
                    # 演出の間、画面の操作を隠す点（ShouldHideUI="1"）。個別に選べば使われる（1477 のトランクは暗転して上に
                    # 開く。利用者の確かめ）ので、開け方には数える。説明のためだけに残す
                    "hide_ui": (action.get("ShouldHideUI") or "0").strip() == "1",
                    # この部品（UpgradePartName）を替えると、点が出ない
                    "hidden_when_upgraded": sorted({a.get("UpgradePartName", "") for a in affects
                                                    if (a.get("HideWhenUpgraded") or "").strip() == "1"} - {""}),
                    # この部品（UpgradePartID）が付いているときだけ点が出る
                    "needs_part_id": sorted({a.get("UpgradePartID", "") for a in affects} - {""}),
                    # 点の前の条件（Set：その状態である・UnSet：その状態でない）と後の条件（記録の版 10）
                    "pre_set": _pin_states(pin, "PreConditions", "Set"),
                    "pre_unset": _pin_states(pin, "PreConditions", "UnSet"),
                    "post_unset": _pin_states(pin, "PostConditions", "UnSet"),
                }
                if cinematic["fade"]:
                    entry["fade_keys"] = cinematic["fade"]
                    entry["jump_seconds"] = item["time"]
                    entry["speed"] = item["speed"]
                listed = actions.setdefault(item["event"], {"pins": []})["pins"]
                if not any(other["pin"] == name for other in listed):
                    listed.append(entry)
    finally:
        if cinematics_archive is not None:
            cinematics_archive.close()
    # ゲームの「全部閉める」（HandlesImplode の点、演出 implode の CarEvents:Implode）の後の条件で閉じた状態にする状態（記録の版 12）
    implode_states = sorted({state for pin in pins.values() if (pin.get("HandlesImplode") or "").strip() == "1"
                             for state in _pin_states(pin, "PostConditions", "Set")})
    return {
        "pins": actions,
        "explode": explode,
        "implode_states": implode_states,
        "missing_locator": dict(sorted(missing_locator.items())),
        "source": {"template": template, "template_found": template_found,
                   "locators": locators is not None,
                   # Cinematics.zip：演出の中身で決めた。names：演出の名前から推した物がある（Cinematics.zip が無い等）
                   "cinematics": "names" if used_names else "Cinematics.zip"},
    }


def _pin_states(pin, block: str, kind: str) -> list[str]:
    """点の PreConditions・PostConditions の Set／UnSet の State の名前（記録の版 10）。"""
    found = []
    for conditions in pin.findall(block):
        for item in conditions.findall(kind):
            state = (item.get("State") or "").strip()
            if state and state not in found:
                found.append(state)
    return found


def state_owners(rules: dict) -> dict[str, str]:
    """状態の名前 → その状態を開けるときに外すイベント（開ける点の後の条件の UnSet。TrunkClosed → trunk など。記録の版 10）。
    2 つ以上のイベントが同じ状態を外すときは決めない。"""
    owners: dict[str, set[str]] = {}
    for anim_event, entry in rules["pins"].items():
        for pin in entry["pins"]:
            for state in pin.get("post_unset", []):
                owners.setdefault(state, set()).add(anim_event)
    return {state: next(iter(events)) for state, events in owners.items() if len(events) == 1}


def _apply_game_rules(part: dict, event: str | None, rules: dict) -> None:
    """部品に、ゲームでの開け方（open_action・explode・use・fade_hide・open_pins・fade_timing）を書く。"""
    normal = _normal_event(event) if event else None
    pins: list[dict] = []
    if normal is not None:
        for anim_event, entry in rules["pins"].items():
            if _event_matches(anim_event, normal):
                pins.extend(pin for pin in entry["pins"] if all(other["pin"] != pin["pin"] for other in pins))
    garage = pins
    plain = [pin for pin in garage if not pin["fade"]]
    fade = [pin for pin in garage if pin["fade"]]
    part["open_action"] = "plain" if plain else ("fade" if fade else "none")
    explode = rules["explode"].get(normal) if normal is not None else None
    # 開ける点が全部暗転の部品は、全部開けるでは動かない（記録の版 9）。ToggleOnExplode が True でも同じ
    # （2792 GT40 Mk II のボンネット：ゲームの「すべて開く」で動かず、点を選ぶと暗転して外れる。利用者の確かめ）。
    # 全 705 車種の暗転の部品 129 のうち 122 は ToggleOnExplode がもともと False
    if explode is True and garage and not plain:
        explode = False
        part["explode_fade_excluded"] = True
    part["explode"] = explode
    # ゲームの「全部閉める」で閉じる部品か（記録の版 12、版 14 で直した）：「全部開ける」で開く部品（explode）と同じ範囲。
    # 2290 918 Spyder の暗転して外す屋根は範囲の外で、ゲームの「全部開ける」「全部閉める」のどちらにも影響されない。
    # 2792 GT40 Mk II の暗転のボンネットは、ToggleOnExplode が True（版 12 はこれで全部閉めるに入れていた）でも全部開けるで
    # 開かず（版 9 の explode_fade_excluded）、全部閉めるでも状態が変わらない（どちらも利用者の確かめ）。全部閉めるの点の後の条件は、explode の部品のうち閉じた状態が
    # そこに書かれているか（implode_state_listed）の確かめにだけ使う
    own_states = {state for pin in pins for state in pin.get("post_unset", [])}
    part["implode"] = explode is True
    part["implode_state_listed"] = bool(own_states & set(rules.get("implode_states") or []))
    # ゲームで開ける手段（点か、全部開ける）がある部品だけ使う。イベントと結べない塊（clip<番号>）は使わない
    part["use"] = normal is not None and (bool(garage) or explode is True)
    # 暗転で切り替え、位置だけ動く（外して隠す・しまう）部品は、暗転の後に見えなくなる
    part["fade_hide"] = part["open_action"] == "fade" and part["motion"] == "translation"
    # 開ききった後に見えない（暗転して隠す物と、位置だけで 2 m より遠くへ動く物。Isetta のトランク・Veneno のボンネットは
    # 暗転せずに 1 秒で 9〜18 m 飛ぶ作り）
    part["hidden_when_open"] = part["fade_hide"] or (part["motion"] == "translation"
                                                     and float(part.get("move_meters", 0.0)) > HIDDEN_METERS)
    part["open_pins"] = [{key: pin[key] for key in ("pin", "cinematic", "fade", "shown", "hide_ui", "hidden_when_upgraded",
                                                       "needs_part_id")} for pin in pins]
    # 開ける前にほかの部品が閉じている必要がある（記録の版 10）：部品を開ける全部の点の前の条件に共通する「Set <状態>」のうち、
    # 状態の持ち主がこの部品でない物。2175 RC F の可動の空力部品は TrunkClosed（トランクが閉じている）が要る。ゲームでは
    # トランクが開いている間は空力部品を開けられず、トランクを開けると空力部品は閉じる（利用者の確かめ）
    owners = rules.get("state_owners") or {}
    required = None
    for pin in pins:
        events = {owners[state] for state in pin.get("pre_set", []) if state in owners}
        required = events if required is None else required & events
    part["requires_closed"] = sorted(other for other in (required or set())
                                     if normal is None or not _event_matches(other, normal))
    if part["open_action"] == "fade":
        pin = fade[0]
        part["fade_timing"] = {"keys": pin["fade_keys"], "jump_seconds": pin["jump_seconds"], "speed": pin["speed"]}


def _part_record(key: str, event: str | None, opening: dict, bones, parents, rest_local, rest_world,
                 carried=None, surface_count=None, meshes=None) -> dict:
    poses = opening["poses"]
    tracks = opening["tracks"]
    main = opening["main"]
    animated = {item["index"]: item for item in tracks}
    # 逆の向きで読むリンクの骨（塊の回転を逆にして掛ける。記録の版 7）
    inverted: set[int] = set()
    # 両端の付け先から解いた骨の世界の行列（標本ごと。記録の版 13、_solve_linkages）
    solved: dict[int, dict] = {}

    def open_world(sample: int) -> dict[int, np.ndarray]:
        """標本 sample の、塊が動かす骨とその祖先の世界の行列（閉じた姿勢からの読み方は上の注記）。"""
        cache: dict[int, np.ndarray] = {}

        def get(index: int) -> np.ndarray:
            if index in cache:
                return cache[index]
            if index in solved:
                cache[index] = solved[index]["worlds"][sample]
                return cache[index]
            local = rest_local[index].copy()
            item = animated.get(index)
            if item is not None:
                values = poses.values[sample][item["track"]]
                clip = quat_to_row(values[:4])
                if index in inverted:
                    clip = clip.T
                local[:3, :3] = clip if item["identity_rest"] else clip @ rest_local[index][:3, :3]
                # 位置は骨格の位置への差（回して開く動きでは 0）
                local[3, :3] = rest_local[index][3, :3] + np.asarray(values[4:7], dtype=np.float64)
            parent = parents[index]
            cache[index] = local if parent < 0 else local @ get(parent)
            return cache[index]

        for index in animated:
            get(index)
        return cache

    last = open_world(poses.samples - 1)
    curve_worlds = [open_world(sample) for sample in range(poses.samples)]

    def world_axis(index: int, world: dict[int, np.ndarray]) -> tuple[np.ndarray, float]:
        axis, angle = _axis_angle((np.linalg.inv(rest_world[index]) @ world[index])[:3, :3])
        return np.asarray(axis, dtype=np.float64), angle

    # リンクの骨（閉じた姿勢が回っている骨で、仮の読み方の世界の回転の軸が、どの標本でも主な骨の軸と平行な骨）。
    # 塊が動かさない子の骨（部品を載せる骨）を持つ骨だけにする。支柱・ヒンジ・Aim の骨（子を持たない、または子も塊が
    # 動かす）は、軸が平行でも今までどおり確かめていない物とする（4055 Starlet Glanza のハッチの支柱・ヒンジは、平行の
    # 決まりで動かすと荷室の開口に板が立ち、車体の外へはみ出した）
    linked: set[int] = set()
    main_index = main["index"]
    carriers = {parents[index] for index in range(len(parents)) if index not in animated and parents[index] >= 0}
    for item in tracks:
        index = item["index"]
        if index == main_index or item["identity_rest"] or item["still"] or index not in carriers:
            continue
        parallel = turned = 0
        for world in curve_worlds:
            main_axis_s, main_angle_s = world_axis(main_index, world)
            axis_s, angle_s = world_axis(index, world)
            if angle_s <= OPEN_DEGREES:
                continue
            turned += 1
            if main_angle_s > OPEN_DEGREES and abs(float(axis_s @ main_axis_s)) >= LINK_AXIS_COSINE:
                parallel += 1
        if turned and parallel == turned:
            linked.add(index)

    # リンクの骨の向きの確かめ（記録の版 7）：載せた部品（その骨と、塊が動かさない子孫の骨に載る原本のメッシュの頂点）が、
    # 開いた姿で閉じた姿の一番低い点より下へ沈まないか。1397 Agera の trunkSlaveBase は、塊の値どおりだとふたの後ろの端が
    # 0.37 m から −0.73 m へ下がり、車体へめり込む（利用者がゲームと本物の窓で確かめた）。左のドアの比べで、塊の回転の
    # 向きの読み方そのものは正しい（右のドアの鏡写しと 2.1°）ので、この骨はゲームでは塊の値でなく別の決まりで動く
    # 「従う」骨と考え、逆の向きで沈まないときだけ逆の向きにする。どちらでも沈むなら確かめていない物（開けている間は隠す）
    def carried_names(index: int) -> set[str]:
        names, stack = set(), [index]
        while stack:
            current = stack.pop()
            names.add(bones[current].name)
            stack.extend(child for child in range(len(parents)) if parents[child] == current and child not in animated)
        return names

    def sinks(index: int, world: dict[int, np.ndarray], points: np.ndarray) -> bool:
        delta = np.linalg.inv(rest_world[index]) @ world[index]
        moved = np.c_[points, np.ones(len(points))] @ delta
        return float(moved[:, 1].min()) < float(points[:, 1].min()) - LINK_SINK_METERS

    if linked and carried is not None:
        for index in sorted(linked):
            points = carried(carried_names(index))
            if len(points) < 3 or not sinks(index, last, points):
                continue
            inverted.add(index)
            if sinks(index, open_world(poses.samples - 1), points):
                inverted.discard(index)
                linked.discard(index)
        if inverted:
            last = open_world(poses.samples - 1)
            curve_worlds = [open_world(sample) for sample in range(poses.samples)]

    # 支柱・ダンパー・ヒンジの骨の確かめ（記録の版 8）：仮の読み方の世界の動きで、骨が相手の骨（もう一端の付け先）を
    # どの標本でも指し続けるか。ゲームは支柱の両端を向き合わせる（狙う）作りで、塊にはその結果が入っている
    aimed = _aim_targets(tracks, poses, rest_local, rest_world, parents, bones, animated, linked, inverted)
    # 掛ける順によらない骨（記録の版 10）：塊の回転と閉じた姿勢の回転が交換できる（同じ軸の回りに回る）骨は、骨の中で先に
    # 掛けても親の側で後に掛けても全部の標本で同じ回転になるので、読み方を確かめる必要が無い。2290 918 Spyder のウイングの
    # 板を載せる boneWing（閉じた姿勢 10.7°・塊 0〜18°、どちらも横の軸の回り）は確かめていない物として開けると隠れ、板が
    # 消えていた（利用者の本物の窓での確かめ）
    order_free: set[int] = set()
    for item in tracks:
        index = item["index"]
        if item["identity_rest"] or item["still"] or index in linked or index in aimed:
            continue
        rest = rest_local[index][:3, :3]
        if all(_angle_degrees((quat_to_row(poses.values[sample][item["track"]][:4]) @ rest).T
                              @ (rest @ quat_to_row(poses.values[sample][item["track"]][:4]))) < ORDER_FREE_DEGREES
               for sample in range(poses.samples)):
            order_free.add(index)
    # 主な面を載せる骨（記録の版 10）：塊の回転の読み方は、全 705 車種で 2 つの掛け方が違う結果になる支柱の骨 1,204 本のうち、
    # 今の読み方だけが相手を指す骨が 1,029・逆の順だけが指す骨が 0 で、裏付けがある。相手の骨が無くて 1 本ずつ確かめられない
    # 骨でも、主な面（ドアの外板・テールゲート・ミラーなど）を載せるなら、開けている間に隠すと部品の面が消える（ペイントの見え方が
    # 最優先）ので、今の読み方で動かす（確かめた物にする）。下へ倒れて開くテールゲート（Hummer EV）があるので、リンクの骨のような
    # 沈みの確かめはしない。主な面は、支柱・ヒンジ・ベルトなどの名前でも影だけの面でもないメッシュ（固い物とスキンの物）の頂点が
    # SURFACE_MIN_POINTS 以上
    surfaces: set[int] = set()
    if surface_count is not None:
        for item in tracks:
            index = item["index"]
            if (item["identity_rest"] or item["still"] or index in linked or index in aimed or index in order_free):
                continue
            if surface_count(carried_names(index)) >= SURFACE_MIN_POINTS:
                surfaces.add(index)

    # 両端の付け先から解く骨（記録の版 13）：ここまでで確かめられない骨（4 節リンクの腕・ヒンジ・ウイングの腕・付け先の
    # 動きが塊の値と合わない支柱）を、腕の両端が付け先（ほかの骨の位置・部品の面）から離れない形で解く。決め方は _solve_linkages
    if meshes is not None:
        trusted = {item["index"] for item in tracks
                   if item["identity_rest"] or item["still"] or item["index"] in linked or item["index"] in aimed
                   or item["index"] in order_free or item["index"] in surfaces}
        solved.update(_solve_linkages(tracks, animated, poses, rest_local, rest_world, parents, bones, inverted,
                                      trusted, meshes(), main["index"]))
        if solved:
            last = open_world(poses.samples - 1)
            curve_worlds = [open_world(sample) for sample in range(poses.samples)]

    # ふたの面を突き抜ける支柱（記録の版 15）：動かす支柱・腕のメッシュが、開け途中のどの標本かで、ふたの外の面より
    # LINK_PIERCE_METERS を超えて外へ出るなら、確かめた物にしない（開けている間は隠す）。3617 SL63 のトランクのライナーの
    # 支柱は、開け始めにふたの上へ突き出た（利用者の確かめ）
    penetrating: set[int] = set()
    piercing: dict[int, float] = {}
    # ドアは左右が別の部品で、片側だけ隠すことになり、横に開く板の内と外の決め方も合わないので確かめない
    if meshes is not None and not (event or "").casefold().startswith("door"):
        shown = [item["index"] for item in tracks
                 if item["index"] != main["index"] and not item["identity_rest"] and not item["still"]
                 and item["index"] not in linked
                 and (item["index"] in aimed or item["index"] in order_free or item["index"] in solved)]
        if shown:
            # 開口：この塊が動かす骨（主な骨のほかのふた・ハッチも）に載る面。車体の面の確かめでは、その下の升を使わない
            moving = {name for item in tracks if not item["still"] for name in carried_names(item["index"])}
            piercing = _piercing_bones(shown, main["index"], carried_names, meshes(), rest_world, curve_worlds, bones,
                                       moving)
            # 隠さない（利用者の方針、2026-12-10）：突き抜けは位置・動きの読み違いの印なので、隠して見えなくせず、一覧に書いて
            # 原因（蝶番の位置・向きの読み・鏡写しの軸・掛ける順など）を直す。記録の骨の pierce_m に入り込む量を書く
            penetrating = set()
        # 突き抜ける骨の相手（支柱のもう 1 本の筒・左右の反対側の同じ骨）も一緒に隠す。片方の筒だけ・片側だけが見えると
        # 宙に浮いて見える
        name_of = {index: bones[index].name for index in shown}
        partner_of: dict[int, set[int]] = {index: set() for index in shown}
        by_name = {name: index for index, name in name_of.items()}
        for index in shown:
            target = aimed.get(index, (None,))[0] if index in aimed else solved.get(index, {}).get("target")
            other = by_name.get(target) if target else None
            if other is not None:
                partner_of[index].add(other)
                partner_of[other].add(index)
            mirrored = rest_world[index][3, :3] * np.array([-1.0, 1.0, 1.0])
            for twin in shown:
                if twin != index and float(np.linalg.norm(rest_world[twin][3, :3] - mirrored)) <= 0.01:
                    partner_of[index].add(twin)
        grow = list(penetrating)
        while grow:
            for other in partner_of.get(grow.pop(), ()):
                if other not in penetrating:
                    penetrating.add(other)
                    grow.append(other)

    def confirmed(index: int) -> bool:
        if index in penetrating:
            return False
        if index in aimed or index in solved:
            return True
        while index >= 0:
            if index in penetrating:
                return False
            item = animated.get(index)
            if (item is not None and not item["identity_rest"] and not item["still"] and index not in linked
                    and index not in aimed and index not in order_free and index not in solved):
                return False
            index = parents[index]
        return True
    records = []
    main_axis = None
    main_angle = main_move = 0.0
    for item in tracks:
        index = item["index"]
        delta = np.linalg.inv(rest_world[index]) @ last[index]
        q_car = row_to_quat(delta[:3, :3])
        axis, angle = _axis_angle(delta[:3, :3])
        pivot = rest_world[index][3, :3]
        # 開いた姿勢の点：v' = (v − pivot) を回して pivot ＋ move に戻す（move は骨の位置の動き。回す動きでは 0）
        move = last[index][3, :3] - pivot
        record = {
            "bone": item["name"],
            "parent": bones[parents[index]].name if parents[index] >= 0 else None,
            "main": index == main["index"],
            "confirmed": confirmed(index),
            "pivot_car": _round(pivot),
            "pivot_glb": _round((-pivot[0], pivot[1], pivot[2])),
            "angle_deg": round(angle, 3),
            "axis_car": _round(axis),
            "open_quaternion_car": _round(q_car, 7),
            "open_quaternion_glb": _round(_glb_quat(q_car), 7),
            "open_move_car": _round(move),
            "open_move_glb": _round((-move[0], move[1], move[2])),
            "clip_first_local": _round(poses.values[0][item["track"]][:4], 7),
            "clip_last_local": _round(poses.values[-1][item["track"]][:4], 7),
            "clip_last_translation": _round(poses.values[-1][item["track"]][4:7]),
            "rest_local_rotation_identity": item["identity_rest"],
            "first_vs_rest_deg": round(item["first_vs_rest"], 3),
        }
        if index in piercing:
            # 開け途中にふたの面か車体の外の面より外へ出る量（m）。位置・動きの読み違いの印として書くだけ（記録の版 15）
            record["pierce_m"] = round(piercing[index], 3)
        if not record["confirmed"]:
            record["order_unconfirmed"] = "骨の中で塊の回転を先に掛け、骨格の回転を後に掛ける仮の読み方"
            if index in penetrating:
                # 動かすと開け途中にふたの外の面を突き抜けるので、開けている間は隠す（記録の版 15）
                record["pierces"] = True
        elif index in linked:
            # 仮の読み方で、世界の回転の軸がどの標本でも主な骨と平行（同じ面の中で回るリンク）。逆の順では平行にならない
            record["confirmed_by"] = "parallel_axis_inverted" if index in inverted else "parallel_axis"
        elif index in solved:
            # 両端の付け先から解いた（記録の版 13）。link_kind：axis（閉じた姿勢で骨の軸の先にある骨の位置）・pin（腕の
            # メッシュが通る骨の位置）・contact（腕の遠い端が触れる部品の面）・chain（2 本の腕の膝を解く）・telescope（互いを指す
            # 2 本の筒）。link_length_error_m：開け途中の標本での腕の長さの変化の最大（m）。link_clip_deg：塊の値の向きとの差の最大
            info = solved[index]
            record["confirmed_by"] = "linkage"
            record["link_kind"] = info["kind"]
            record["link_target"] = info["target"]
            record["link_length_error_m"] = round(info["length_error"], 4)
            record["link_clip_deg"] = round(info["clip_degrees"], 2)
        elif index in order_free:
            # 塊の回転と閉じた姿勢の回転が交換でき、どちらの掛け方でも同じ（記録の版 10）
            record["confirmed_by"] = "order_free"
        elif index in aimed:
            # 仮の読み方で、骨が相手の骨（支柱のもう一端の付け先）をどの標本でも指し続ける（記録の版 8）
            record["confirmed_by"] = "aim"
            record["aim_target"] = aimed[index][0]
            record["aim_error_deg"] = round(aimed[index][1], 3)
        record["curve_glb"] = [
            _round(_glb_quat(row_to_quat((np.linalg.inv(rest_world[index]) @ world[index])[:3, :3])), 6)
            for world in curve_worlds]
        # 位置の曲線は、開ききった姿だけでなく開け途中のどこかで位置が動く骨にも書く（記録の版 16）。3617 SL63 のトランクの
        # ふたは開け途中に蝶番ごと約 10 cm 持ち上がり、開ききると元の蝶番の位置に戻る。前は開ききった姿の動きだけで決めて
        # いたので、ふたの持ち上がりがページに渡らず、持ち上がりを持つガス支柱だけが上がって、開け始めにふたの上へ突き出た
        if max(float(np.abs(world[index][3, :3] - pivot).max()) for world in curve_worlds) > CLOSED_METERS:
            record["curve_move_glb"] = [
                _round(((world[index][3, 0] - pivot[0]) * -1.0, world[index][3, 1] - pivot[1],
                        world[index][3, 2] - pivot[2]), 6) for world in curve_worlds]
        if index == main["index"]:
            main_axis = axis
            main_angle, main_move = angle, float(np.linalg.norm(move))
        records.append(record)
    # 鏡写しの写し（記録の版 17）：片側だけ車体から離れる双子の骨を、反対側の骨のメッシュの鏡写しで見せる。ずれた側の骨は
    # 開けている間は隠す（閉じた姿は今までどおり）
    mirror_copies: list[dict] = []
    if meshes is not None:
        mirror_copies, replaced = _mirror_copy_plan(records, tracks, meshes(), rest_world, curve_worlds, bones, parents,
                                                    main["index"], carried_names)
        for record in records:
            if record["bone"] in replaced:
                record["confirmed"] = False
                record["replaced_by_mirror"] = replaced[record["bone"]]
                record.setdefault("order_unconfirmed", "反対側の骨のメッシュの鏡写しで見せる（記録の版 17）")
        records.extend(copy["record"] for copy in mirror_copies)
    untrusted = sorted(bones[item["index"]].name for item in tracks
                       if not item["identity_rest"] and not item["still"] and item["index"] not in linked
                       and item["index"] not in aimed and item["index"] not in order_free and item["index"] not in solved
                       or item["index"] in penetrating)
    chain = {}
    for item in tracks:
        names, current = [], item["index"]
        while current >= 0:
            if current in animated:
                names.append(bones[current].name)
            current = parents[current]
        chain[item["name"]] = names
    motion = "rotation" if main_angle > OPEN_DEGREES else "translation"
    style = (_door_style(main_axis) if motion == "rotation" and event is not None and event.casefold().startswith("door")
             else None)
    return {
        "key": key,
        "event": event,
        "main_bone": main["name"],
        # rotation：蝶番で回して開く。translation：位置だけが動く（外して隠す・しまう。動く距離は open_move_*）
        "motion": motion,
        "move_meters": round(main_move, 4),
        "door_style": style,
        "samples": poses.samples,
        "rate": round(poses.rate, 6),
        "duration_seconds": round((poses.samples - 1) / poses.rate, 6),
        "clip_number": opening["number"],
        "bones": records,
        # 後処理（鏡写しの確かめ・主な面の骨）のための情報。build_open_parts が返す前に外す
        "_untrusted": untrusted,
        "_surfaces": sorted(bones[index].name for index in surfaces),
        "_chain": chain,
        # 鏡写しの写し（記録の版 17）：[{source: 元の骨, bone: 写しの骨}]。ページは元の骨に載るメッシュを X の鏡に写した
        # 写しを作り、写しの骨の値で動かす（開けている間だけ見せる）
        "mirror_copies": [{"source": copy["source"], "bone": copy["record"]["bone"]} for copy in mirror_copies],
    }


def _bone_stacks(parts: list[dict], openings: list[dict], bones, parents, bone_part: dict[str, str]) -> dict:
    """2 つ以上の部品（塊）の動きが重なる骨（記録の版 8）。骨 → [[部品, 値を使う動く骨], ...]（内側から外側の順）。

    部品ごとに、骨の一番近い動く祖先（自分を含む、その塊が動かす骨）を値の骨にする。2 つ以上の部品に値の骨があり、
    値の骨がどれも違い、内側の塊が外側の部品の値の骨を動かさない（同じ骨を 2 つの塊が動かさない）とき、骨の深い
    （内側の）部品から並べる。ページはこの順に
    動きを重ねる（内側の部品の動きを閉じた車の座標で掛け、外側の部品の動きを後に掛ける）。3616 AMG GT Black Series の
    ウイング（boneWing）はトランクのふた（boneTrunk）の子孫で、ウイングの塊は閉じたトランクの上での動き、トランクの塊は
    ふたの動き。ゲームでは骨格の親子で 2 つの動きが重なる（ウイングの骨の世界の動き＝トランクの動き∘ウイングの動き）。
    骨格の根（親の無い骨）を動かす塊は重ねない（全部の骨が重なってしまうため）。"""
    depth = []
    for index in range(len(parents)):
        level, current = 0, parents[index]
        while current >= 0:
            level, current = level + 1, parents[current]
        depth.append(level)
    tracked = []
    for part, opening in zip(parts, openings):
        indices = {item["index"] for item in opening["tracks"]}
        if any(parents[index] < 0 for index in indices):
            continue
        tracked.append((part["key"], indices))
    # 互いに排他の部品の組（片方が開いている間はもう片方を開けられない。記録の版 18）。同時には開かないので、同じ骨を動かして
    # いても、両方の層を重ねてよい（ページは進みが 0 の層を掛けない）
    event_key = {(part.get("event") or "").casefold(): part["key"] for part in parts if part.get("event")}
    exclusive: set[frozenset] = set()
    for part in parts:
        for name in part.get("requires_closed", []):
            other = event_key.get(name.casefold())
            if other and other != part["key"]:
                exclusive.add(frozenset((part["key"], other)))
    stacks: dict[str, list[list[str]]] = {}
    for index, bone in enumerate(bones):
        layers = []
        for key, indices in tracked:
            current = index
            while current >= 0 and current not in indices:
                current = parents[current]
            if current >= 0:
                layers.append((depth[current], current, key))
        # 同じ骨を 2 つ以上の塊が動かす（同じイベントの別の塊。3617 SL63 のウイングは wing と clip13 の両方が boneWing を
        # 動かす）ときは、骨の部品（bone_part）の塊を残して 1 つの層にする（記録の版 15。前は重ねずに、トランクを開けると
        # ウイングがふたに付いて来ず消えて見えた）
        # 互いに排他の部品が同じ骨を動かすときは、両方の層を残す（記録の版 18。2242 AMG GT S のウイングの腕はトランクの塊と
        # ウイングの塊の両方が動かし、骨の部品はトランクなので、ウイングを開けても腕がトランクの値のまま動かなかった）
        owner = bone_part.get(bone.name)
        kept: dict[int, tuple] = {}
        extra: list[tuple] = []
        for layer in layers:
            current = layer[1]
            if current in kept and frozenset((kept[current][2], layer[2])) in exclusive:
                extra.append(layer)
            elif current not in kept or layer[2] == owner:
                kept[current] = layer
        layers = list(kept.values()) + extra
        if len(layers) < 2:
            continue
        if bone.name in bone_part and bone_part[bone.name] not in {key for *_rest, key in layers}:
            continue
        layers.sort(key=lambda layer: -layer[0])
        # 内側の塊が外側の部品の骨も動かすなら、2 つの動きは別々に重ねられない（今までどおり bone_part の部品だけ）
        indices_of = dict(tracked)
        if any(outer in indices_of[inner_key] and frozenset((inner_key, outer_key)) not in exclusive
               for position, (_depth, _current, inner_key) in enumerate(layers)
               for _outer_depth, outer, outer_key in layers[position + 1:]):
            continue
        stacks[bone.name] = [[key, bones[current].name] for _depth, current, key in layers]
    return dict(sorted(stacks.items()))


def _aim_targets(tracks, poses, rest_local, rest_world, parents, bones, animated, linked, inverted) -> dict[int, tuple]:
    """確かめていない骨（支柱・ダンパー・ヒンジ）のうち、仮の読み方の世界の動きで、骨格のほかの骨（相手：支柱のもう一端の
    付け先）をどの標本でも指し続ける骨（記録の版 8）。戻り値：骨の番号 → (相手の骨の名前, 一番大きい向きの差（°）)。

    ゲームの支柱は、一端をふた側、もう一端を車体側に付け、両端を向き合わせる（狙う）作りで、塊にはその結果の回転が入って
    いる。よって、仮の読み方で骨が相手を指し続ければ、その読み方は正しい（3960 Vivio のハッチの支柱は差 0.00°、逆の順では
    16〜46° ずれる）。相手は次を満たす骨のうち、一番よく指す物：
    - 自分の子孫でなく、自分と一緒に固く動かない（相手との相対の位置が 2 mm より変わる）。
    - 閉じた姿勢で 2 cm〜AIM_REACH_METERS 離れている。
    - 自分の親の動きだけでは向きが合わない（向きを保つには自分の回転が AIM_TURN_DEGREES 以上要る）。
    差が AIM_STRICT_DEGREES 以下か、AIM_DEGREES 以下で相手も自分を一番よく指す（互いに狙う 2 本）なら確かめた物とする。"""
    candidates = [item for item in tracks
                  if not item["identity_rest"] and not item["still"] and item["index"] not in linked]
    if not candidates:
        return {}
    count = len(parents)
    step = max(1, poses.samples // AIM_SAMPLES)
    samples = sorted(set(range(0, poses.samples, step)) | {poses.samples - 1})
    worlds = []
    for sample in samples:
        local = list(rest_local)
        for index, item in animated.items():
            values = poses.values[sample][item["track"]]
            clip = quat_to_row(values[:4])
            if index in inverted:
                clip = clip.T
            matrix = rest_local[index].copy()
            matrix[:3, :3] = clip if item["identity_rest"] else clip @ rest_local[index][:3, :3]
            matrix[3, :3] = rest_local[index][3, :3] + np.asarray(values[4:7], dtype=np.float64)
            local[index] = matrix
        worlds.append(_world(local, parents))
    positions = np.array([[world[index][3, :3] for index in range(count)] for world in worlds])  # 標本・骨・xyz
    rest_positions = np.array([rest_world[index][3, :3] for index in range(count)])
    children: dict[int, list[int]] = {}
    for index, parent in enumerate(parents):
        children.setdefault(parent, []).append(index)
    found: dict[int, tuple] = {}
    for item in candidates:
        index = item["index"]
        excluded = {index}
        stack = list(children.get(index, []))
        while stack:
            current = stack.pop()
            excluded.add(current)
            stack.extend(children.get(current, []))
        rest_inverse = np.linalg.inv(rest_world[index][:3, :3])
        parent = parents[index]
        offsets = rest_positions - rest_positions[index]
        reach = np.linalg.norm(offsets, axis=1)
        mask = (reach >= 0.02) & (reach <= AIM_REACH_METERS)
        mask[list(excluded)] = False
        if not mask.any():
            continue
        others = np.nonzero(mask)[0]
        base = offsets[others]  # 閉じた姿勢の向き（世界）
        local_dir = base @ rest_inverse  # 骨の座標の向き
        worst = np.zeros(len(others))
        need = np.zeros(len(others))
        drift = np.zeros(len(others))
        for world, at in zip(worlds, positions):
            rotation = world[index][:3, :3]
            want = at[others] - at[index]
            now = local_dir @ rotation
            worst = np.maximum(worst, _vector_degrees(now, want))
            carrier = (np.linalg.inv(rest_world[parent][:3, :3]) @ world[parent][:3, :3]) if parent >= 0 else np.eye(3)
            need = np.maximum(need, _vector_degrees(base @ carrier, want))
            relative = want @ np.linalg.inv(rotation)
            drift = np.maximum(drift, np.linalg.norm(relative - base @ rest_inverse, axis=1))
        ok = (worst <= AIM_DEGREES) & (need >= AIM_TURN_DEGREES) & (drift > AIM_RIGID_METERS)
        if ok.any():
            best = int(np.argmin(np.where(ok, worst, np.inf)))
            found[index] = (int(others[best]), float(worst[best]))
    # ほぼ正確に指す（AIM_STRICT_DEGREES 以下）か、2 本が互いを指し合う（支柱の 2 本の筒）ときだけ確かめた物にする。
    # 離れた骨（ワイパー・ホイールの軸）をたまたま 1〜2° で指す組を除く。互いの判定では、相手と同じ所（AIM_SAME_METERS 以内）に
    # ある骨も相手とみなす（4354 XJS のボンネットの支柱は、相手の筒の骨と、その筒を載せる骨がほぼ同じ所にある）
    def near(a: int, b: int) -> bool:
        return float(np.linalg.norm(rest_positions[a] - rest_positions[b])) <= AIM_SAME_METERS

    def mutual(index: int, target: int) -> bool:
        return any(near(other, target) and near(back, index) for other, (back, _error) in found.items() if other != index)
    return {index: (bones[target].name, error) for index, (target, error) in found.items()
            if error <= AIM_STRICT_DEGREES or mutual(index, target)}


def _swing_row(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """向き a を向き b へ一番小さく回す回転（行ベクトルの形、v' = v @ S）。a・b は長さ 1。"""
    v = np.cross(a, b)
    c = float(a @ b)
    if c < -0.999999:
        other = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        axis = np.cross(a, other)
        axis /= np.linalg.norm(axis)
        column = 2.0 * np.outer(axis, axis) - np.eye(3)
        return column.T
    skew = np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])
    column = np.eye(3) + skew + skew @ skew / (1.0 + c)
    return column.T


def _axis_row(axis: np.ndarray, angle: float) -> np.ndarray:
    """向き axis（長さ 1）の回りに angle（ラジアン、右ねじ）回す回転（行ベクトルの形）。"""
    x, y, z = (float(v) for v in axis)
    c, s = math.cos(angle), math.sin(angle)
    column = np.array([
        [c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
        [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
        [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])
    return column.T


def _solve_linkages(tracks, animated, poses, rest_local, rest_world, parents, bones, inverted, trusted: set[int],
                    meshes: list, main_index: int) -> dict[int, dict]:
    """確かめられない骨（4 節リンクの腕・ヒンジ・ウイングの腕・支柱）を、両端の付け先から解く（記録の版 13）。

    ゲームの腕・支柱は、一端を親の骨（蝶番）に、もう一端をほかの部品（ふた・車体・もう 1 本の腕）に付けた作り。両端の
    付け先の動きが分かれば（確かめた骨・解いた骨に載る）、腕の向きは決まる。塊の値の向きは使わず、付け先を結ぶ向きへ
    回す（腕の軸の回りのねじれは親の骨のまま）。決め方：
    - 近い端：骨の位置（蝶番）。親の骨の動き（確かめた物か解いた物）で動く。
    - 遠い端の付け先（閉じた姿勢で決める。相手は自分・自分の子孫・親と固く一緒に動く骨でない）：
      axis：骨の軸（±x・±y・±z）の先 LINK_AXIS_DEGREES 以内にある骨の位置（支柱の相手の付け先）。
      pin：腕のメッシュが LINK_CONTACT_METERS 以内を通る骨の位置（ピンで留まる所。腕の蝶番から 2 cm 以上）。
      contact：腕の遠い端（骨の回る軸に直角な面で蝶番から一番遠い所）が LINK_CONTACT_METERS 以内で触れる部品の面
      （その面を載せる骨と一緒に動く点）。
      chain：子の腕（膝）が付け先を持つときは、膝を 2 本の腕の長さの円の交わりで解く（同じ面の中の 2 本の腕）。
    - 確かめ（全部の標本）：固い腕は、両端の間の長さの変化が LINK_LENGTH_METERS 以下（遠い端が付け先から 1 cm 以内）。
      互いの軸の先にある 2 本の筒（telescope）は、長さが変わってよいが、2 本の筒のメッシュの長さの和を超えて離れない。
      膝は、2 本の腕で届き（LINK_LENGTH_METERS の余裕）、付け先が腕の面から LINK_PLANE_METERS 以内。
    - 候補が 2 つ以上なら、塊の値の向き（今の読み方）との差の一番小さい物を使う（付け先の選び方だけに使う）。
    戻り値：骨の番号 → {kind, target, length_error, clip_degrees, worlds（標本ごとの世界の行列）}。"""
    count = len(parents)
    samples = poses.samples
    names = [bone.name for bone in bones]
    index_of = {name: index for index, name in enumerate(names)}
    children: dict[int, list[int]] = {}
    for index, parent in enumerate(parents):
        children.setdefault(parent, []).append(index)
    depth = []
    for index in range(count):
        level, current = 0, parents[index]
        while current >= 0:
            level, current = level + 1, parents[current]
        depth.append(level)
    points_of: dict[int, list[np.ndarray]] = {}
    for name, points, mesh_name in meshes:
        if name in index_of and mesh_name.strip().casefold() != "shadow" and len(points):
            points_of.setdefault(index_of[name], []).append(np.asarray(points, dtype=np.float64))
    mesh_points = {index: np.vstack(items) for index, items in points_of.items()}
    untrusted = sorted((index for index in animated if index not in trusted), key=lambda index: depth[index])
    if not untrusted:
        return {}
    solved: dict[int, dict] = {}

    def clip_local(index: int, sample: int) -> np.ndarray:
        local = rest_local[index].copy()
        item = animated.get(index)
        if item is not None:
            values = poses.values[sample][item["track"]]
            clip = quat_to_row(values[:4])
            if index in inverted:
                clip = clip.T
            local[:3, :3] = clip if item["identity_rest"] else clip @ rest_local[index][:3, :3]
            local[3, :3] = rest_local[index][3, :3] + np.asarray(values[4:7], dtype=np.float64)
        return local

    caches: list[dict[int, np.ndarray]] = [{} for _ in range(samples)]

    def world(index: int, sample: int) -> np.ndarray:
        cache = caches[sample]
        if index in cache:
            return cache[index]
        if index in solved:
            value = solved[index]["worlds"][sample]
        else:
            parent = parents[index]
            local = clip_local(index, sample)
            value = local if parent < 0 else local @ world(parent, sample)
        cache[index] = value
        return value

    inverse_rest = [np.linalg.inv(matrix) for matrix in rest_world]

    def delta(index: int, sample: int) -> np.ndarray:
        return inverse_rest[index] @ world(index, sample)

    def known(index: int) -> bool:
        """骨（と祖先）の動きが確かめた物か解いた物だけか。"""
        while index >= 0:
            if index in animated and index not in trusted and index not in solved:
                return False
            index = parents[index]
        return True

    descendants_cache: dict[int, set[int]] = {}

    def descendants(index: int) -> set[int]:
        if index not in descendants_cache:
            found, stack = {index}, list(children.get(index, []))
            while stack:
                current = stack.pop()
                found.add(current)
                stack.extend(children.get(current, []))
            descendants_cache[index] = found
        return descendants_cache[index]

    memo: dict[tuple, object] = {}

    def same_motion(a: int, b: int) -> bool:
        """a と b が全部の標本で固く一緒に動くか（相手にならない）。"""
        key = ("same", min(a, b), max(a, b), len(solved))
        if key not in memo:
            memo[key] = _same_motion(a, b)
        return memo[key]  # type: ignore[return-value]

    def _same_motion(a: int, b: int) -> bool:
        for sample in range(samples):
            da, db = delta(a, sample), delta(b, sample)
            if (_angle_degrees(da[:3, :3].T @ db[:3, :3]) > 0.5
                    or float(np.linalg.norm(da[3, :3] - db[3, :3])) > 0.002):
                return False
        return True

    def pivot_at(index: int, sample: int) -> np.ndarray:
        """骨の位置（蝶番）。骨自身の回転によらない（親の動きと塊の位置の動き）。"""
        parent = parents[index]
        local = clip_local(index, sample)
        if parent < 0:
            return local[3, :3]
        return (np.append(local[3, :3], 1.0) @ world(parent, sample))[:3]

    def hinge_axis(index: int) -> np.ndarray:
        """骨が親に対して回る軸（世界、閉じた姿勢）。塊がほとんど回さない骨は主な骨の軸。"""
        best, axis = 0.0, None
        parent = parents[index]
        for sample in range(samples):
            local = clip_local(index, sample)[:3, :3]
            relative = np.linalg.inv(rest_local[index][:3, :3]) @ local
            turn_axis, angle = _axis_angle(relative)
            if angle > best:
                best = angle
                # relative は親の骨の座標での回転。その軸を閉じた姿勢の世界の向きにする（行の形：v_world = v_parent @ R）
                axis = np.asarray(turn_axis) @ (rest_world[parent][:3, :3] if parent >= 0 else np.eye(3))
        if axis is None or best < 1.0:
            axis_main, angle_main = _axis_angle(delta(main_index, samples - 1)[:3, :3])
            axis = np.asarray(axis_main) if angle_main > 1.0 else np.array([1.0, 0.0, 0.0])
        return axis / max(float(np.linalg.norm(axis)), 1e-12)

    def far_end(index: int, axis: np.ndarray):
        """腕の遠い端（回る軸に直角な面で蝶番から一番遠い頂点の集まり）の中心と、その頂点。"""
        points = mesh_points.get(index)
        if points is None or len(points) < 3:
            return None
        pivot = rest_world[index][3, :3]
        offset = points - pivot
        flat = offset - np.outer(offset @ axis, axis)
        reach = np.linalg.norm(flat, axis=1)
        if float(reach.max()) < LINK_MIN_REACH:
            return None
        far = points[reach >= float(reach.max()) - LINK_CONTACT_METERS]
        return far.mean(axis=0), far

    def target_candidates(x: int, axis: np.ndarray) -> list[tuple]:
        """(種類, 相手の骨, 閉じた姿勢の点, 点の動き方) の候補。点の動き方：'pivot'（相手の骨の位置）・'body'（相手と一緒に動く点）。"""
        found = []
        own = descendants(x)
        parent = parents[x]
        pivot = rest_world[x][3, :3]
        rotation = rest_world[x][:3, :3]
        positions = np.array([rest_world[index][3, :3] for index in range(count)])
        offsets = positions - pivot
        reach = np.linalg.norm(offsets, axis=1)
        for other in range(count):
            if other in own or reach[other] < LINK_MIN_REACH or reach[other] > AIM_REACH_METERS:
                continue
            if parents[other] >= 0 and not known(parents[other]):
                continue
            direction = offsets[other] / reach[other]
            if any(abs(float(direction @ rotation[row])) >= math.cos(math.radians(LINK_AXIS_DEGREES)) for row in range(3)):
                # 回る軸の向きにある骨は向きを決めない（左右の蝶番どうしなど）
                if abs(float(direction @ axis)) < LINK_AXIS_COSINE_LIMIT:
                    found.append(("axis", other, positions[other], "pivot"))
        points = mesh_points.get(x)
        if points is not None:
            for other in range(count):
                if other in own or reach[other] < LINK_MIN_REACH:
                    continue
                if parents[other] >= 0 and not known(parents[other]):
                    continue
                if float(np.linalg.norm(points - positions[other], axis=1).min()) <= LINK_CONTACT_METERS:
                    if abs(float(offsets[other] @ axis)) / reach[other] < LINK_AXIS_COSINE_LIMIT:
                        found.append(("pin", other, positions[other], "pivot"))
        end = far_end(x, axis)
        if end is not None:
            center, far = end
            along_far = (far - pivot) @ axis
            low, high = float(along_far.min()), float(along_far.max())
            center_flat = (center - pivot) - ((center - pivot) @ axis) * axis
            for other, points_other in mesh_points.items():
                if other in own or not known(other):
                    continue
                offset = points_other - pivot
                along = offset @ axis
                flat = offset - np.outer(along, axis)
                near = ((np.linalg.norm(flat - center_flat, axis=1) <= LINK_CONTACT_METERS)
                        & (along >= low - LINK_CONTACT_METERS) & (along <= high + LINK_CONTACT_METERS))
                if near.any():
                    found.append(("contact", other, center, "body"))
        # 相手は、親と固く一緒に動く物（腕が親に対して動かない）でないこと。骨の位置を付け先にするときは、その位置が親に対して
        # 動くこと（位置が親と一緒に動く骨を指すだけでは、腕は親に対して動かない）
        def moves(item) -> bool:
            if parent < 0:
                return True
            if item[3] == "body":
                return not same_motion(item[1], parent)
            inverse = np.linalg.inv(rest_world[parent])
            return any(float(np.linalg.norm((np.append(pivot_at(item[1], sample), 1.0) @ np.linalg.inv(world(parent, sample)))[:3]
                                            - (np.append(item[2], 1.0) @ inverse)[:3])) > LINK_MOVE_METERS
                       for sample in range(samples))
        found = [item for item in found if moves(item)]
        # joint：塊の値で腕の遠い側の頂点がほかの部品と LINK_NEAR_METERS 以内で一緒に動く所（閉じた姿勢で触れていなくてよい）
        for error, other, point, _worlds in clip_joints(x):
            if error <= LINK_NEAR_METERS:
                found.append(("joint", other, point, "body"))
        return found

    def target_at(candidate, sample: int) -> np.ndarray:
        _kind, other, point, how = candidate
        if how == "pivot":
            return pivot_at(other, sample)
        return (np.append(point, 1.0) @ delta(other, sample))[:3]

    def carried_axis(x: int, axis0: np.ndarray, sample: int) -> np.ndarray:
        """閉じた姿勢の世界の向き axis0 を、親の骨の動きで回した向き。"""
        parent = parents[x]
        if parent < 0:
            return axis0
        turn = np.linalg.inv(rest_world[parent][:3, :3]) @ world(parent, sample)[:3, :3]
        return axis0 @ turn

    def aim_worlds(x: int, end0: np.ndarray, ends: list[np.ndarray],
                   hinge: np.ndarray | None) -> tuple[list[np.ndarray], float]:
        """骨 x を、閉じた姿勢の点 end0 が標本ごとの点 ends の向きになるように回した世界の行列と、塊の値の向きとの差（°）。
        hinge（閉じた姿勢の世界の向き）があれば、親の動きで回した hinge の回りだけで回す（腕の幅が広くても横に傾かない）。
        無ければ一番小さく回す（細い支柱）。"""
        parent = parents[x]
        pivot0 = rest_world[x][3, :3]
        rest_direction = end0 - pivot0
        inverse_rest = np.linalg.inv(rest_world[x][:3, :3])
        result, clip_degrees = [], 0.0
        for sample in range(samples):
            local = clip_local(x, sample)
            parent_world = world(parent, sample) if parent >= 0 else np.eye(4)
            carried = rest_local[x][:3, :3] @ parent_world[:3, :3]
            pivot = (np.append(local[3, :3], 1.0) @ parent_world)[:3]
            have = (rest_direction @ inverse_rest) @ carried
            want = ends[sample] - pivot
            if hinge is None:
                turn = _swing_row(have / np.linalg.norm(have), want / max(float(np.linalg.norm(want)), 1e-12))
            else:
                normal = carried_axis(x, hinge, sample)
                flat_have = have - (have @ normal) * normal
                flat_want = want - (want @ normal) * normal
                angle = math.atan2(float(normal @ np.cross(flat_have, flat_want)), float(flat_have @ flat_want))
                turn = _axis_row(normal, angle)
            matrix = np.eye(4)
            matrix[:3, :3] = carried @ turn
            matrix[3, :3] = pivot
            result.append(matrix)
            clip_world = local @ parent_world
            clip_direction = (rest_direction @ inverse_rest) @ clip_world[:3, :3]
            clip_degrees = max(clip_degrees, float(_vector_degrees(clip_direction[None, :], want[None, :])[0]))
        return result, clip_degrees

    def end_error(x: int, worlds: list[np.ndarray], candidate, far: np.ndarray | None) -> float:
        """解いた腕の遠い端と付け先の距離の、全部の標本での最大（m）。部品の面に触れる付け先は、触れている頂点を全部比べる。"""
        _kind, other, point, how = candidate
        inverse = np.linalg.inv(rest_world[x])
        error = 0.0
        for sample, matrix in enumerate(worlds):
            moved = (np.append(point, 1.0) @ inverse @ matrix)[:3]
            error = max(error, float(np.linalg.norm(moved - target_at(candidate, sample))))
            if how == "body" and far is not None and _kind != "joint":
                rows = np.c_[far, np.ones(len(far))]
                mine = (rows @ inverse @ matrix)[:, :3]
                theirs = (rows @ delta(other, sample))[:, :3]
                error = max(error, float(np.linalg.norm(mine - theirs, axis=1).max()))
        return error

    def extent(index: int, direction: np.ndarray) -> float:
        points = mesh_points.get(index)
        if points is None:
            return 0.0
        return float(np.max((points - rest_world[index][3, :3]) @ direction))

    def width(index: int, axis: np.ndarray) -> float:
        points = mesh_points.get(index)
        if points is None:
            return 0.0
        along = points @ axis
        return float(along.max() - along.min())

    def try_single(x: int) -> dict | None:
        axis = hinge_axis(x)
        end = far_end(x, axis)
        far = end[1] if end is not None else None
        best = None
        for candidate in target_candidates(x, axis):
            kind, other, point, _how = candidate
            pivot0 = rest_world[x][3, :3]
            length0 = float(np.linalg.norm(point - pivot0))
            if length0 < LINK_MIN_REACH:
                continue
            ends = [target_at(candidate, sample) for sample in range(samples)]
            found = None
            # 固い腕：蝶番の軸の回りだけで回して、遠い端が付け先から LINK_LENGTH_METERS 以内か。細い支柱は向きを自由に
            hinges = [axis] + ([None] if width(x, axis) <= LINK_NARROW_METERS else [])
            for hinge in hinges:
                worlds, clip_degrees = aim_worlds(x, point, ends, hinge)
                error = end_error(x, worlds, candidate, far)
                if error <= LINK_LENGTH_METERS:
                    found = {"kind": kind, "target": names[other], "length_error": error,
                             "clip_degrees": clip_degrees, "worlds": worlds}
                    break
            if found is None and kind == "axis" and other in animated:
                # 互いの軸の先にある 2 本の筒（伸び縮みする支柱）：相手も自分の位置を軸の先に持つ。2 本の筒の長さの和より
                # 離れない
                back = rest_world[x][3, :3] - rest_world[other][3, :3]
                back_length = float(np.linalg.norm(back))
                if any(abs(float(back @ rest_world[other][row, :3])) / back_length
                       >= math.cos(math.radians(LINK_AXIS_DEGREES)) for row in range(3)):
                    direction = (point - pivot0) / length0
                    reach = extent(x, direction) + extent(other, -direction)
                    pivots = [pivot_at(x, sample) for sample in range(samples)]
                    longest = max(float(np.linalg.norm(e - q)) for e, q in zip(ends, pivots))
                    if reach > 0 and longest <= reach + LINK_CONTACT_METERS:
                        worlds, clip_degrees = aim_worlds(x, point, ends, None)
                        found = {"kind": "telescope", "target": names[other], "length_error": 0.0,
                                 "clip_degrees": clip_degrees, "worlds": worlds}
            if found is not None and found["clip_degrees"] > LINK_CLIP_DEGREES:
                found = None
            if found is not None and (best is None or found["clip_degrees"] < best["clip_degrees"]):
                best = found
        return best

    def try_chain(x: int) -> dict[int, dict] | None:
        """x とその子の腕 c（膝）を、c の付け先から解く（2 本の腕が同じ面の中で動く物）。"""
        kids = [child for child in children.get(x, []) if child in animated and child not in trusted]
        if len(kids) != 1:
            return None
        c = kids[0]
        axis = hinge_axis(c)
        end = far_end(c, axis)
        far = end[1] if end is not None else None
        pivot0 = rest_world[x][3, :3]
        knee0 = rest_world[c][3, :3]
        first = float(np.linalg.norm(knee0 - pivot0))
        if first < LINK_MIN_REACH:
            return None
        best = None
        for candidate in target_candidates(c, axis):
            kind, other, point, _how = candidate
            if other in descendants(x):
                continue
            second = float(np.linalg.norm(point - knee0))
            normal0 = np.cross(knee0 - pivot0, point - knee0)
            if second < LINK_MIN_REACH or float(np.linalg.norm(normal0)) < 1e-4:
                continue
            normal0 /= np.linalg.norm(normal0)
            side0 = None
            knees, error = [], 0.0
            for sample in range(samples):
                normal = carried_axis(x, normal0, sample)
                pivot = pivot_at(x, sample)
                span = target_at(candidate, sample) - pivot
                error = max(error, abs(float(span @ normal)))
                span = span - (span @ normal) * normal
                distance = float(np.linalg.norm(span))
                if distance < 1e-6 or distance > first + second + LINK_LENGTH_METERS \
                        or distance < abs(first - second) - LINK_LENGTH_METERS:
                    error = math.inf
                    break
                along = (first * first - second * second + distance * distance) / (2 * distance)
                height = math.sqrt(max(first * first - along * along, 0.0))
                unit = span / distance
                across = np.cross(normal, unit)
                if side0 is None:
                    side0 = 1.0 if float((knee0 - pivot0) @ across) >= 0 else -1.0
                knees.append(pivot + along * unit + side0 * height * across)
            if error > LINK_PLANE_METERS:
                continue
            worlds_x, degrees_x = aim_worlds(x, knee0, knees, normal0)
            backup = solved.get(x)
            solved[x] = {"worlds": worlds_x}
            for cache in caches:
                cache.clear()
            ends = [target_at(candidate, sample) for sample in range(samples)]
            worlds_c, degrees_c = aim_worlds(c, point, ends, normal0)
            length_error = end_error(c, worlds_c, candidate, far)
            if backup is None:
                del solved[x]
            else:
                solved[x] = backup
            for cache in caches:
                cache.clear()
            if length_error > LINK_LENGTH_METERS:
                continue
            degrees = max(degrees_x, degrees_c)
            if degrees > LINK_CLIP_DEGREES:
                continue
            if best is None or degrees < best[0]:
                best = (degrees, {
                    x: {"kind": "chain", "target": names[c], "length_error": length_error, "clip_degrees": degrees_x,
                        "worlds": worlds_x},
                    c: {"kind": "chain", "target": names[other], "length_error": length_error,
                        "clip_degrees": degrees_c, "worlds": worlds_c}})
        return best[1] if best else None

    def clip_joints(x: int) -> list[tuple]:
        key = ("joints", x, len(solved))
        if key not in memo:
            memo[key] = _clip_joints(x)
        return memo[key]  # type: ignore[return-value]

    def _clip_joints(x: int) -> list[tuple]:
        """塊の値（今の読み方）で、腕の遠い側の頂点がほかの部品（確かめた骨）と一緒に動く度合い。相手ごとに
        (一番小さい差（m）, 相手の骨, その頂点（閉じた姿勢）, 塊の値の世界の行列)。同じ点を親と一緒に固く動かすと
        LINK_EFFECT_METERS より離れる頂点だけ（塊の回転が継ぎ目を保つのに効いている）。"""
        points = mesh_points.get(x)
        parent = parents[x]
        if points is None or len(points) < 3:
            return []
        axis = hinge_axis(x)
        pivot0 = rest_world[x][3, :3]
        offset = points - pivot0
        reach = np.linalg.norm(offset - np.outer(offset @ axis, axis), axis=1)
        if float(reach.max()) < LINK_MIN_REACH:
            return []
        far = points[reach >= 0.5 * float(reach.max())]
        if len(far) > 400:
            far = far[np.linspace(0, len(far) - 1, 400).astype(int)]
        rows = np.c_[far, np.ones(len(far))]
        inverse = np.linalg.inv(rest_world[x])
        worlds = [clip_local(x, sample) @ (world(parent, sample) if parent >= 0 else np.eye(4)) for sample in range(samples)]
        mine = [(rows @ inverse @ matrix)[:, :3] for matrix in worlds]
        carried = [(rows @ delta(parent, sample))[:, :3] if parent >= 0 else far for sample in range(samples)]
        own = descendants(x)
        bodies = sorted({index for index in animated if index not in own} | {index for index in range(count) if parents[index] < 0})
        found = []
        for other in bodies:
            if not known(other) or (parent >= 0 and same_motion(other, parent)):
                continue
            theirs = [(rows @ delta(other, sample))[:, :3] for sample in range(samples)]
            error = np.zeros(len(far))
            effect = np.zeros(len(far))
            for sample in range(samples):
                error = np.maximum(error, np.linalg.norm(mine[sample] - theirs[sample], axis=1))
                effect = np.maximum(effect, np.linalg.norm(carried[sample] - theirs[sample], axis=1))
            usable = effect > LINK_EFFECT_METERS
            # 遠い側の全部の頂点が一緒に動く相手は、継ぎ目でなく同じ動きの部品（左右の同じ形の支柱など）
            if not usable.any() or float(error.max()) <= LINK_EFFECT_METERS:
                continue
            at = int(np.argmin(np.where(usable, error, np.inf)))
            # 継ぎ目の点（ピンの中心）を、塊の値の動きから最小二乗で求め直す（頂点は穴の縁にあり、中心から少しずれる）。
            # 同じ軸の回りの回転ではピンの軸の上の点はどれも同じなので、頂点の近くに寄せる
            gram = (LINK_PIN_PULL ** 2) * np.eye(3)
            right = (LINK_PIN_PULL ** 2) * far[at]
            pairs = []
            for sample in range(samples):
                mine_delta = inverse @ worlds[sample]
                theirs_delta = delta(other, sample)
                step = mine_delta[:3, :3] - theirs_delta[:3, :3]
                shift = mine_delta[3, :3] - theirs_delta[3, :3]
                pairs.append((step, shift))
                gram += step @ step.T
                right -= shift @ step.T
            pin = np.linalg.solve(gram, right)
            pin_error = max(float(np.linalg.norm(pin @ step + shift)) for step, shift in pairs)
            point, point_error = far[at], float(error[at])
            if pin_error < point_error and float(np.linalg.norm(pin - far[at])) <= LINK_NEAR_METERS:
                point, point_error = pin, pin_error
            # 選んだ点でも、親と一緒に固く動かすと相手から離れること（2 つの部品が同じ軸の回りに回るとき、軸の上の点は
            # どの部品とも一緒に動くので、継ぎ目の確かめにならない）
            row = np.append(point, 1.0)
            if parent >= 0 and max(float(np.linalg.norm((row @ delta(parent, sample))[:3] - (row @ delta(other, sample))[:3]))
                                   for sample in range(samples)) <= LINK_EFFECT_METERS:
                continue
            found.append((point_error, other, point, worlds))
        return sorted(found, key=lambda item: item[0])

    def try_clip(x: int, limit: float = LINK_LENGTH_METERS, kind: str = "clip_joint") -> dict | None:
        """塊の値のままで継ぎ目が limit 以内に保たれるなら、塊の値をそのまま使う。"""
        joints = clip_joints(x)
        if joints and joints[0][0] <= limit:
            error, other, _point, worlds = joints[0]
            return {"kind": kind, "target": names[other], "length_error": error, "clip_degrees": 0.0,
                    "worlds": worlds}
        return None

    mirror_matrix = np.diag([-1.0, 1.0, 1.0, 1.0])

    def mirror_motion(a: int, b: int) -> bool:
        """a の動きが、b の動きを X の鏡に写した物と全部の標本で同じか（0.5°・2 mm 以内）。"""
        for sample in range(samples):
            mine = delta(a, sample)
            theirs = mirror_matrix @ delta(b, sample) @ mirror_matrix
            if (_angle_degrees(mine[:3, :3].T @ theirs[:3, :3]) > 0.5
                    or float(np.linalg.norm(mine[3, :3] - theirs[3, :3])) > 0.002):
                return False
        return True

    def try_mirror(x: int) -> dict | None:
        """左右の反対側の同じ骨（双子）が確かめた物か解いた物なら、その動きを X の鏡に写して使う（記録の版 15）。
        双子は、閉じた姿勢の骨の位置が X の鏡で 1 cm 以内・メッシュの中心が鏡で 2 cm 以内の骨。親の動きが互いの鏡写しの
        ときだけ（ボンネット・トランクのように左右対称に動く部品）。3523 Supra GR・3891 Revuelto・765LT で、左右の片側だけが
        解けて、もう片側が開けている間に消えていた（利用者の確かめ）。"""
        parent = parents[x]
        if parent < 0:
            return None
        pivot = rest_world[x][3, :3] * np.array([-1.0, 1.0, 1.0])
        mine_points = mesh_points.get(x)
        for y in animated:
            if y == x or (y not in solved and y not in trusted) or parents[y] < 0:
                continue
            if float(np.linalg.norm(rest_world[y][3, :3] - pivot)) > 0.01:
                continue
            theirs_points = mesh_points.get(y)
            if mine_points is not None and theirs_points is not None:
                center = mine_points.mean(axis=0) * np.array([-1.0, 1.0, 1.0])
                if float(np.linalg.norm(center - theirs_points.mean(axis=0))) > 0.02:
                    continue
            if not known(y) or not mirror_motion(parent, parents[y]):
                continue
            worlds = [rest_world[x] @ (mirror_matrix @ delta(y, sample) @ mirror_matrix) for sample in range(samples)]
            source = solved.get(y, {})
            return {"kind": "mirror", "target": names[y], "length_error": float(source.get("length_error", 0.0)),
                    "clip_degrees": float(source.get("clip_degrees", 0.0)), "worlds": worlds}
        return None

    # 先に 1 cm の確かめと解き方だけで回し、進まなくなってから 2 cm の段（clip_near）も使う
    for allow_near in (False, True):
        progress = True
        while progress:
            progress = False
            for x in untrusted:
                if x in solved or (parents[x] >= 0 and not known(parents[x])):
                    continue
                result = try_clip(x) or try_single(x)
                found = {x: result} if result is not None else try_chain(x)
                if not found:
                    twin = try_mirror(x)
                    found = {x: twin} if twin is not None else None
                if not found and allow_near:
                    # 解けなくても、塊の値のままで継ぎ目が LINK_CLIP_NEAR_METERS 以内に保たれる骨は、塊の値をそのまま使う
                    # （記録の版 15。ゲームも塊の値で動かすので同じ見え方になる。4 節リンクのヒンジはピンの位置が 1〜2 cm
                    # ずれた作りが多い。3523 Supra GR のボンネットの上のヒンジは 3.9〜4.1 cm）
                    near = try_clip(x, LINK_CLIP_NEAR_METERS, "clip_near")
                    found = {x: near} if near is not None else None
                if found:
                    solved.update(found)
                    for cache in caches:
                        cache.clear()
                    progress = True
    # 台と縦の腕（記録の版 17）：主な骨（ウイング）の子に、面を載せる台と、2 本続きで閉じた姿の先が台に触れる腕があるとき、
    # 腕は閉じた姿の向きのまま付け根と一緒に動かし、台は腕の先に付けたまま傾けずに動かす（kind pedestal）。2242 AMG GT S の
    # ウイングは、台（溝の中の足）がウイングと一緒に 41.5° 傾いて後ろへ 15 cm 動き、腕（約 9.5 cm）では届かず、腕が横に
    # 向いて車体とウイングがつながって見えなかった（利用者の確かめ。ゲームでは腕が縦に立つ）
    solved.update(_pedestal_arms(animated, trusted, mesh_points, rest_world, parents, children, names, samples, world,
                                 main_index))
    for cache in caches:
        cache.clear()
    # 2 本の筒（telescope）は相手の筒も動かせるときだけ使う（片方だけ見えると、筒が宙に浮いて見える）。外した骨の上で
    # 解いた骨も外す
    changed = True
    while changed:
        changed = False
        for x in list(solved):
            info = solved[x]
            partner = index_of.get(info.get("target", ""), -1)
            lost_partner = info.get("kind") == "telescope" and partner in animated and partner not in trusted                 and partner not in solved
            if lost_partner or (parents[x] >= 0 and not known(parents[x])):
                del solved[x]
                changed = True
        if changed:
            for cache in caches:
                cache.clear()
    return solved


def _pedestal_arms(animated, trusted, mesh_points, rest_world, parents, children, names, samples, world,
                   main_index: int) -> dict[int, dict]:
    """台と縦の腕（記録の版 17）。主な骨の子の動く骨 B（面を載せる台）と、主な骨の子の動く骨 a で子の動く骨 c を 1 本だけ
    持ち、閉じた姿で c のメッシュが B のメッシュに PEDESTAL_TOUCH_METERS 以内で触れ、今の動きで開けると
    PEDESTAL_APART_METERS より離れる物（腕の組）があるとき：
    a と c は閉じた姿の向きのまま、a の付け根（主な骨と一緒に動く位置）の動きだけ平行に動かす。B は、B に一番近い腕の組の
    動きで平行に動かす（傾けない）。戻り値：骨の番号 → 解いた骨の値（kind pedestal）。"""
    found: dict[int, dict] = {}
    kids = [index for index in children.get(main_index, []) if index in animated]
    for base in kids:
        if base not in trusted or base not in mesh_points:
            continue
        base_points = mesh_points[base]
        arms = []
        for arm in kids:
            if arm == base:
                continue
            lower = [index for index in children.get(arm, []) if index in animated]
            if len(lower) != 1 or lower[0] not in mesh_points:
                continue
            tip = lower[0]
            tip_points = mesh_points[tip]
            touch = min(float(np.linalg.norm(base_points - point, axis=1).min()) for point in tip_points)
            if touch > PEDESTAL_TOUCH_METERS:
                continue
            # 今の動き（塊の値・解いた値）で開けると、腕の先と台が PEDESTAL_APART_METERS より離れる組だけ
            last = samples - 1
            tip_now = (np.c_[tip_points, np.ones(len(tip_points))] @ np.linalg.inv(rest_world[tip]) @ world(tip, last))[:, :3]
            base_now = (np.c_[base_points, np.ones(len(base_points))] @ np.linalg.inv(rest_world[base])
                        @ world(base, last))[:, :3]
            apart = min(float(np.linalg.norm(base_now - point, axis=1).min()) for point in tip_now)
            if apart > PEDESTAL_APART_METERS:
                arms.append((touch, arm, tip))
        if not arms:
            continue
        arms.sort()

        def shift(arm: int, sample: int) -> np.ndarray:
            # a の付け根は主な骨と一緒に動く（a の閉じた姿の位置を主な骨の動きで運ぶ）
            moved = np.append(rest_world[arm][3, :3], 1.0) @ np.linalg.inv(rest_world[main_index]) @ world(main_index, sample)
            return moved[:3] - rest_world[arm][3, :3]

        def translated(index: int, arm: int) -> list[np.ndarray]:
            out = []
            for sample in range(samples):
                matrix = rest_world[index].copy()
                matrix[3, :3] += shift(arm, sample)
                out.append(matrix)
            return out
        for _touch, arm, tip in arms:
            for index in (arm, tip):
                found[index] = {"kind": "pedestal", "target": names[base], "length_error": 0.0, "clip_degrees": 0.0,
                                "worlds": translated(index, arm)}
        found[base] = {"kind": "pedestal", "target": names[arms[0][1]], "length_error": 0.0, "clip_degrees": 0.0,
                       "worlds": translated(base, arms[0][1])}
    return found


def _sweep_box(part: dict, meshes: list) -> tuple[np.ndarray, np.ndarray] | None:
    """部品の動く骨に載る面の頂点が、開け途中に通る範囲の箱（車の座標、[下の角, 上の角]）。記録の値（curve_glb・
    curve_move_glb・pivot_glb）で動かす（記録の版 17）。主な骨の子孫は主な骨の値（bone_follow の骨はその値）。"""
    records = {record["bone"]: record for record in part["bones"] if not record.get("mirror_of")}
    follow = part.get("bone_follow") or {}
    main = next((record for record in part["bones"] if record["main"]), None)
    if main is None:
        return None
    flip = np.array([-1.0, 1.0, 1.0])
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    for name, points, mesh_name in meshes:
        if mesh_name.strip().casefold() == "shadow" or not len(points):
            continue
        record = records.get(name) or records.get(follow.get(name, ""))
        if record is None:
            continue
        glb = np.asarray(points, dtype=np.float64)[:: max(1, len(points) // 200)] * flip
        pivot = np.asarray(record["pivot_glb"])
        curve = record["curve_glb"]
        moves = record.get("curve_move_glb")
        for sample in range(0, len(curve), max(1, len(curve) // 8)):
            x, y, z, w = curve[sample]
            u = np.array([x, y, z])
            offset = glb - pivot
            turned = offset + 2.0 * np.cross(u, np.cross(u, offset) + w * offset)
            moved = (turned + pivot + (np.asarray(moves[sample]) if moves else 0.0)) * flip
            low, high = np.minimum(low, moved.min(axis=0)), np.maximum(high, moved.max(axis=0))
    if not np.all(np.isfinite(low)):
        return None
    return low, high


def _mirror_record(record: dict) -> dict:
    """骨の記録を X の鏡に写した写しの骨の記録（記録の版 17）。名前は元の名前＋MIRROR_COPY_SUFFIX。"""
    flip_car = np.array([-1.0, 1.0, 1.0])

    def quat(q):
        return _round((q[0], -q[1], -q[2], q[3]), 7)
    out = {
        "bone": record["bone"] + MIRROR_COPY_SUFFIX,
        "parent": record.get("parent"),
        "main": False,
        "confirmed": True,
        "confirmed_by": "mirror_copy",
        "mirror_of": record["bone"],
        "pivot_car": _round(np.asarray(record["pivot_car"]) * flip_car),
        "pivot_glb": _round(np.asarray(record["pivot_glb"]) * flip_car),
        "angle_deg": record["angle_deg"],
        "axis_car": _round(np.asarray(record["axis_car"]) * np.array([1.0, -1.0, -1.0])),
        "open_quaternion_car": quat(record["open_quaternion_car"]),
        "open_quaternion_glb": quat(record["open_quaternion_glb"]),
        "open_move_car": _round(np.asarray(record["open_move_car"]) * flip_car),
        "open_move_glb": _round(np.asarray(record["open_move_glb"]) * flip_car),
        "curve_glb": [quat(q) for q in record["curve_glb"]],
    }
    if "curve_move_glb" in record:
        out["curve_move_glb"] = [_round(np.asarray(m) * flip_car, 6) for m in record["curve_move_glb"]]
    return out


def _mirror_copy_plan(records, tracks, meshes, rest_world, curve_worlds, bones, parents, main_index,
                      carried_names) -> tuple[list[dict], dict[str, str]]:
    """鏡写しの写しにする骨を決める（記録の版 17）。戻り値：([{source, record}], {隠す骨: 写しの元の骨})。

    (1) 左右の双子の骨（閉じた位置が X の鏡で 1 cm 以内、どちらも確かめた骨）で、片側のメッシュは開け途中のどの標本でも
        車体（この塊で動かない骨に載る面）から MIRROR_CONTACT_METERS 以内に付いたまま、もう片側はそれより
        MIRROR_CONTACT_METERS 以上離れる物：離れる側を隠し、付いたままの側の写しを見せる（3523 Supra GR のボンネットの右の蝶番は、骨の値は左右で
        同じだがメッシュの置き方が違い、開けると車体から 1.8〜2.5 cm 離れて、外側の棒が左と逆に向いて見えた）。
    片側にしか無い支柱は写しを足さない（記録の版 18。3891 Revuelto のボンネットの支柱は左だけで、ゲームでも実車でも右は無い。
    利用者の確かめ）。"""
    by_name: dict[str, list[np.ndarray]] = {}
    for name, points, mesh_name in meshes:
        if mesh_name.strip().casefold() == "shadow" or not len(points):
            continue
        chunk = np.asarray(points, dtype=np.float64)
        by_name.setdefault(name, []).append(chunk)
    record_of = {record["bone"]: record for record in records}
    animated = {item["index"] for item in tracks}
    moving_names: set[str] = set()
    for index in animated:
        moving_names |= carried_names(index)
    root = next((index for index in range(len(bones)) if parents[index] < 0), None)
    static_names = (carried_names(root) if root is not None else set()) - moving_names
    static = [chunk for name in static_names for chunk in by_name.get(name, [])]
    static_points = np.vstack(static) if static else np.zeros((0, 3))
    flip = np.array([-1.0, 1.0, 1.0])

    def points_of(index: int) -> np.ndarray | None:
        chunks = [chunk for name in carried_names(index) for chunk in by_name.get(name, [])]
        if not chunks:
            return None
        points = np.vstack(chunks)
        if len(points) > MIRROR_SAMPLE_POINTS:
            points = points[np.linspace(0, len(points) - 1, MIRROR_SAMPLE_POINTS).astype(int)]
        return points

    def nearest(points: np.ndarray, pool: np.ndarray) -> np.ndarray:
        if not len(pool):
            return np.full(len(points), np.inf)
        return np.array([float(np.linalg.norm(pool - point, axis=1).min()) for point in points])

    def contact(index: int, points: np.ndarray) -> float:
        """開け途中の全部の標本で、メッシュと車体の面の一番近い距離の最大（m）。"""
        pivot = rest_world[index][3, :3]
        pool = static_points[np.linalg.norm(static_points - pivot, axis=1) <= MIRROR_REACH_METERS]
        if not len(pool):
            return np.inf
        rows = np.c_[points, np.ones(len(points))]
        inverse = np.linalg.inv(rest_world[index])
        worst = 0.0
        for world in curve_worlds:
            if index not in world:
                continue
            now = (rows @ inverse @ world[index])[:, :3]
            worst = max(worst, float(nearest(now, pool).min()))
        return worst

    copies: list[dict] = []
    replaced: dict[str, str] = {}
    # 支柱・腕・ヒンジの名前の骨だけ（ボンネットなどの板そのものは写さない）
    shown = [index for index in animated if index != main_index and record_of.get(bones[index].name, {}).get("confirmed")
             and _STRUT_NAME_RE.search(bones[index].name)]
    done: set[int] = set()
    # (1) 双子
    for x in shown:
        twin_pivot = rest_world[x][3, :3] * flip
        if abs(float(rest_world[x][3, 0])) < MIRROR_SIDE_METERS or x in done:
            continue
        twins = [y for y in shown if y != x and float(np.linalg.norm(rest_world[y][3, :3] - twin_pivot)) <= 0.01]
        if len(twins) != 1:
            continue
        y = twins[0]
        px, py = points_of(x), points_of(y)
        if px is None or py is None:
            continue
        cx, cy = contact(x, px), contact(y, py)
        done |= {x, y}
        if min(cx, cy) <= MIRROR_CONTACT_METERS and abs(cx - cy) >= MIRROR_CONTACT_METERS:
            good, bad = (x, y) if cx < cy else (y, x)
            source = record_of[bones[good].name]
            copies.append({"source": source["bone"], "record": _mirror_record(source)})
            replaced[bones[bad].name] = source["bone"]
    return copies, replaced


_NEIGHBOR_OFFSETS = np.array([(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)], dtype=np.int64)


class _CellTable:
    """升 (x, y) の集まり。升を 1 つの整数の符号にして並べ、番号（0 から）を searchsorted で引く。"""

    def __init__(self, cells: np.ndarray) -> None:
        self.codes = np.unique(self._encode(np.asarray(cells, dtype=np.int64).reshape(-1, 2)))

    @staticmethod
    def _encode(cells: np.ndarray) -> np.ndarray:
        # 升の番号は数百から数千の大きさなので、y を 32 ビットずらして足しても重ならない
        return cells[..., 0] * (1 << 32) + (cells[..., 1] + (1 << 31))

    def __len__(self) -> int:
        return len(self.codes)

    def find(self, cells: np.ndarray) -> np.ndarray:
        """升ごとの番号。無い升は -1。"""
        codes = self._encode(np.asarray(cells, dtype=np.int64))
        if not len(self.codes):
            return np.full(codes.shape, -1, dtype=np.int64)
        position = np.searchsorted(self.codes, codes)
        clipped = np.minimum(position, len(self.codes) - 1)
        return np.where(self.codes[clipped] == codes, clipped, -1)

    def neighbors(self, cells: np.ndarray) -> np.ndarray:
        """升ごとに、周りの 3×3 の升の番号（点の数×9。無い升は -1）。"""
        cells = np.asarray(cells, dtype=np.int64).reshape(-1, 2)
        return self.find(cells[:, None, :] + _NEIGHBOR_OFFSETS[None, :, :])

    def any_near(self, cells: np.ndarray) -> np.ndarray:
        """升ごとに、周りの 3×3 の升のどれかがこの集まりにあるか。"""
        return (self.neighbors(cells) >= 0).any(axis=1)


def _piercing_bones(shown: list[int], main_index: int, carried_names, meshes: list, rest_world, curve_worlds,
                    bones, moving: set[str] | None = None) -> dict[int, float]:
    """動かす支柱・腕のうち、開け途中のどの標本かで、ふた（主な骨とそれと一緒に動く骨に載る主な面）の外の面より
    LINK_PIERCE_METERS を超えて外へ出る骨（記録の版 15）。ふたの閉じた姿勢の座標で比べる。外の向きは、ふたが開くときに
    ふたの中心が動く向き。ふたの面の頂点を、外の向きに直角な面の LINK_PIERCE_CELL の升に分け、升ごとの一番外の高さより、
    閉じた姿勢では内にあった支柱の頂点が外へ出るかを見る（ふたの縁の升は比べない）。moving は、この塊が動かす骨に載る面の
    骨の名前（主な骨のほかのふた・ハッチ。車体の面の確かめで、その開口の升を使わない。記録の版 16。NIS Pao の上下に分かれた
    テールゲートでは、上のハッチに付く支柱がハッチの開口を通るのを車体の突き抜けと数えていた）。"""
    by_name: dict[str, list[np.ndarray]] = {}
    surface_by_name: dict[str, list[np.ndarray]] = {}
    everything = []
    for name, points, mesh_name in meshes:
        if mesh_name.strip().casefold() == "shadow" or not len(points):
            continue
        by_name.setdefault(name, []).append(np.asarray(points, dtype=np.float64))
        everything.append(np.asarray(points, dtype=np.float64))
        if _is_surface_mesh(mesh_name):
            surface_by_name.setdefault(name, []).append(np.asarray(points, dtype=np.float64))
    lid_names = carried_names(main_index)
    lid = [chunk for name in lid_names for chunk in surface_by_name.get(name, [])]
    if not lid or not everything:
        return {}
    lid_points = np.vstack(lid)
    if len(lid_points) < 50:
        return {}
    lid_center = lid_points.mean(axis=0)
    # 外の向き：ふたが開くときに動く向き（閉じた姿勢から開ききった姿勢へのふたの中心の動き）。上へ開くふたは上（と後ろ）、
    # ドアは横。面の形（後ろが立ったトランク）で決めると斜めになり、内と外を取り違えた
    last = curve_worlds[-1]
    if main_index not in last:
        return {}
    opened = (np.append(lid_center, 1.0) @ np.linalg.inv(rest_world[main_index]) @ last[main_index])[:3]
    outward = opened - lid_center
    if float(np.linalg.norm(outward)) < 0.05:
        return {}
    outward = outward / np.linalg.norm(outward)
    helper = np.array([1.0, 0.0, 0.0]) if abs(outward[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    first = np.cross(outward, helper)
    first /= np.linalg.norm(first)
    across = first, np.cross(outward, first)
    cell = LINK_PIERCE_CELL

    def keys(points: np.ndarray) -> np.ndarray:
        return np.floor(np.c_[points @ across[0], points @ across[1]] / cell).astype(np.int64)

    # 升の (x, y) は 1 つの整数の符号にして、並べた符号の表から探す（点ごとに Python で周りの 9 升を辞書で引くと、
    # 3823 MX-5 RF で開く部品の記録に 25 秒以上かかり、初めて開く車の「タイヤ・ホイールと部品の色を準備しています…」が
    # 長く止まった。2026-12-11）。結果は点ごとに引いていたときと同じ値になる
    lid_cells = _CellTable(keys(lid_points))
    opening = [chunk for name in (moving or set()) - lid_names for chunk in surface_by_name.get(name, [])]
    if opening:
        lid_cells = _CellTable(np.vstack([keys(lid_points), keys(np.vstack(opening))]))

    def height_map(points: np.ndarray, skip_lid: bool = False):
        cells_all = keys(points)
        height_all = points @ outward
        # 高さが NaN・-inf の点は数えない（前の `height > heights.get(key, -inf)` でも入らなかった）
        keep = height_all > -np.inf
        if skip_lid:
            # 車体の面は、閉じたふたの下（開けると中の低い部品の面だけになる所）の升を使わない
            keep &= ~lid_cells.any_near(cells_all)
        table = _CellTable(cells_all[keep])
        heights = np.full(len(table), -np.inf)
        np.maximum.at(heights, table.find(cells_all[keep]), height_all[keep])

        def interior(points_now: np.ndarray) -> np.ndarray:
            # 面の縁（周りの升に面が無い所）は、曲がった縁の高さで誤って突き抜けとみなすので比べない
            found = table.neighbors(keys(points_now))
            out = np.full(len(found), -np.inf)
            full = (found >= 0).all(axis=1)
            if full.any():
                out[full] = heights[found[full]].max(axis=1)
            return out
        return interior

    # 車体（この塊で動かない骨に載る主な面）。ふたの縁の近くで車体の面（後ろのデッキ等）を突き抜ける支柱も見る
    root = next((index for index in range(len(bones)) if bones[index].parent < 0), None)
    body = [chunk for name in (carried_names(root) if root is not None else set()) - lid_names
            for chunk in surface_by_name.get(name, [])]
    # ふたの面の升ごとの高さを、升の順・高さの順に 1 列に並べる（升ごとの区切りは layer_start と layer_top）
    lid_keys = keys(lid_points)
    lid_table = _CellTable(lid_keys)
    layer_cell = lid_table.find(lid_keys)
    lid_height = lid_points @ outward
    order = np.lexsort((lid_height, layer_cell))
    layer_cell, layer_height = layer_cell[order], lid_height[order]
    layer_end = np.searchsorted(layer_cell, np.arange(len(lid_table)), side="right")
    layer_top = layer_height[layer_end - 1]  # 升ごとの一番高い面（np.sort と同じく NaN は末尾）
    # 「その升の中で base 以上の最初の面」を 1 回の searchsorted で引くため、高さを同じ値が同じ番号になる整数の順位にし、
    # 升の番号と組にした 1 つの整数で並べる（小数の足し算で升を分けると、等しい高さの比べがずれる）
    layer_levels = np.unique(layer_height[~np.isnan(layer_height)])
    level_count = len(layer_levels) + 2
    layer_code = layer_cell * level_count + np.searchsorted(layer_levels, layer_height, side="left")

    def lid_skin(points_now: np.ndarray, floor: np.ndarray) -> np.ndarray:
        # 周りの 3×3 の升（全部にふたの面がある所だけ）で、閉じた姿勢の点の高さ floor より上にある一番近い面の高さ
        found = lid_table.neighbors(keys(points_now))
        floor = np.asarray(floor, dtype=np.float64)
        out = np.full(len(found), -np.inf)
        full = (found >= 0).all(axis=1)
        if not full.any():
            return out
        cells_full = found[full]
        base = np.broadcast_to(floor[full][:, None], cells_full.shape)
        above = layer_top[cells_full] > base
        codes = cells_full * level_count + np.searchsorted(layer_levels, base, side="left")
        position = np.searchsorted(layer_code, codes, side="left")
        candidate = np.where(above, layer_height[np.minimum(position, len(layer_height) - 1)], np.inf)
        out[full] = np.where(above.any(axis=1), candidate.min(axis=1), -np.inf)
        return out
    body_height = height_map(np.vstack(body), skip_lid=True) if body else None
    closed_height = height_map(np.vstack([lid_points] + body))
    found: dict[int, float] = {}
    for index in shown:
        names = carried_names(index)
        chunks = [chunk for name in names for chunk in by_name.get(name, [])]
        if not chunks:
            continue
        points = np.vstack(chunks)
        if len(points) > 600:
            points = points[np.linspace(0, len(points) - 1, 600).astype(int)]
        # 閉じた姿勢で、閉じた車の外の面（ふたと車体）より内にある頂点だけを見る
        limit = closed_height(points)
        inside = np.isfinite(limit) & ((points @ outward) <= limit + LINK_PIERCE_METERS)
        if not inside.any():
            continue
        rest_height = points @ outward
        rows = np.c_[points, np.ones(len(points))]
        bone_rest_inverse = np.linalg.inv(rest_world[index])
        for world in curve_worlds[1:]:
            if index not in world or main_index not in world:
                continue
            now = (rows @ bone_rest_inverse @ world[index])[:, :3]
            # ふた：支柱の点を、ふたの動きを戻したふたの閉じた姿勢の座標で比べる。比べる面は、その点の閉じた姿勢の高さより
            # 上にある一番近いふたの面（内張りも含む。ふたは中の詰まった板とみなす。上に重なるウイングなどの形で甘くしない）
            in_lid = (np.c_[now, np.ones(len(now))] @ np.linalg.inv(world[main_index]) @ rest_world[main_index])[:, :3]
            over_lid = lid_skin(in_lid, rest_height)
            depth = np.where(inside & np.isfinite(over_lid), (in_lid @ outward) - over_lid, -np.inf)
            if body_height is not None:
                # 車体：支柱の頂点が同じ升（と周りの升）の中で車体の面の内と外の両方にある（面をまたぐ）ときだけ数える。
                # ふたと一緒に車の外へ出た支柱の端は、車体の面より外でも面を突き抜けていない（版 15 の一覧で Golf R '19 の
                # トランクの支柱 1.0 m・G40 のボンネットの支柱 2.8 m は、空中の端をこの誤りで数えていた）
                over_body = body_height(now)
                rel = np.where(inside & np.isfinite(over_body), (now @ outward) - over_body, np.nan)
                cells_now = keys(now)
                below = _CellTable(cells_now[rel < 0])
                crossing = (rel > 0) & below.any_near(cells_now)
                depth = np.maximum(depth, np.where(crossing, rel, -np.inf))
            deepest = float(depth.max()) if len(depth) else -np.inf
            if deepest > LINK_PIERCE_METERS:
                found[index] = max(found.get(index, 0.0), deepest)
    return found


def _vector_degrees(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """行ごとの 2 つの向きの間の角度（°）。"""
    cosine = np.sum(a * b, axis=1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-12)
    return np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))


def _carried_points(archive_path: Path, names: set[str], cache: dict, limit: int = 4000) -> np.ndarray:
    """車の ZIP（読むだけ）の ModelBin の、一番詳しい段階の固い（スキンでない）メッシュのうち、部品の ModelBin の骨格で
    骨の名前が names にある物の頂点を、車の骨格の座標（行の形、骨の閉じた姿勢を掛けた位置）で返す（記録の版 7）。
    Carbin の置き場所の行列は掛けない（純正の部品はふつう単位）。読めない ModelBin は飛ばす。"""
    from .independent_chassis.modelbin_geometry_decoder import extract_raw_geometry, mesh_decode, parse_bundle
    from .independent_chassis.source_skeleton_pose import read_bones
    if "meshes" not in cache:
        meshes: list[tuple[str, np.ndarray]] = []
        skinned: list[tuple[str, int, str]] = []
        try:
            with zipfile.ZipFile(archive_path) as archive:
                for member in archive.namelist():
                    if not member.casefold().endswith(".modelbin"):
                        continue
                    try:
                        raw = archive.read(member)
                        blobs = parse_bundle(raw)
                        skeletons = [blob for blob in blobs if blob.tag == "Skel"]
                        if len(skeletons) != 1:
                            continue
                        part_bones = read_bones(raw, skeletons[0])
                        decoded = [mesh_decode(raw, blob) for blob in blobs if blob.tag == "Mesh"]
                    except Exception:  # noqa: BLE001  読めない ModelBin は飛ばす
                        continue
                    decoded = [mesh for mesh in decoded if mesh.index_count]
                    lods = [mesh.lod & -mesh.lod for mesh in decoded if mesh.lod]
                    best = min(lods) if lods else 0
                    world = None
                    for mesh in decoded:
                        if best and not mesh.lod & best:
                            continue
                        if mesh.skin_count:
                            # スキンのメッシュは、GLB と同じ付け先の骨で、主な面の数を数えるためだけに入れる（記録の版 10。
                            # 頂点の位置はリンクの骨の沈みの確かめに使わない）
                            try:
                                from .independent_chassis.source_deformation_stage import skin_attach_bone
                                attach = skin_attach_bone(raw, mesh, blobs, part_bones)
                            except Exception:  # noqa: BLE001
                                attach = None
                            if attach is not None:
                                skinned.append((part_bones[attach].name, max(1, int(mesh.ref_vertex_count or 0)),
                                                str(mesh.blob.name or "")))
                            continue
                        if not 0 <= mesh.bone < len(part_bones):
                            continue
                        try:
                            geometry = extract_raw_geometry(raw, mesh, blobs, uv_channels=())
                        except Exception:  # noqa: BLE001
                            continue
                        if world is None:
                            world = _world([np.asarray(bone.local, dtype=np.float64) for bone in part_bones],
                                           [bone.parent for bone in part_bones])
                        points = np.asarray(geometry["arrays"][("POSITION", 0)], dtype=np.float64)[:, :3]
                        matrix = world[mesh.bone]
                        meshes.append((part_bones[mesh.bone].name, points @ matrix[:3, :3] + matrix[3, :3],
                                       str(mesh.blob.name or "")))
        except (OSError, zipfile.BadZipFile):
            pass
        cache["meshes"] = meshes
        cache["skinned"] = skinned
    chosen = [points for name, points, _mesh_name in cache["meshes"] if name in names]
    if not chosen:
        return np.zeros((0, 3))
    points = np.vstack(chosen)
    if len(points) > limit:
        points = points[np.linspace(0, len(points) - 1, limit).astype(int)]
    return points


def _surface_vertex_count(archive_path: Path, names: set[str], cache: dict) -> int:
    """names の骨に載る主な面のメッシュの頂点の数（固いメッシュとスキンのメッシュ。記録の版 10）。"""
    _carried_points(archive_path, set(), cache)
    rigid = sum(len(points) for name, points, mesh_name in cache["meshes"]
                if name in names and _is_surface_mesh(mesh_name))
    return rigid + sum(count for name, count, mesh_name in cache["skinned"] if name in names and _is_surface_mesh(mesh_name))


def _is_surface_mesh(mesh_name: str) -> bool:
    """部品の主な面のメッシュか（支柱・ヒンジ・ベルトなどの名前でも、影だけの面でもない。記録の版 10）。"""
    name = mesh_name.strip()
    return bool(name) and name.casefold() != "shadow" and not _STRUT_NAME_RE.search(name)


def _mirror_event(event: str | None) -> str | None:
    if not event:
        return None
    for left, right in _MIRROR_EVENT:
        for a, b in ((left, right), (right, left)):
            if event.endswith(a):
                return event[: -len(a)] + b
    return None


def _bone_affine(record: dict) -> np.ndarray:
    """記録の 1 本の骨の開いた動き（行の形の 4×4、車の骨格の座標）。"""
    rotation = quat_to_row(record["open_quaternion_car"])
    pivot = np.asarray(record["pivot_car"], dtype=np.float64)
    move = np.asarray(record["open_move_car"], dtype=np.float64)
    affine = np.eye(4)
    affine[:3, :3] = rotation
    affine[3, :3] = pivot - pivot @ rotation + move
    return affine


def _confirm_surfaces(parts: list[dict]) -> None:
    """鏡写しの確かめの後も確かめていない骨のうち、主な面を載せる骨を確かめた物にする（記録の版 10、confirmed_by: surface）。
    その骨の子孫で、確かめていない理由がこの骨だけだった骨も確かめた物にする。"""
    for part in parts:
        surfaces = set(part.get("_surfaces") or [])
        if not surfaces:
            continue
        chain = part.get("_chain") or {}
        cleared = set()
        for record in part["bones"]:
            if not record["confirmed"] and record["bone"] in surfaces:
                cleared.add(record["bone"])
        if not cleared:
            continue
        still = {record["bone"] for record in part["bones"] if not record["confirmed"]} - cleared
        own_bad = {record["bone"] for record in part["bones"] if record.get("order_unconfirmed")} - cleared
        for record in part["bones"]:
            if record["confirmed"]:
                continue
            if record["bone"] in cleared:
                record["confirmed"] = True
                record.pop("order_unconfirmed", None)
                record["confirmed_by"] = "surface"
            elif not any(name in own_bad and name in still for name in chain.get(record["bone"], [])
                         if name != record["bone"]) and record["bone"] not in own_bad:
                record["confirmed"] = True
                record["confirmed_by"] = "surface"


def _confirm_by_mirror(parts: list[dict], parents, bones) -> None:
    """閉じた姿勢が回っている骨でも、反対側の部品（左のドア ↔ 右のドア等）の確かめた骨の動きを X の鏡に写した物と、
    骨の位置の周りの点で一致すれば確かめた物にする（記録の版 7、confirmed_by: mirror_pair）。1397 Agera の左のドアは、
    右のドアの骨が単位なのに対し、鏡写しを 180° の回転で表した骨の連なり（hinge_doorarmLF・strutUpper_doorL）と 11.2° の
    boneDoorLF で、確かめていない物になり開けている間は隠れていた。"""
    by_event = {part.get("event"): part for part in parts if part.get("event")}
    mirror = np.diag([-1.0, 1.0, 1.0, 1.0])
    for part in parts:
        untrusted = set(part.get("_untrusted") or [])
        other = by_event.get(_mirror_event(part.get("event")))
        if not untrusted or other is None:
            continue
        trusted_other = [record for record in other["bones"] if record["confirmed"]]
        if not trusted_other:
            continue
        cleared = set()
        for record in part["bones"]:
            if record["bone"] not in untrusted or record.get("pierces"):
                continue
            pivot = np.asarray(record["pivot_car"], dtype=np.float64)
            mine = _bone_affine(record)
            best = None
            for candidate in trusted_other:
                other_pivot = np.asarray(candidate["pivot_car"], dtype=np.float64) * np.array([-1.0, 1.0, 1.0])
                if float(np.linalg.norm(other_pivot - pivot)) > MIRROR_PIVOT_METERS:
                    continue
                theirs = mirror @ _bone_affine(candidate) @ mirror
                degrees = _angle_degrees(mine[:3, :3].T @ theirs[:3, :3])
                moved = float(np.linalg.norm((np.append(pivot, 1.0) @ mine - np.append(pivot, 1.0) @ theirs)[:3]))
                if degrees <= MIRROR_DEGREES and moved <= MIRROR_MOVE_METERS and (best is None or degrees < best[0]):
                    best = (degrees, candidate["bone"])
            if best is not None:
                cleared.add(record["bone"])
                record["mirror_of"] = best[1]
        if not cleared:
            continue
        remaining = untrusted - cleared
        chain = part.get("_chain") or {}
        for record in part["bones"]:
            if record.get("confirmed_by") in ("aim", "surface", "order_free", "linkage") or record.get("pierces"):
                continue  # 支柱の確かめは骨自身の世界の動きで行ったので、祖先の確かめによらない
            was = record["confirmed"]
            record["confirmed"] = not any(name in remaining for name in chain.get(record["bone"], [record["bone"]]))
            if record["confirmed"] and not was:
                record.pop("order_unconfirmed", None)
                record["confirmed_by"] = "mirror_pair"


def _identity(path: Path) -> tuple[int, int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return (stat.st_size, stat.st_mtime_ns) if path.is_file() else None


def record_path(cache_root: Path | str, archive_path: Path | str) -> Path | None:
    """記録の置き場の名前（open-parts-r<版>-<車の ZIP の名前>-<識別の 16 桁>.json）。ZIP が無ければ None。"""
    archive_path = Path(archive_path)
    identity = _identity(archive_path)
    if identity is None:
        return None
    # 開け方はゲームの共通の置き場（演出の定義・操作の点のテンプレート）にもよるので、その大きさと時刻も入れる
    media = game_media_files(archive_path)
    shared = [_identity(media["cinematics"])]
    try:
        shared.extend(sorted((item.name, _identity(item)) for item in media["templates"].iterdir()
                             if item.suffix.casefold() == ".avpins"))
    except OSError:
        pass
    key = hashlib.sha256(json.dumps([FORMAT, OPEN_PARTS_REVISION, str(archive_path.resolve()), identity, shared],
                                    separators=(",", ":")).encode("utf-8")).hexdigest()[:16]
    stem = re.sub(r"[^A-Za-z0-9_.-]", "_", archive_path.stem)
    return Path(cache_root) / f"open-parts-r{OPEN_PARTS_REVISION}-{stem}-{key}.json"


def _read_saved(path: Path | None) -> dict | None:
    """置き場の記録（今の版の物だけ）。無い・壊れている・版が違えば None。"""
    if path is None:
        return None
    try:
        if 0 < path.stat().st_size <= MAX_RECORD_BYTES:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(saved, dict) and saved.get("format") == FORMAT and saved.get("revision") == OPEN_PARTS_REVISION:
                return saved
    except (OSError, UnicodeError, ValueError):
        pass
    return None


def cached_open_parts(*, cache_root: Path | str, archive_path: Path | str) -> tuple[dict, bool]:
    """(記録, 置き場から読んだか)。作れなければ {"format", "available": False, "reason"} を返す（止めない）。

    同じ車の ZIP の前の記録（ZIP が変わった・名前の版が違う）は、新しい記録を書いたときに消す。
    書く途中でプロセスが終わって残った一時ファイル（.open-parts-*.tmp）は、キャッシュの掃除
    （vehicle_cache_limit.remove_obsolete）が古い物だけを消す（2026-12-12）。
    """
    path = record_path(cache_root, archive_path)
    saved = _read_saved(path)
    if saved is not None:
        return saved, True
    try:
        record = build_open_parts(archive_path)
        record["available"] = True
    except (OSError, zipfile.BadZipFile, OpenPartsError, ValueError, KeyError) as exc:
        return {"format": FORMAT, "revision": OPEN_PARTS_REVISION, "available": False,
                "reason": f"{type(exc).__name__}: {exc}"}, False
    if path is not None:
        temp: Path | None = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=".open-parts-",
                                             suffix=".tmp", delete=False) as handle:
                temp = Path(handle.name)
                json.dump(record, handle, ensure_ascii=False, separators=(",", ":"))
                handle.write("\n")
            os.replace(temp, path)
            temp = None
            car = _RECORD_NAME_RE.match(path.name).group(1)
            for other in path.parent.iterdir():
                match = _RECORD_NAME_RE.match(other.name)
                if other != path and match and match.group(1) == car and other.is_file():
                    try:
                        other.unlink()
                    except OSError:
                        pass
        except OSError:
            pass
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
    return record, False


# ---- 記録を後から渡す（2026-12-12） ----
# 初めて開く車では、記録を作るのに数秒〜十数秒かかる（3823 MX-5 RF で約 15 秒）。前は準備の途中でこれを待ってから
# 全部そろった段をページへ渡していたので、ページが「タイヤ・ホイールと部品の色を準備しています…」のまま止まった。
# Viewer の準備（vehicle_preview の --defer-open-parts）は、置き場に記録が無ければ「準備中」の印を契約に書く。受け口
# （inspector_server）は契約を受け取ったときに印を見て、置き場にあればすぐ差し替え、無ければ 1 本の糸で作り始める。
# ページは api/open-parts?record=<名前> で受け取る。記録は車の ZIP ごと（record_path の名前）なので、ボディキット・
# ペイントを替えても同じ名前の記録を使う。

PENDING_KEY = "pending"
# 印のうち受け口だけが使う項目（置き場と車の ZIP の場所。ページへは渡さない）
DEFERRED_SOURCE_KEY = "deferred_source"
# 作り終えた記録を、新しい方から何件持つか（ページが受け取りに来る前に次の車へ移っても、戻ったときに使える）
DEFERRED_KEEP = 16


def is_pending(record: object) -> bool:
    """準備中の印か。"""
    return isinstance(record, dict) and record.get(PENDING_KEY) is True and record.get("format") == FORMAT


def public_pending(record: dict) -> dict:
    """ページへ渡す印（受け口だけが使う場所を除く）。"""
    return {key: value for key, value in record.items() if key != DEFERRED_SOURCE_KEY}


def pending_open_parts(*, cache_root: Path | str, archive_path: Path | str) -> tuple[dict, bool]:
    """Viewer の準備用。(記録か印, 置き場から読んだか)。

    置き場にあればその記録。無ければ準備中の印（名前は record_path の名前）。ZIP が無いなどで名前を決められなければ、
    今までどおりここで求める（作れない記録になるので、すぐ終わる）。
    """
    path = record_path(cache_root, archive_path)
    if path is None:
        return cached_open_parts(cache_root=cache_root, archive_path=archive_path)
    saved = _read_saved(path)
    if saved is not None:
        return saved, True
    return {"format": FORMAT, "revision": OPEN_PARTS_REVISION, "available": False, PENDING_KEY: True,
            "record": path.name,
            DEFERRED_SOURCE_KEY: {"cache_root": str(Path(cache_root)), "archive": str(Path(archive_path))}}, False


class _DeferredJobs:
    """記録を後から作る係（1 本の糸で順に作る。同じ名前を 2 回は作らない）。"""

    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._jobs: dict[str, dict] = {}  # 名前 → {"record": 記録か None, "seconds": 作った秒か None}
        self._queue: list[tuple[str, Path, Path]] = []
        self._thread: threading.Thread | None = None

    def start(self, name: str, cache_root: Path, archive_path: Path) -> None:
        with self._condition:
            job = self._jobs.get(name)
            if job is not None:
                return
            self._jobs[name] = {"record": None, "seconds": None}
            self._queue.append((name, cache_root, archive_path))
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="lo4fh6-open-parts", daemon=True)
                self._thread.start()

    def _run(self) -> None:
        while True:
            with self._condition:
                if not self._queue:
                    self._thread = None
                    return
                name, cache_root, archive_path = self._queue.pop(0)
            started = time.perf_counter()
            try:
                record, _hit = cached_open_parts(cache_root=cache_root, archive_path=archive_path)
            except Exception as exc:  # noqa: BLE001  作れないときも、ページへは作れない記録として渡す（待たせ続けない）
                record = {"format": FORMAT, "revision": OPEN_PARTS_REVISION, "available": False,
                          "reason": f"{type(exc).__name__}: {exc}"}
            with self._condition:
                self._jobs[name] = {"record": record, "seconds": round(time.perf_counter() - started, 3)}
                done = [key for key, item in self._jobs.items() if item["record"] is not None]
                for key in done[:-DEFERRED_KEEP]:
                    self._jobs.pop(key, None)
                self._condition.notify_all()

    def finished(self, name: str) -> dict | None:
        with self._condition:
            job = self._jobs.get(name)
            return dict(job) if job is not None and job["record"] is not None else None

    def wait(self, name: str, timeout: float) -> dict | None:
        """名前の記録ができるまで最大 timeout 秒待つ。{"record", "seconds"}（まだなら record は None）。知らない名前は None。"""
        deadline = time.monotonic() + max(0.0, float(timeout))
        with self._condition:
            while True:
                job = self._jobs.get(name)
                if job is None or job["record"] is not None:
                    return dict(job) if job is not None else None
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return dict(job)
                self._condition.wait(min(remaining, 0.5))


_DEFERRED = _DeferredJobs()


def resolve_pending(record: object) -> object:
    """受け口用：準備中の印なら、置き場か作り終えた記録があればそれを返し、無ければ作り始めて印を返す。

    印でなければそのまま返す。戻り値の印は受け口だけが使う場所を残したまま（ページへ渡すときは public_pending）。
    """
    if not is_pending(record):
        return record
    name = str(record.get("record") or "")
    source = record.get(DEFERRED_SOURCE_KEY)
    if not _RECORD_NAME_RE.match(name):
        return record
    finished = _DEFERRED.finished(name)
    if finished is not None:
        return finished["record"]
    if not isinstance(source, dict) or not source.get("cache_root") or not source.get("archive"):
        return record
    cache_root = Path(str(source["cache_root"]))
    saved = _read_saved(cache_root / name)
    if saved is not None:
        return saved
    _DEFERRED.start(name, cache_root, Path(str(source["archive"])))
    return record


def wait_pending(name: str, timeout: float) -> dict | None:
    """受け口用：名前の記録を最大 timeout 秒待つ。{"record", "seconds"}（まだなら record は None）。知らない名前は None。"""
    return _DEFERRED.wait(name, timeout)
