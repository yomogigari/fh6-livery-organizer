# Livery Organizer for FH6

**English:** [README_EN.md](README_EN.md)

**Livery Organizer for FH6** は、PC版 **Forza Horizon 6** でダウンロードしたペイント（Livery）を、ローカル環境で一覧化・検索・整理するためのWindows向けツールです。

GameSaveから取得した情報をもとに、サムネイル付きのHTMLレポートとExcelを生成します。生成されたHTMLでは、検索・絞り込み・並び替え・整理状態・タグ・メモ・バックアップなどを利用できます。

このリポジトリと配布物には、次の3つのツールが入っています。

| ツール | 役割 |
| --- | --- |
| **Livery Organizer for FH6**（本体） | ダウンロード済みペイントを一覧化・検索・整理し、HTML / Excelのレポートを生成します。 |
| **Livery Viewer for FH6**（任意） | レポートのペイントを、FH6の車体に貼った3Dで表示します。v0.5.0から同梱しました。 |
| **Navigator Bridge for FH6**（任意） | Organizerで選んだペイントの位置まで、FH6「マイデザイン」のカーソルを移動します。Viewerで選んだバイナルグループの位置へ、「マイバイナルグループ」でも移動します。 |

**v0.8.2 Preview**（公開日 2026-12-05）では、**Livery Viewer for FH6** で、ペイントを縮小画像の一覧・ZIP・ドラッグで選べるようにし、2つのペイントを左右に並べて比べる表示、バイナルグループを車に貼って見る表示を追加しました。ボディキットの扱いを直し、GameDBが無くてもその車のホイールとタイヤを出すようにしました。Organizerでは、車に使用中のペイントの印、FH6で消す前の控え、レポートの後に増えたペイントの知らせを追加しました。

> [!IMPORTANT]
> 本リリースはプレビュー版です。FH6の内部データ形式は公式仕様として公開されているものではなく、解析処理の一部は実データの観測に基づいています。Livery Viewer for FH6 の3D表示は、ゲーム内の見た目と完全には一致しません。

## v0.8.2 Previewの主な更新

> [!IMPORTANT]
> **3つのツールは、まとめて v0.8.2 に入れ替えてください。** レポートの「選択→控えを残す」「2件を3Dで並べる」は、v0.8.2 の Livery Viewer for FH6 で動きます。入れ替えた後は、Organizerの「連携の登録・解除」で「まとめて登録」を実行してください。

### Livery Viewer for FH6：ペイントの選び方・並べて比べる・ボディキット

- 設定画面の「ペイント」の **「選ぶ...」** で、縮小画像の一覧から選べます（題名・作成者・車で探し、並べ替えられます）。ペイント1件が入ったZIPも選べ、設定画面や3Dの画面へドラッグしても開けます。
- **2つのペイントを左右に並べて**3Dで比べられます（カードを2件選んで、画面の下に出る「選んだ2件を3Dで並べる」か `C` キー。比較の画面の「2件を3Dで並べる」でも）。片方を動かすと、もう片方も同じ向きになります。
- **バイナルグループを車に貼って**見られます（「バイナルグループを見る」から）。
- ペイントの題名（Rocket Bunny・LB・WB・WIDEBODY など）から、**ボディキットを選んで**開きます。キットの名前に製造元を出し、ワイドボディの車体用の部品・タイヤの幅・車輪の位置をキットに合わせます。ゲームに形の無いキットは選べないようにしました。
- **GameDBが無くても**、ゲームのファイルから大きさを求めて、その車のホイールと一般的なタイヤを出します。設定画面で「GameDB を使う」を切り替えられます。
- 初めて開く車の準備を速くしました。

### Livery Organizer for FH6：使用中の印・控え・知らせ

- 今の車に貼ってあるペイントに **「車に使用中」** の印を付け、「車に使用中のみ」「車に未使用のみ」で絞り込めます。使用中のペイントを削除候補にするときは確かめます。FH6がこのパソコンに作る車の縮小画像の一覧から読みます（読むだけです）。
- 選択・一括の **「選択→控えを残す」** で、選んだペイントを保存データの外へコピーし、FH6で消した後もLivery Viewer for FH6で見られます。
- レポートを作った後にペイントが増えた・消えたときは、Organizerの画面で件数を知らせます。
- レポートの操作（判定・絞り込み・並べ替え・選択など）を速くしました。カードを選んでいる間は画面の下に「選択解除」が出て、`Esc` キーでも選択を外せます。

