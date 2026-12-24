# Livery Organizer for FH6 v1.0.0 — Release Notes

公開日: 2026-12-25

Livery Organizer for FH6 v1.0.0 は、最初の正式版です。このバージョンから「Preview」の表記を外しました。

v1.0.0 では、**Livery Viewer for FH6** の見た目をゲームに近づける修正をまとめて行い、照明に、ゲームのスタジオの映り込みと背景を使う**「スタジオ（ゲーム）」**を追加しました。**Navigator Bridge for FH6** は、FH6 を前面に表示しなくてもキー入力を送れるようになりました。また、Windows EXE を自分でビルドするための**ビルドキット**を、GitHub のリポジトリで公開しました。

Livery Organizer for FH6・Livery Viewer for FH6・Navigator Bridge for FH6 の3つは、そろって **v1.0.0** です。同梱する車両メタデータは **2026-11更新 / 681車種 / package revision 5** です（v0.9.5 と同じ）。

> [!IMPORTANT]
> **3つのツールは、まとめて v1.0.0 に入れ替えてください。**
> 入れ替えた後は、新しいOrganizerの「連携の登録・解除」で「まとめて登録」を実行してください。

## v1.0.0 でできること

| ツール | 主な機能 |
| --- | --- |
| **Livery Organizer for FH6** | ダウンロードしたペイントの一覧・検索・絞り込み・並び替え、残す / 削除候補の整理、タグ・メモ、類似候補の確認、作成者のまとめ、車に使用中の印、保存データのZIP控え |
| **Livery Viewer for FH6** | ペイントを車体に貼った3D表示、2つのペイントの比較、ペイント無しの車・純正のペイントの表示、ボディキット・ホイールの大きさ・開け閉め・運転席からの視点、5種類の照明、バイナルグループの表示 |
| **Navigator Bridge for FH6** | 選んだペイント・バイナルグループの位置へのカーソルの移動、移動後の位置の確認と補正、マイデザインの全件確認 |

## Livery Viewer for FH6

### 照明「スタジオ（ゲーム）」

照明の選択肢に **「スタジオ（ゲーム）」** を追加しました。ゲームのオートショーのスタジオの明かり・映り込み・背景で、車を表示します。

- ペイントの濃い色、鏡のような金属のホイール、窓の暗さが、これまでの照明よりゲームに近くなります。
- 壁や看板は車の近くにある部屋として表示し、車体にも部屋の形に合わせて映ります。
- **「床に車を映す」** で、床に車を鏡のように映します。「切」「止まっているとき」（初期値）「常に」から選べます。「常に」は、動きが重くなることがあります。
- 車体をひっくり返しているときと、床より下から見ているときは、床に車を映しません。
- **「車体への映り込み」** の入・切を追加しました。切にすると、車体・ガラス・ホイールに周りの景色や光が映らなくなり、ペイントの色と模様だけを見られます。どの照明でも使えます（初期値は入）。
- スタジオの映り込みと背景は、お使いのパソコンにあるゲームのファイルから、表示するときに読み取ります。配布物には含めていません。読み取れないときは、Xbox風 の部屋で表示します。

### 映り込み・光沢の修正

- 部品ごとに面の向きがずれ、ドアなど一部の部品だけ映り込みが違って見えたり、白く飛んだりする不具合を修正しました（674車種）。例：1964 Jaguar Lightweight E-Type のドア、1990 Jaguar XJ-S Forza Edition のボンネット。
- ライトのレンズに、周りの景色が映るようにしました。例：2001 Acura Integra Type R のテールライト。
- ライトの赤いガラスの上に、中の透明な部分が白い細い線で見える不具合を修正しました（625車種のライトの表示順を見直しました）。例：2001 Acura Integra Type R のテールライト。
- 窓ガラスの映り込みが強すぎて、Xbox風 の照明で横の窓が灰色に透けて見える不具合を修正しました。例：1994 Subaru Vivio RX-R。

### 工場出荷の色の修正

- ヘッドカバーなどの部品が、本来と違う色（緑など）で表示される不具合を修正しました（85車種・232部品）。例：1994 Mazda MX-5 Miata Forza Edition。
- 車体以外の工場出荷の色（帯・丸など）が明るすぎる不具合を修正しました。例：1964 Jaguar Lightweight E-Type の丸、1985 Ford RS200 Evolution の後ろの帯。

### 純正の模様の修正

