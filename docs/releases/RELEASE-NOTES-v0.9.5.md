# Livery Organizer for FH6 v0.9.5 Preview — Release Notes

公開日: 2026-12-16

Livery Organizer for FH6 v0.9.5 Previewでは、**Livery Viewer for FH6** で、ペイント無しで開いた車に**純正のペイント**（地の模様・ロゴ）を描画するようにし、照明に**「ガレージ（ゲームの映り込み）」**を追加し、**交通の車**を開けるようにしました。ペイントを選ぶ一覧に、**登録したフォルダー・ZIP のペイントとバイナルグループ**を追加し、設定画面の「ペイント」の欄で入力して検索できるようにしました。表示が遅いときは、メッセージを表示します。**Livery Organizer for FH6** では、レポートのペイント数を、マイデザインのペイントだけの件数にしました。

Livery Organizer for FH6・Livery Viewer for FH6・Navigator Bridge for FH6 の3つは、そろって **v0.9.5** です。Navigator Bridge は、バージョンナンバーの更新のみです（機能は v0.9.0 と同じです）。同梱する車両メタデータは **2026-11更新 / 681車種 / package revision 5** です（v0.9.0 と同じ）。

> [!IMPORTANT]
> **3つのツールは、まとめて v0.9.5 に入れ替えてください。**
> 入れ替えた後は、新しいOrganizerの「連携の登録・解除」で「まとめて登録」を実行してください。

## Livery Viewer for FH6

### 純正のペイント

最初から純正のペイントが付いている車（レースカーなど）を、ペイント無し（工場出荷色の仕上げ）で開くと、純正のペイントを描画します。

- 工場出荷色の材質にある焼き込みの画像（地の模様）を、その材質で塗装される部品に貼ります。ロゴの板も描画します。
- Body 以外の項目（ストライプ・2色目など）にある模様も貼ります。模様の画像は繰り返して貼り、模様の部分の金属感と粗さを原本の画像から付けます。
- 窓の板の文字が、同じ板の帯に隠れていた不具合を修正しました。
- 3Dの画面の「ペイント無し」の **「純正のペイント」** のチェックを外すと、板も地の模様も表示せず、素の色で描画します。

### 照明「ガレージ（ゲームの映り込み）」

照明の選択肢に **「ガレージ（ゲームの映り込み）」** を追加しました。光・床・背景は Xbox風 と同じで、車体とガラスの映り込みだけを、ゲームのガレージの環境マップから作成します。

- 映り込みは表示するときに作成し、ファイルには保存しません（キャッシュは増えません）。
- 原本が読めないときや、GPU が受け取れないときは、Xbox風 の映り込みで描画します。

### 交通の車

- ユーザーが使用できない車（交通の車。15台中14台）を、ペイント無しで車体の色だけで開けるようにしました。開ける14台は次のとおりです（2005 Subaru LEGACY B4 2.0 GT Traffic は開けません）。
  - 2010 Mazda 3 Traffic
  - 1992 Mitsubishi Galant Traffic
  - 2014 Playground Box Truck
  - 2014 Playground Bus
  - 2019 Playground Flatbed
  - 2012 Jeep Wrangler Rubicon Traffic
  - 2013 Mercedes-Benz G 65 Traffic
  - 1994 Honda Acty Traffic
  - 2022 Honda e Traffic
  - 1995 Mitsubishi Montero Traffic
  - 2022 Subaru WRX Traffic
  - 1997 Nissan Stagea Traffic
  - 2005 Toyota Crown Super Deluxe Taxi Traffic
  - 2017 Toyota JPN Taxi Traffic
- PG のトラック・バスの車体がマゼンタになる不具合を修正しました。

### ペイントを選ぶ一覧・ペイントの検索

- 設定画面の「ペイント」の **「選ぶ...」** の一覧で、ゲームの保存・控えのほかに、**「場所を足す...」** で登録したフォルダーからも選べるようになりました。直下と1つ下のフォルダーのペイントとZIPを表示し、ZIPには小さな印を付けます。
- バイナルグループも表示し、選ぶとバイナルグループの画面で開きます（「すべて・ペイント・バイナルグループ」で絞り込めます）。
- 一覧に無いペイントは **「ほかから開く...」** で選べます（ZIPとフォルダーの選択を1つにまとめました）。
- 設定画面の「ペイント」の欄で、題名・作成者・車名を入力して検索し、候補から選べます。

### 表示が遅いときのメッセージ

- GPU で描画できていないときや、FPS の低い状態が続くときに、画面の下にメッセージを表示します。画質は自動では変えません。
- ログ（`preview-bridge.log`）に、GPU の名前と FPS を記録します。

### そのほか

- 開け閉めの欄で、McLaren F1 の荷室の名前を表示するようにしました。

表示はゲーム内の見た目と完全には一致しません。

## Livery Organizer for FH6

### レポートのペイント数

- レポートの「ペイント数」・スマートフォン表示の件数・レポート情報の「ペイント」の件数を、マイデザインのペイント（保存データの `Livery_*`）だけの件数にしました。
- 購入したペイント（`SoulBoundLivery_*`）はマイデザインに並ばないため、「ペイント数」の下の「＋購入」と、レポート情報の「購入」の行に分けて表示します。
- カードの数と整理の進捗は、これまでどおりすべてのペイントを数えます。

## Navigator Bridge for FH6

バージョンナンバーの更新のみです。機能は v0.9.0 と同じです。

## 配布物の構成

```text
Livery-Organizer-for-FH6-v0.9.5-preview/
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

- 配布ZIP（`Livery-Organizer-for-FH6-v0.9.5-preview.zip`）は、EXEとEXEの動作に必要なファイルだけを含みます。
- Livery Viewer for FH6 はフォルダーの形です。`Livery-Viewer-for-FH6` フォルダーごと使ってください。
- 同梱する第三者の部品とライセンスは `THIRD-PARTY-NOTICES.txt` に載せています。
- ソースコード（Python・Rust）は、GitHubのリポジトリで公開しています。

Windows EXEを自分でビルドするためのBuild Kitや詳細なビルド手順は、通常の配布物には含めていません。

## 更新するときの注意

- **3つのツールを同じ版にそろえてください。**
- 新しいフォルダーから使う場合は、新しいOrganizerの「連携の登録・解除」で「まとめて登録」を実行してください。Organizer連携の登録には、EXEの絶対パスが保存されるためです。
- 前の版のViewerが作った `preview-cache` は、そのまま使えます（必要な物は、開くときに作り直します。使わなくなった物は掃除します）。

## 注意

本リリースはPreviewです。FH6の内部データ形式は公式仕様として公開されているものではなく、解析処理と3D表示・バイナルグループの絵の一部は実データの観測に基づいています。

Livery Viewer for FH6 は、利用者のパソコンにあるFH6本体のゲームアセットを読み取り専用で使って表示します。ゲームアセットやGameDBを配布物に含めることはありません。

Livery Organizer for FH6 / Livery Viewer for FH6 / Navigator Bridge for FH6 は非公式・非営利のファンメイドツールです。Microsoft、Xbox、Turn 10 Studios、Playground Games、Forzaとの提携・承認・後援を受けた公式ソフトウェアではありません。