### Navigator Bridge for FH6：マイデザインの全件確認

- **「マイデザインの全件確認」** で、FH6のマイデザインを #1 から最後まで見て回り、並びが保存データと同じかと、名前が変わった作成者を調べます（約1,000件で2〜3分）。

### 版の番号

Organizer・Livery Viewer for FH6・Navigator Bridge for FH6 の3つは、そろって **v0.8.2** です（v0.5.0から、3つを同じ版の番号で公開しています）。同梱車両メタデータは v0.8.0 と同じ **2026-11更新 / 667車種 / package revision 4** です。

詳しい変更内容は [docs/releases/CHANGELOG.md](docs/releases/CHANGELOG.md) を参照してください。

## 特徴

- ダウンロード済みペイントを車種ごとに一覧化
- FH6本体のゲームアセットから車名・メーカー・年式等を可能な範囲で取得
- サムネイルを埋め込んだローカルHTMLレポート
- サムネイル付きExcel出力
- 車種・メーカー・作成者・年式などによる検索、絞り込み、並び替え
- レポートの各カードから、ペイントを車体に貼った3D表示（Livery Viewer for FH6）
- 保存したバイナルグループの一覧と平らな絵の表示、似ている候補・使っていそうなペイント（Livery Viewer for FH6 の「バイナルグループを見る」）
- Organizer GUI / Viewer / Navigator Bridge / 生成HTML / Excelの日本語・英語表示
- 3つのツールで共有する言語・表示テーマ（システム設定 / ライト / ダーク）・フォルダーの設定
- `/` で検索欄へ移動、`?` でヘルプを開くキーボードショートカット
- 大規模レポート向けに軽量化したライブ検索
- FH6「マイデザイン」順での表示
- 実スロット番号と `#列U / D` によるFH6上の位置表示
- 「残す / 削除候補 / 未決定」の整理状態
- お気に入り、後で確認、タグ、メモ
- 作成者カラーの設定と一覧管理
- 名前が変わった作成者を同じ人として数える「作成者のまとめ」（Navigator Bridge が FH6 の画面で読んだ今の名前も候補に出します）
- 同じ作成者が出し直したペイントの「更新版あり」「これが最新」の印と、古い版をまとめて削除候補にする操作
- 今の車に貼ってあるペイントの「車に使用中」の印と、使用中・未使用での絞り込み（削除候補にするときは確かめます）
- レポートの後にペイントが増えた・消えたときの、Organizer の画面での知らせ
- 2つのペイントを左右に並べて3Dで比べる表示（Livery Viewer for FH6）
- 選んだペイントの控えを保存データの外に残す操作（FH6 で消した後も Livery Viewer for FH6 で見られます）
- 作成者アップロード日の表示と新しい順 / 古い順ソート
- 類似候補（サムネイル完全一致・ペイントの中身が近い物）の確認と、類似候補の高い順 / 低い順ソート
- 再ダウンロード重複ペイントの比較・整理
- 比較画面からの整理状態変更と「FH6で削除済み（仮）」反映
- 車種ごとの整理進捗
- 「FH6で削除済み（仮）」による一時非表示、検索・復元、位置再計算
- `C_livery` の構造を5項目で確認する作成方法監査スコアと高い順 / 低い順ソート
- Undo / Redo
- ユーザーデータ、判定状態のバックアップと復元（現在のレポート外データも保持）
- CSV出力
- ブラウザ内の動作診断
- 任意の **Navigator Bridge for FH6** との連携

作成方法監査スコアは、保存済み `C_livery` の形状・色・変形値などから5項目の統計的特徴を確認し、一致した項目数を `0/5`～`5/5` で表示するものです。作成方法の判定結果、自動生成の確率や信頼度、ペイント品質、作者を評価する値ではありません。

## Livery Viewer for FH6

**Livery Viewer for FH6** は、Organizerのレポートのペイントを、FH6の車体に貼って3Dで表示するツールです。FH6本体のゲームアセットと、GameSaveのペイント（`Livery_*` フォルダー）を読み取り専用で読み、パソコンの中で描画します（WebGL2）。