- 工場出荷の一色の帯・模様を表示するようにしました（6車種）。例：2021 Alfa Romeo Giulia GTAm の赤・白・緑の帯。
- 純正の模様が四角い黒い塊で表示される不具合を修正しました（12車種・37か所）。例：1990 Jaguar XJ-S Forza Edition。
- 重なった純正の模様の上下が逆になり、文字が隠れる不具合を修正しました（42車種・67組）。例：1990 Jaguar XJ-S Forza Edition の「SPLIT SECOND」。場所によって上下が入れ替わる模様も、正しい順で表示します。
- ボンネットとドアの丸（ゼッケンの円）を表示するようにしました（同じ形の部品は113車種にあります）。例：1964 Jaguar Lightweight E-Type。
- 2001 Mitsubishi Lancer Evolution VI GSR TM Edition のウイングの模様と、1989 Porsche 944 Turbo の後ろの「PORSCHE」の文字を表示するようにしました。
- 一色の模様の光沢と、模様の切り抜きの形を、ゲームの材質に合わせました。
- 交通の車の文字・エンブレムを表示するようにしました。例：1992 Mitsubishi Galant Traffic のドアの下とトランクの文字。

### そのほか

- ヘルプに「スタジオ（ゲーム）」「車体への映り込み」「床に車を映す」の説明を追加しました。
- 画面・ヘルプ・メッセージの日本語を、自然な表現に見直しました。

表示はゲーム内の見た目と完全には一致しません。

## Navigator Bridge for FH6

### FH6 を前面に表示せずに移動

- FH6 がほかのウィンドウの後ろにあっても、カーソルを移動できるようになりました。キー入力は、確認済みの FH6 のウィンドウだけに送ります。FH6 を最小化しているときは送りません。
- これまでどおり FH6 を前面に表示して送る方法も、Bridge の画面の「キーの送り方」で選べます。前面に表示せずに送る方法でうまく動かないときに使ってください。
- 更新した後は、前面に表示せずに送る方法が初期値になります。
- 送るキーの種類と、FH6 のウィンドウの確認（タイトル・プロセス）は、これまでと同じです。

### そのほか

- 画面・ヘルプ・説明書の日本語を、自然な表現に見直しました。設定の名前は「移動後に位置を確認して補正する」になりました。

## Livery Organizer for FH6

- 画面・レポートのヘルプ・説明書の日本語を、自然な表現に見直しました。Navigator Bridge の説明を、FH6 を前面に表示せずに送る方法に合わせました。

## ビルドキット

Windows EXE と配布ZIPを自分でビルドするためのキットを、リポジトリの [`build-kit/`](https://github.com/yomogigari/fh6-livery-organizer/tree/v1.0.0/build-kit) で公開しました。必要な物と使い方は、[build-kit/README.md](https://github.com/yomogigari/fh6-livery-organizer/blob/v1.0.0/build-kit/README.md) を参照してください。配布ZIPには含めていません。

## 配布物の構成

```text
Livery-Organizer-for-FH6-v1.0.0/
  Livery-Organizer-for-FH6.exe
  Navigator-Bridge-for-FH6.exe
  Livery-Viewer-for-FH6/
    Livery-Viewer-for-FH6.exe
    （Viewerの動作に必要なファイル）
  README.txt
  README_EN.txt
  NAVIGATOR-BRIDGE-README.txt
  NAVIGATOR-BRIDGE-README_EN.txt
  CHANGELOG.md
  LICENSE.txt
  THIRD-PARTY-NOTICES.txt
```

- 配布ZIP（`Livery-Organizer-for-FH6-v1.0.0.zip`）は、EXEとEXEの動作に必要なファイルだけを含みます。
- Livery Viewer for FH6 はフォルダーの形です。`Livery-Viewer-for-FH6` フォルダーごと使ってください。
- 同梱する第三者の部品とライセンスは `THIRD-PARTY-NOTICES.txt` に載せています。
- ソースコード（Python・JavaScript・Rust）とビルドキットは、GitHubのリポジトリで公開しています。

## 更新するときの注意

- **3つのツールを同じ版にそろえてください。**
- 新しいフォルダーから使う場合は、新しいOrganizerの「連携の登録・解除」で「まとめて登録」を実行してください。Organizer連携の登録には、EXEの絶対パスが保存されるためです。
- 前の版のViewerが作った `preview-cache` は、消さずにそのまま使えます。車体の形などは、それぞれの車を初めて開くときに作り直すため、そのときだけ時間がかかります。

## 注意

FH6の内部データ形式は公式仕様として公開されているものではなく、解析処理と3D表示・バイナルグループの絵の一部は実データの観測に基づいています。ゲーム側の更新などにより、解析方法や表示内容の変更が必要になる場合があります。

Livery Viewer for FH6 は、利用者のパソコンにあるFH6本体のゲームアセットを読み取り専用で使って表示します。ゲームアセットやGameDBを配布物に含めることはありません。

Livery Organizer for FH6 / Livery Viewer for FH6 / Navigator Bridge for FH6 は非公式・非営利のファンメイドツールです。Microsoft、Xbox、Turn 10 Studios、Playground Games、Forzaとの提携・承認・後援を受けた公式ソフトウェアではありません。
