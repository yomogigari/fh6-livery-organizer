# Livery Viewer for FH6 とGameDB

**Livery Viewer for FH6** は、FH6のGameDB（ゲームのデータベースを復号したSQLiteのファイル）があると、3Dプレビューをより正確に表示できます。GameDBは任意です。無くても3Dプレビューは表示できます。

GameDBは、配布物にもリポジトリにも含めません。Livery Viewer for FH6 と Livery Organizer for FH6 は、GameDBを作成・復号・コピー・変更しません。GameDBの用意の方法は案内していません。用意する場合は、利用者自身の責任で、ゲームの利用規約等を確認してください。

## GameDBで変わるところ

| 部分 | GameDBがあるとき | GameDBが無いとき |
| --- | --- | --- |
| ゲームのロゴのステッカー | GameDBを使って画像を探し、表示します。 | 省いて表示します。 |
| ホイールとタイヤ | GameDBで、ゲームのホイールとタイヤの位置・寸法・種類を求めて表示します。 | ゲームのファイルから位置と大きさを求めて、その車のホイールと一般的なタイヤを表示します。求められない車は簡易的な形で表示します。 |
| ホイールの大きさの選択 | 前後のリムの径とタイヤの幅を、ゲームの中で選べる値から選べます。 | 選べません（理由を表示します）。 |

- GameDBが無いために省いたり推定したりしたときは、プレビュー画面の上に注意を表示します。
- GameDBがゲームより古く、新しい車が入っていないときは、その車だけGameDBが無いときと同じ表示にします（ロゴのステッカーにはGameDBを使います）。
- ボディキットの名前（「ボディキット（Rocket Bunny）」「フロントバンパー（Forza Horizon 6）」など、ゲーム内の名前）は、GameDBから取得します。GameDBが無いときは「キット1」のような番号になります。
- ゲームに無いステッカー（FH6以外から取り込んだペイントなど）は、GameDBがあっても省き、同じく注意を表示します。
- GameDBの位置が、車体のデータにある位置から大きく外れるときは、ホイールを車体のデータの位置のまま表示します。

GameDBを使うのは3Dプレビューだけです。Organizerの一覧化・検索・整理、HTML / Excelの生成、Navigator Bridgeには必要ありません。

## GameDBを置く場所

用意したGameDBは、次の名前で、次の場所に置くと、指定しなくても使います。

```text
ドキュメント\Livery-Organizer-for-FH6\game-data\fh6-gamedb.sqlite
```

「ドキュメント」を別のドライブやOneDriveへ移しているときは、移した先の「ドキュメント」の中に置いてください（通常は `%USERPROFILE%\Documents` です。移した先に無いときは、こちらも確認します）。

- ほかの場所に置いたときは、Livery Viewer for FH6 の設定画面の「GameDB」の欄で指定します（下の「Viewerの設定画面で指定する」）。GameDBを指定する欄はViewerの設定画面だけにあります。Organizerには欄はありませんが、Viewerで指定したGameDBをOrganizerも使います。
- 同じフォルダーに置いた `fh6-gamedb-*.sqlite` の形の名前のファイルも使います。`fh6-gamedb.sqlite` が無い（使えない）ときは、更新日時の新しいものから順に確認し、使えるものを使います。
- GameDBは読み取り専用で開きます。書き換えません。
- GameDBを後から置いた場合も、次に3Dプレビューを開くときから使います。

### GameDBを移動・削除したとき

Organizerは、レポートを作るときにGameDBを探し、見つけた場所をレポートに記録します。レポートから3Dプレビューを開くと、Viewerは記録された場所のGameDBを使います。

そのため、レポートを作った後にGameDBを移動・削除すると、そのレポートからは3Dプレビューを開けません（理由は `%LOCALAPPDATA%\Livery Organizer for FH6\PreviewBridge\preview-bridge.log` に記録されます）。GameDBを移動・削除したときは、Organizerでレポートを作り直してください（Viewerの設定画面で指定していた場合は、その欄も指定し直してください）。

## GameDBを探す順

Viewerは次の順にGameDBを探し、最初に見つかった使えるものを使います。ドライブ全体を検索することはしません。Organizerも、レポートを作るときに2～6の順で探します。

1. 起動のときの指定（Organizerのレポートから開いたときは、レポートに記録された場所）
2. 環境変数 `LO4FH6_GAMEDB`
3. 3つのツールの共有設定 `%APPDATA%\Livery-Organizer-for-FH6\desktop-suite-settings.json` の `paths.gamedb_file`（Viewerの設定画面の「GameDB」の欄で設定できます）
4. 以前の形の設定 `%LOCALAPPDATA%\Livery Organizer for FH6\PreviewBridge\preview-settings.json` に記録された場所
5. `ドキュメント\Livery-Organizer-for-FH6\game-data\fh6-gamedb.sqlite`
6. 5と同じフォルダーの `fh6-gamedb-*.sqlite`（更新日時の新しい順）

「ドキュメント」を移しているときは、5・6を移した先で探し、無ければ `%USERPROFILE%\Documents` の中でも同じように探します。

「使える」とは、ファイルがあり、SQLiteのファイルで、必要な車の表がそろっていることです。

- 1と2が使えないとき（ファイルが無い・SQLiteのファイルでない・必要な表が無い）は、エラーで停止します。1は、レポートを作り直すか、指定を修正してください。2は、環境変数を修正するか、削除してください（2が使えないときは、Organizerもレポートに3Dプレビューを付けません）。
- 3～6が使えないときは、飛ばして次を確認します。どれも使えないときは、GameDBが無いときの表示になります。

## Viewerの設定画面で指定する

Livery Viewer for FH6 の設定画面（`Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` を開く）の「GameDB」の欄で指定できます。

- 「参照...」から選ぶか、場所を入力して確定すると、使えるかを確認してから登録します（上の3。Organizerも同じ設定を使います）。使えないときは登録せず、理由を表示します。
- 「設定を解除」で登録を解除します。GameDBのファイルは削除しません。
- 欄の下に、現在使うGameDBと状態（この欄で指定したもの・既定の場所で見つけたもの・環境変数で指定したもの・未設定・使えない理由）を表示します。
- **「GameDB を使う」** を外すと、GameDBの場所の設定を残したまま、GameDBを使わずに表示します（次に開くプレビューから反映します）。

## ソースから動かす場合

ソースから動かす場合は、`src\viewer\organizer_preview_bridge.py` に次の引数を付けて動かすと、GameDBの場所を登録・解除できます（上の3と4に書きます）。ソースから動かすときの準備は、[src/viewer/README.md](../src/viewer/README.md) を参照してください。

| 引数 | 内容 |
| --- | --- |
| `--remember-database <GameDBのファイル>` | 確認してから登録します。ファイルのコピーは作りません。 |
| `--forget-database` | 登録を解除します。GameDBのファイルは削除しません。 |
| `--show-database` | 現在使うGameDBの場所と、どこで見つけたかを表示します。 |

`--database <GameDBのファイル>` を付けると、その起動だけ、指定したGameDBを使います（上の1）。