1. 配布のフォルダーを使う場所に置いてから、`Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` を起動し、設定画面で **「Organizer連携を登録」** を一度実行します（登録にはViewerの場所が保存されるため、先に置き場所を決めてください）。Organizerの **「連携の登録・解除」** で「まとめて登録」を実行すると、ViewerとNavigator Bridgeをまとめて登録できます。登録の後は、設定画面を閉じてかまいません。3Dプレビューを開くと、Viewerが自動で起動します。
2. Organizerでレポートを生成します。FH6本体のインストール先を確認できたレポートでは、各カードに「プレビュー」が表示されます。
3. 「プレビュー」をクリックすると、Viewerの窓にそのペイントを貼った車が表示されます。ブラウザが外部のアプリを開く確認を出したときは、許可してください。別のペイントをクリックすると、同じ窓で表示が切り替わります。

Viewerの設定画面から、`Livery_*` フォルダーを選んで開くこともできます。プレビュー画面からは、表示中の視点や6方向の画像をJPEG / PNGで保存できます（画像の下に、タイトル・作成者・アップロード日・撮影日時を入れます。作成者とアップロード日は、Organizerのレポートから開いたときに入ります）。

設定画面の **「バイナルグループを見る」** からは、保存のデータのバイナルグループ（ペイントに貼れる図形のまとまり）を一覧にし、選んだ1件を平らな絵として見られます。FH6の順の並び・FH6での位置・似ている候補・使っていそうなペイント・図形の内訳を出し、「FH6で移動」でNavigator BridgeがFH6「マイバイナルグループ」の位置へ移動します。保存のデータとゲームのデータは読むだけです。詳しくは [src/viewer/README.md](src/viewer/README.md) の「バイナルグループを見る」を参照してください。3Dプレビューの画面・設定画面・バイナルグループの画面の右上の **「?」**（`?` キー）で、操作の短いヘルプを出します。

プレビュー画面の右上では、よく使う操作（自動回転・ライト・画像の保存・Viewerを終了）を常に表示し、「車体・部品」「表示の調整」（画質・自動回転の速さ・言語）「照明」（ゲーム風・Xbox風・スタジオ風、HDR の見え方に寄せる）「デモ用保護」を折りたたみにまとめています。画面で選んだ設定と、窓の大きさ・位置は、次に開いたときも使います。

表示までの時間は、開発用のPCで、初めて開く車が約2.5〜3秒、一度開いた車が約1.3秒、同じ車の次のペイントが約1秒です。このPCで初めてViewerを開くときは、描画の部品を初めて作るため、15～28秒ほどかかります。

Windowsへの連携登録には、Viewerの**絶対パス**が保存されます。Viewerのフォルダーを移動した場合は、移動後のViewerから「Organizer連携を登録」をもう一度実行してください。Viewerを削除する場合は、先に設定画面の「連携登録を解除」を実行してください。

初めて3Dプレビューを開くときは、3D表示に使う three.js（MIT License）を、npmの公式配布から取得します（インターネットへの接続が必要です）。取得したファイルは照合値を確かめてから使い、次回からは再利用します。

### 裏での待機と、Organizerの起動時の準備

- 窓を閉じても、Viewerは10分間、窓を隠して残ります。その間に次の3Dプレビューを開くと、速く開きます。待っている間もメモリーを使い、タスクマネージャーに残って見えます。
- Organizerを起動すると、Viewerを窓を出さずに起動して待たせます（既定はオン）。Organizerが動いている間はViewerも残り、Organizerを閉じた後は、上と同じ10分で終わります。Viewerの設定画面のチェック **「Organizerの起動時に3Dプレビューを準備しておく」** で切り替えます。Organizer連携を登録していないときは動きません。
- 待つ時間は、`%LOCALAPPDATA%\Livery Organizer for FH6\PreviewBridge\preview-settings.json` の `viewer_keep_alive_seconds`（秒。`0` で待たない）で変えられます。すぐに終わらせたいときは、プレビュー画面の右上の **「Viewerを終了」** を押します（タスクマネージャーで `Livery-Viewer-for-FH6.exe` を終えてもかまいません）。

### キャッシュ（preview-cache）

- 車ごとの準備の結果は、レポートの出力先の中の `preview-cache` に残します（既定は `%USERPROFILE%\Documents\Livery-Organizer-for-FH6\preview-cache`）。Viewerの設定画面から開くときは、設定画面の「preview-cache」の欄の場所を使います。
- 増えすぎないように、ペイントの準備は最近の3件だけ残し、最近使った3台のほかの車は、車体の形を消して、次に開くときに作り直します。古い版のViewerが作った物も自動で消します。車体の形は圧縮して保存します。
- 大きさの上限は、既定では決めていません。決めるときは、`preview-settings.json` に `"vehicle_cache_limit_gb": 2` のようにGBで書きます（表示中の車と7日以内に使った物は残すので、少し超えることがあります）。
- 消すときは、Viewerが終わってから（上の待機と、Organizerの起動時の準備に注意）、`preview-cache` のフォルダーを消してください。次に開くときに作り直します（その分、時間がかかります）。

### GameDB

FH6のGameDB（ゲームのデータベースを復号したSQLiteのファイル）があると、より正確に表示できます。GameDBが無くても3D表示はできますが、次の部分が変わります。

- ゲームのロゴのステッカー：GameDBで画像を引きます。無いときは省いて表示します。
- ホイールとタイヤ：GameDBでゲームのホイールとタイヤの位置・寸法・種類を求めます。無いときは、ゲームのファイルから位置と大きさを求めて、その車のホイールと一般的なタイヤを出します（求められない車は簡易の形）。
- GameDBが無いために省いたり推し量ったりしたときは、Viewerの画面の上に注意を表示します。
- Viewerの設定画面の **「GameDB を使う」** を外すと、GameDBを置いたまま、使わずに表示します。

GameDBは配布物にもリポジトリにも含めません。Organizer・ViewerがGameDBを作成・復号・コピー・変更することもありません。利用者がローカルに用意したGameDBを次の場所に置くと、読み取り専用で使用します（ほかの指定の仕方は [docs/3D-PREVIEW-GAMEDB.md](docs/3D-PREVIEW-GAMEDB.md)）。

```text
%USERPROFILE%\Documents\Livery-Organizer-for-FH6\game-data\fh6-gamedb.sqlite
```

ほかの場所に置いたときは、Livery Viewer for FH6 の設定画面の **「GameDB」** の欄で指定します（使えるかを確かめてから登録します。Organizerも同じ設定を使います）。

GameDBの用意の方法は案内していません。用意する場合は、利用者自身の責任で、ゲームの利用規約等を確認してください。

詳しくは [docs/3D-PREVIEW-GAMEDB.md](docs/3D-PREVIEW-GAMEDB.md) を参照してください。

## Navigator Bridge for FH6

**Navigator Bridge for FH6** は、Livery Organizer for FH6で選んだペイント位置へ、FH6本体の「マイデザイン」画面上のカーソルを移動するための任意の補助ツールです。

Organizerでは、各ペイントに次のような現在位置を表示します。

```text
#603 / #302U
```

`#603` は現在の実スロット通し番号、`#302U` はFH6「マイデザイン」の302列目・上段（U）を表します。

番号を移動対象として選択し、`F` キーまたは「FH6で選択デザインへ移動」を実行すると、OrganizerからNavigator Bridgeへ、移動先・現在の最終の実スロット番号・移動の間隔の設定を渡します。

Navigator Bridgeは、FH6「マイデザイン」の `#001U` を起点として必要な `左 / 右 / 下` のカーソル操作を計算し、FH6を前面化して前面の状態を確かめたうえで、設定された間隔でWindowsの標準入力APIからキー入力します。

主な用途は次の2つです。

1. Organizerで使いたいダウンロード済みペイントを先に探し、FH6上の該当位置へ移動して、利用者が「デザインを読み込み」を実行する
2. Organizerで整理対象を選び、FH6上で利用者が確認・削除した後、「FH6で削除済み（仮）」へ反映して残りの位置を再計算し、次の整理対象へ進む

Navigator Bridgeは任意機能です。Organizer単体でも一覧化・検索・整理・CSV / Excel出力などを利用できます。

### Organizer連携の登録

Navigator Bridgeを初めて使用するときは、Bridgeを単独起動し、**「連携を登録」** を一度実行します（Organizerの「連携の登録・解除」で「まとめて登録」を実行しても同じです）。

BridgeのGUIには次の情報を表示します。

```text
実行形式: Windows EXE
連携登録先: C:\...\Navigator-Bridge-for-FH6.exe
```

Windowsの連携登録にはBridge本体の**絶対パス**が保存されます。

そのため、次の場合は変更後のBridgeから「連携を登録」を再実行してください。

- Bridgeを別のフォルダーへ移動した
- Bridge本体のファイル名を変更した
- EXEとソースからの実行（Python）を切り替えた
- 新しい版の配布ZIPを、別のフォルダーに展開して使う（v0.5.0からの配布ZIPは、展開すると版の名前のフォルダーができます）
- v0.4.62の配布ZIPの `python` フォルダーのBridgeで登録していた

移動前に「解除」を行う必要はありません。変更後のBridgeから再登録すると、新しい場所へ登録が上書きされます。

同じフォルダー・同じファイル名のEXEを新しい版で上書きしただけの場合は、通常は再登録不要です。

詳しい仕様と操作方法は、[docs/releases/NAVIGATOR-BRIDGE-README.txt](docs/releases/NAVIGATOR-BRIDGE-README.txt) を参照してください。

## 安全性

### Livery Organizer for FH6 / Livery Viewer for FH6

Livery Organizer for FH6 と Livery Viewer for FH6 は、**FH6のGameSaveとFH6本体のゲームアセットを読み取り専用で扱います**。

解析元に対して、書き込み・削除・移動・リネーム・上書きは行いません。レポートの出力先としてGameSave配下を指定することもできません。

HTML上の「削除候補」や「FH6で削除済み（仮）」は、Organizer内で整理するための状態です。GameSave内のファイルを削除する機能ではありません。

設定ファイル、キャッシュ、生成レポート、Viewerの準備の結果は、GameSave外へ保存されます。

Organizer / Viewer / Navigator Bridgeのいずれにも、利用者のLiveryデータを外部サーバーへ送信するためのネットワーク機能はありません。Livery Viewer for FH6 が外部へ接続するのは、初めて3Dプレビューを開くときに three.js をnpmの公式配布（`registry.npmjs.org`）から取得するときだけです（ソースから動かす場合は、ほかに uv が Python のパッケージを取得します）。

### Navigator Bridge for FH6

Navigator Bridgeは、FH6のGameSave・ゲームファイル・ゲームメモリを書き換えません。

Bridgeが行うのは、FH6ウィンドウを検出して前面化し、FH6「マイデザイン」内の指定位置まで移動するためのカーソルキーをWindowsの標準入力APIから送信することです。

現在のBridgeは、前後の通常スペースを除いたウィンドウタイトルが **`Forza Horizon 6` と完全一致**し、かつそのウィンドウの所有プロセスが **`forzahorizon6.exe`** の場合だけFH6候補として扱います。条件を満たす候補が複数ある場合は自動選択せず停止します。通常の左 / 右 / 下キーは1回送信するごとに、同じ対象ウィンドウが現在も前面・タイトル完全一致・FH6プロセス所有であることを再確認し、条件を満たさなくなった時点で次の移動キーを送信しません。

通常の位置の移動で送れるキーは、次の3つだけです。

- 左
- 右
- 下

任意設定の「#001Uへ戻す」がオンのときだけ、移動の前に、固定の `Esc` と `Return` を1回ずつ送ります。Organizerや外部のURIから、任意のキーコード・キー名・キーの並びを渡すことはできません。

次の操作は自動化しません。

- 「デザインを読み込み」
- ペイントの選択
- ペイントの削除
- 確定操作

ゲーム内部の現在カーソル位置の読み取りも行いません。最終的な確認・読み込み・削除・確定操作は利用者自身がFH6上で行います。

移動を正確にするために、Bridgeの「画面の確認」（初期値は入。Bridgeの画面で切り替えられます）が入のときは、FH6の窓のうち「マイデザイン」の左端の列（選択の黄色の枠の辺り）だけを撮ります。

- 「#001Uへ戻す」でマイデザインを開き直した後、決まった時間ではなく、選択の枠が出るまで待ってから移動します。
- 移動の後、選択の枠の題名・日付を読み、移動先のペイントと合っているかを確かめます。違っていたら、差の分だけ左・右・下を送り直します（2回まで）。合わないときは止めて、窓と音で知らせます。

文字の読み取りには、Windowsに入っている文字の読み取りの機能を、Windows PowerShell から使います。撮った画像は外部へ送らず、読んだら消します。比べる相手の題名・日付は、Organizerで設定した保存データの場所から読みます（読むだけ）。画面を撮れない・読めないときは、決まった間隔でキーを送るだけの動きに戻ります。

移動の後の確かめで、枠の作成者（FH6の画面では今のゲーマータグ）が保存データの名前と違って読めたときは、「保存データの名前 → 画面の名前」を、移動の設定と同じフォルダーの `navigator-bridge-creator-sightings.json` に数えます。文字の読み違いに見える名前（`I` と `1`、`O` と `0` など）は数えません。Organizerの「作成者のまとめ」は、同じ組を2回以上読んだ物だけを候補に出し、自動では結び付けません。

**「マイデザインの全件確認」**（Bridgeの画面、またはOrganizerの「作成者のまとめ」から）は、FH6のマイデザインを #1 から最後まで見て回り、1画面で8枚ずつ題名・作成者・日付を読みます（約1,000件で2〜3分）。並びが保存データと同じか、名前が変わった作成者がいるかを知らせ、名前の組は「作成者のまとめ」の候補に出します。送るキーは左・右と、最初に #1 へ戻す固定の `Esc`・`Return` だけです。途中で止めたときは、次に #1 からやり直します。

Livery Viewer for FH6 の「バイナルグループ」の道具の **「FH6で移動」**（`F` キー）からは、FH6の「マイバイナルグループ」の画面で、選んだバイナルグループの位置へ移動します。並びは保存データのバイナルグループから読みます（読むだけ）。マイバイナルグループの画面の読み取りの値（枠の位置・色）は、まだ本物のFH6で合わせる前の値です。そのため、マイバイナルグループでは、画面で選択の枠を確かめられないときはキーを1つも送らずに止めます（`Esc` → `Return` で開き直すと #1 へ戻ることは、本物のFH6で確かめてあります）。送るキーはマイデザインと同じ（左・右・下と、固定の `Esc`・`Return`）です。

## 配布版

GitHub Releasesでは、EXEとEXEの動作に必要なファイル、日本語 / 英語のドキュメントをまとめたZIP（`Livery-Organizer-for-FH6-v0.8.2-preview.zip`）を配布します。展開すると、次のファイルが入った版の名前のフォルダーができます。

```text
Livery-Organizer-for-FH6-v0.8.2-preview\
  Livery-Organizer-for-FH6.exe
  Navigator-Bridge-for-FH6.exe
  Livery-Viewer-for-FH6\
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

前の版から更新して、新しいフォルダーから使う場合は、新しいOrganizerの「連携の登録・解除」で「まとめて登録」を実行してください（Viewerの「Organizer連携を登録」とNavigator Bridgeの「連携を登録」をそれぞれ行っても同じです。どちらの登録にも、EXEの絶対パスが保存されるため）。

Livery Viewer for FH6 は、`Livery-Viewer-for-FH6` フォルダーの中のファイルを一緒に使います。フォルダーごと置いて使い、EXEだけを別の場所へ取り出さないでください。

Livery Viewer for FH6 と Navigator Bridge for FH6 は任意機能です。使用しない場合は、起動する必要はありません。

配布ZIPには、ソースコードとPython版は含めません。ソースコードは、このリポジトリで公開しています。Windows EXEを自分でビルドするためのBuild Kitや詳細なビルド手順は、配布物にもリポジトリにも含めていません。

## このリポジトリの構成

| 場所 | 内容 |
| --- | --- |
| `src/organizer/` | Livery Organizer for FH6（Python） |
| `src/navigator_bridge/` | Navigator Bridge for FH6（Python） |
| `src/viewer/` | Livery Viewer for FH6（Python・JavaScript・Rust） |
| `docs/` | 多言語対応の方針、3DプレビューとGameDB、配布物の文書（`docs/releases/`） |
| `tests/` | テスト |

`src/viewer/tools/livery/native/lo4fh6_native/` は、Viewerの一部の計算を速くする部品のRustのソースです。配布版のViewerには、このソースから作った部品（DLL）を入れています。ソースから動かす場合はこの部品が無く、同じ計算をPythonで行います（時間は長くなります）。

## 言語・ドキュメント

Organizer・Viewer・Navigator Bridgeの利用者向け表示は、現在 **日本語** と **英語** に対応しています。言語と表示テーマは3つのツールで共有します。言語の変更は、Organizer・Navigator Bridge・Viewerの設定画面のどれも、選んだときにその画面へ反映されます（起動し直す必要はありません。レポートの作成中・Navigator Bridgeの移動中に選んだときは、終わってから切り替わります）。3Dプレビューの画面は、共有の言語の設定ではなく、Windowsの表示言語で始まり（日本語でなければ英語）、画面の右上の「表示の調整」の中の「言語」で切り替えられます。3Dプレビューの画面の配色は、暗い色だけです。生成HTML / Excelは、レポートを生成した時点のOrganizer言語を使用します。Liveryタイトル、説明、作成者名、車名、タグ、メモなどの利用者データは翻訳しません。

このプロジェクトでは、**日本語を主要ドキュメントの正本、英語を共通の第二言語**として扱います。GitHubではこの `README.md` を日本語の基準文書とし、英語は [README_EN.md](README_EN.md) を参照してください。配布ZIPにも `README_EN.txt` と `NAVIGATOR-BRIDGE-README_EN.txt` を含めます。

英語表示で不自然な表現、誤訳、用語の不統一を見つけた場合は、Issue等でのフィードバックを歓迎します。可能であれば、次のファイルに対する具体的な変更、またはPull Requestとして提案していただけると助かります。

- Organizer：`src/organizer/locales/en.py`
- Livery Viewer for FH6：設定画面は `src/viewer/viewer_gui.py` の中の対訳、3Dの画面は `src/viewer/tools/livery-inspector/locales/en.js`
- Navigator Bridge：`src/navigator_bridge/navigator-bridge-for-fh6.py` の中の対訳の表

翻訳は意味・既存用語・UIレイアウトなども確認してから反映するため、レビューや反映に時間がかかる場合があります。

今後、日本語・英語以外のUI言語が追加された場合でも、その言語専用のREADME・CHANGELOG・詳細ガイド一式を個別に維持する予定はありません。日本語を読めない場合は、英語ドキュメントを共通参照として利用してください。

開発・翻訳方針の詳細は [docs/I18N.md](docs/I18N.md) / [docs/I18N_EN.md](docs/I18N_EN.md) を参照してください。

## 動作デモ

実際に生成したHTMLの内容を匿名化・ダミー化した動作デモです。

[Livery Organizer for FH6 動作デモ](https://yomogigari.github.io/fh6-livery-organizer/fh6-livery-organizer-demo.html)

公開デモでは、安全のためNavigator Bridgeの起動とFH6へのキー入力を無効化しています。3Dプレビュー（Livery Viewer for FH6）は、公開デモでは使えません。デモの画面は、v0.8.2で生成したものです。

## 動作環境

主な対象環境は以下です。

- Windows 11
- PC版 Forza Horizon 6
- 一般的なデスクトップWebブラウザ

Livery Viewer for FH6 には、さらに次が必要です。

- WebGL2を使えるGPU
- Microsoft Edge WebView2 ランタイム（Windows 11には標準で入っています）
- 初めて3Dプレビューを開くときの、three.js の取得のためのインターネット接続

開発・動作確認は **Microsoft Store / Xbox App版** を中心に行っています。

**OrganizerについてはSteam版でも利用者から正常動作の報告があります**が、開発側でSteam環境を正式に検証したものではありません。環境によってFH6本体やセーブデータの保存先・ファイル構成などが異なる可能性があります。Navigator Bridge・Livery Viewer for FH6 もSteam環境での正式検証は行っていません。Navigator Bridgeの利用には、ウィンドウタイトルが `Forza Horizon 6` と一致し、所有プロセスをFH6本体として確認できる必要があります。

## 使い方

### 配布版（EXE）

- **Organizer**：`Livery-Organizer-for-FH6.exe` を起動します。
- **Livery Viewer for FH6**：`Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` を起動し、初回は「Organizer連携を登録」を実行します。
- **Navigator Bridge**：`Navigator-Bridge-for-FH6.exe` を起動し、初回は「連携を登録」を実行します。

OrganizerのGUIが起動したら、必要に応じて次の項目を確認して解析を実行します。

- FH6保存領域
- FH6本体のインストール先
- レポート出力先

通常は自動検出されます。

解析前にFH6を完全に終了しておくことを推奨します。

### ソースから動かす

OrganizerとNavigator Bridgeは、Python 3.12以上の標準ライブラリだけで動作します（GUIはTkinter）。このリポジトリのフォルダーで、次のように実行します。

```powershell
python src\organizer\livery-organizer-for-fh6.py
python src\navigator_bridge\navigator-bridge-for-fh6.py
```

uvを使用する場合:

```powershell
uv run src\organizer\livery-organizer-for-fh6.py
uv run src\navigator_bridge\navigator-bridge-for-fh6.py
```

Navigator Bridgeは、`src\navigator_bridge\start-navigator-bridge-quiet.vbs` から黒い窓を出さずに起動することもできます（uvが必要です）。ソースから動かすBridgeをOrganizerから使う場合は、そのBridgeを単独起動して「連携を登録」を行ってください。登録には、Bridgeを動かしているPythonの本体の `pythonw.exe`（仮想環境の起動役ではなく、黒い窓を出さない物）が保存されます。一時フォルダーやuvのキャッシュの中にあるPython、`pythonw.exe` を使えないPythonからは登録できません（理由を表示します）。

Livery Viewer for FH6 は、uvとPython 3.12を使います。`src\viewer\start-viewer-gui.cmd`（黒い窓を出さない場合は `start-viewer-gui-quiet.vbs`）を実行すると、Viewerの設定画面が開きます。初回は、uvが必要なPythonのパッケージ（Pillow・numpy・psutil・pywebview）を取得します。ソースから動かすViewerには速くする部品（DLL）が無いので、配布版より表示までの時間が長くなります。詳しくは [src/viewer/README.md](src/viewer/README.md) を参照してください。

## 生成ファイル

通常モードでは、主に次の2ファイルを生成します。

```text
livery-organizer-for-fh6.html
livery-organizer-for-fh6.xlsx
```

HTMLにはサムネイル画像が埋め込まれるため、通常はHTML単体で閲覧できます。Excelにもサムネイル画像が埋め込まれます。

必要に応じて `data` フォルダーへ解析用JSON / CSVを追加出力できます。

HTML上からユーザーデータ、判定バックアップ、CSVなどを保存する場合は、主に次のファイル名を使用します。

```text
livery-organizer-for-fh6-userdata.json
livery-organizer-for-fh6-decisions-backup.json
livery-organizer-for-fh6-decisions.csv
livery-organizer-for-fh6-decisions-filtered.csv
```

設定・キャッシュの保存場所は、配布物の [README.txt](docs/releases/README.txt) の「設定・キャッシュの保存場所」を参照してください。

## HTMLで保存される整理情報

ペイントに対する以下の情報は、ブラウザの `localStorage` に保存されます。

- 残す / 削除候補 / 未決定
- お気に入り
- 後で確認
- タグ
- メモ
- FH6で削除済み（仮）
- 一部の画面設定

これらはFH6のGameSaveへ書き戻されません。

「FH6で削除済み（仮）」は同じ生成HTML専用の一時情報で、新しくHTMLを生成した場合は引き継ぎません。

重要な整理情報は、HTML内のバックアップ機能で定期的に保存することを推奨します。

## プレビュー版としての注意

FH6の保存データやゲームアセットの内部構造は、本プロジェクトが管理する仕様ではありません。

ゲーム側のアップデート、保存形式や配置の変更、環境差などにより、解析できないデータや誤認識が発生する可能性があります。

Livery Viewer for FH6 の3D表示は、ゲームのファイルから独自に再現したもので、ゲーム内の見た目と完全には一致しません。Xbox版・PC版のゲーム画面と同じであることは確認していません。

Navigator Bridgeも、FH6内部の現在位置を読み取って補正する仕組みではありません。入力の取りこぼし、想定外の画面状態、FH6側の応答遅延などによってカーソル位置がずれる可能性があります。実行前後の位置は利用者自身で確認してください。

不具合を報告する場合は、個人情報や実際のGameSaveファイルそのものを公開しないよう注意してください。

## 非公式プロジェクト

本プロジェクトは、非公式・非営利のファンメイドツールです。

Microsoft、Xbox、Turn 10 Studios、Playground Games、Forzaとの提携・承認・後援を受けた公式ソフトウェアではありません。

ゲームの進行、競争、経済、ランキング等の自動化を目的としたツールではありません。

製品名、サービス名、商標その他の権利は、それぞれの権利者に帰属します。

利用にあたっては、利用者自身の責任で適用される規約等を確認してください。

## License

Copyright (c) 2026 yomogigari

作者: yomogigari（X: [Yomogigari](https://x.com/Yomogigari)）

このプロジェクトは [MIT License](LICENSE) の下で公開します。

MIT Licenseは、著作権表示とライセンス表示を保持することを条件に、利用・複製・改変・配布などを広く認めるパーミッシブなライセンスです。

配布版のZIPに同梱する第三者の部品とそのライセンスは、ZIPの `THIRD-PARTY-NOTICES.txt` を参照してください。

### 無保証・免責

本ソフトウェアは無保証で提供されます。

**適用法令で認められる最大限の範囲において、作者は、本ソフトウェアの使用または使用不能から生じた直接・間接の損害、データ損失、利益損失、その他一切の請求・損害・責任を負いません。**

正式な条件は [`LICENSE`](LICENSE) のMIT License本文を参照してください。

---

© 2026 yomogigari（X: [Yomogigari](https://x.com/Yomogigari)）
