# Livery Organizer for FH6 の Windows ビルドキット

**English:** [README_EN.md](README_EN.md)

Livery Organizer for FH6・Navigator Bridge for FH6・Livery Viewer for FH6 の 3 つの EXE と、配布 ZIP を、
`fh6-livery-organizer` のソースから作るキットです（Windows 用。ビルドには [Nuitka](https://nuitka.net/) を使います）。

- ソースのコピーやハッシュ値は、キットの中に持ちません。ビルドするソースは、Git のコミットで決まります。
- 画面は表示しません（作成した EXE の確認は、`--help` の実行と、Viewer の処理の振り分けの確認だけです）。

## 必要なもの

| 項目 | 説明 |
| --- | --- |
| Windows 10/11（x64） | |
| [uv](https://docs.astral.sh/uv/) | ビルド用の Python 3.12 とパッケージ（Nuitka 4.1.3・pywebview 6.2.1 など。バージョンは `build-suite.py` の `BUILD_REQUIREMENTS`）を用意します |
| git | ソースのコミット・未コミットの変更の有無を確認します |
| Rust 1.100.0（ターゲット `x86_64-pc-windows-gnu`） | Viewer の独自の DLL `lo4fh6_native.dll` をビルドします。Visual Studio は不要です。`cargo` は環境変数 `LO4FH6_CARGO`、PATH、`%USERPROFILE%\.cargo\bin` の順に探します。バージョンが違うと停止します（下の「独自の DLL（Rust）」） |
| MinGW64 | 初めて作るときに Nuitka が取得します（`--assume-yes-for-downloads`） |
| ソース | `fh6-livery-organizer` の Git の作業ツリー（下の「ソースの場所」） |

ソースには、次のものが必要です（無いときは、ビルドの前に停止します）。

- `src/organizer`・`src/navigator_bridge`・`src/viewer` のソース。
- 配布 ZIP に入れる文書：`docs/releases` の `README.txt`・`README_EN.txt`・`CHANGELOG.md`・`NAVIGATOR-BRIDGE-README.txt`・`NAVIGATOR-BRIDGE-README_EN.txt` と、`LICENSE`。
- `src/viewer` に、ビルドしたファイル（`.dll`・`.exe`・`.pyd`）と、名前に `research` を含むファイルが無いこと（あると停止します。ソースには、ビルド前のファイルだけを置きます）。
- 3 つのツールのバージョンがそろっていること（Organizer の `VERSION` が `X.Y.Z` なら、Navigator Bridge の `APP_VERSION` は `vX.Y.Z`）。

## ソースの場所

`--source-root` で、ソースの作業ツリーを渡します。省略したときは、次の順に探します。

1. キットを含む Git のリポジトリ（ソースのリポジトリの中にキットを置いたとき）
2. そのリポジトリの隣の `fh6-livery-organizer`（キットを別のリポジトリに置いたとき）

どちらにも無ければ、`--source-root` の指定を求めて停止します。

## 使い方

`build-suite.bat` をダブルクリックします（引数なし）。

- ビルドの作業（ビルド用の環境・Tcl/Tk・EXE の作成・レポート）は、キットと同じドライブの短い場所 `<ドライブ>:\lo4fh6-build\<日時>` で行います。
- 完成したファイル（配布 ZIP・配布フォルダー・ビルドの記録）は、`このフォルダー\out\<日時>\release` にもコピーします（`out\` は Git の管理外）。
- 作業の場所を短くする理由：Nuitka は作業の場所に `module.<モジュール名>.c` を作ります。その場所が Windows の上限（260 文字）を超えると、C のコンパイルが「No such file or directory」で失敗します。キットは、ビルドを始める前に、最も長いモジュール名でパスの長さを確認し、250 文字を超えるときは停止します。

引数を付けるとき（PowerShell）：

```powershell
cd <このフォルダー>
.\build-suite.bat --output-root <ドライブ>:\lo4fh6-trial --lto no
```

| 引数 | 説明 |
| --- | --- |
| `--source-root <フォルダー>` | ソースの作業ツリー（上の「ソースの場所」） |
| `--output-root <フォルダー>` | 作業と出力の場所。新しく作ります（空でないと停止します）。このときは `out\` へはコピーしません。短い場所にしてください |
| `--lto yes\|no` | リンク時の最適化。初期値は `no`（v0.9.0 から配布版もこの設定）。`yes` は以前の設定で、ビルドの時間が長くなります |
| `--release` | 配布として作ります。コミットしていない変更があるソースや、`origin/main` に入っていないコミットからは作りません。ビルドの記録の `draft` を `false` にし、ZIP の隣に `SHA256SUMS.txt` を書きます |
| `--resume` | 途中で停止した出力のフォルダーで続きから進めます（完成しているビルド用の環境・Tcl/Tk・EXE はビルドし直しません。独自の DLLは毎回 cargo で確認します） |
| `--cache-root <フォルダー>` | キャッシュの保存先（初期値は `<ドライブ>:\lo4fh6-build\_cache`）。下の「キャッシュ」 |
| `--no-exe-cache` | EXE のキャッシュを使わず、キャッシュにも残さずに作ります |

所要時間の目安（2026-12-10 の測定値。ほかの重い処理と並べないとき）：

| | キャッシュが空（すべてビルド） | 3 つとも変わっていない | 3 つが使う 1 ファイルを変えた |
| --- | --- | --- | --- |
| `--lto yes`（全体） | 約 12.5 分（749 秒） | 約 33 秒 | 約 9 分（548 秒） |
| 　Organizer・Bridge・Viewer | 125・76・495 秒 | 再利用 | 99・74・345 秒 |
| `--lto no`（全体） | 約 13.5 分（803 秒） | 約 33 秒 | 約 4.7 分（284 秒） |
| 　Organizer・Bridge・Viewer | 180・95・494 秒 | 再利用 | 69・50・129 秒 |

1 ファイルを変えたときは、C のファイルは ccache のキャッシュをほぼすべて使えます（Viewer 458/459・Organizer 27/29・Bridge 14/16）。`--lto yes` では Viewer の LTO のリンクを毎回行うので、既定の `--lto no` のほうが速く作れます。
ビルドの記録（`BUILD-INPUTS.json`）の `timings_seconds` に、段階ごとの時間（独自の DLL・EXE ごと・全体）を書きます。

### キャッシュ

ビルドの時間を短くするため、次のものを `--cache-root` に保存して再利用します。

- **EXE**：EXE ごとに、Nuitka へ渡す入力のハッシュ値をキャッシュのキーにします。入力は、作業の場所へコピーしたファイルの内容・Nuitka の引数・ビルドの環境に入ったすべてのパッケージとバージョン（`uv pip freeze`）・Python のバージョン・Tcl/Tk・キットの `assets`・`build-suite.py` です。保存するときに中のファイルのハッシュ値を記録し、使う前に確認します（違えばビルドし直します）。同じキーのキャッシュがあれば、ビルドせずにコピーします。EXE ごとに新しい 3 つまで残します。
  Viewer のバージョン情報（`lo4fh6-build-identity.json`、ソースのコミットを含む）はキーに含めず、ビルドの後に配布フォルダーへ書きます。ソースのコミットが変わっても、Viewer のソースが同じなら作り直しません。
- **独自の DLL（Rust）**：ビルドのフォルダーを残し、cargo の差分ビルドを使います。ソースの内容が前と違えば、ビルドのフォルダーを空にします（cargo の更新日時の判定に頼りません）。DLL のハッシュ値は毎回確認します。
  ソースが同じなら cargo は何もしません。変わったときは crate 全体を作り直します（約 20 秒）。外部の crate が無く、DLL をソースの `DLL_SHA256` と同じバイト列にするため `lto`・`codegen-units = 1`・`incremental = false` で作るので、これより細かい単位では再利用できません。
- **Tcl/Tk**：Python のバージョンごとに残します。
- **C のファイル（ccache）**：Nuitka が作る C のファイルを 1 ファイルずつ再利用します。保存先は `<cache-root>\ccache`（上限 4 GB）。ccache の本体は、Nuitka が取得する WinLibs の GCC 15.2.0 に入っている ccache 4.12.3 を使い、SHA-256 を確認します（`build-suite.py` の `CCACHE_SHA256`。Nuitka のバージョンを上げて GCC の配布が変わったら、この値も更新します）。
  作業の場所は毎回違うので、`CCACHE_BASEDIR` に作業と出力のフォルダーを指定し、その中のパスを相対パスとして比較します（指定しないと、場所が違うだけでキャッシュを使えません）。ソースの 1 ファイルを変えたときは、そのモジュールの C のファイルだけをコンパイルし直します。キャッシュのヒット・ミスの数はビルドの記録の `exe_cache` の `ccache` に書きます。
  毎回行うのは、Nuitka の Python の処理（最適化と C の生成。Viewer 約 2 分・Organizer 約 40 秒・Bridge 約 20 秒）と、リンク（`--lto yes` では LTO のコンパイルを含みます）です。
  Nuitka のビルドフォルダー（`.build`）は残しません（Nuitka は毎回すべての C のファイルを生成し直すので、残しても ccache より速くなりません）。GCC 15 のインクリメンタル LTO（`-flto-incremental`）は、Windows ではファイルのロックが使えないという警告が出て、試したときも再利用されなかったので使いません。
  ccache はビルド用のツールで、配布物には入りません（第三者の表示には載せません）。

再利用したかどうかと EXE ごとのキーは、ビルドの記録（`BUILD-INPUTS.json`）の `exe_cache` に書きます。

`uv run` から直接実行することもできます。

```powershell
uv run --no-project --python 3.12 python -X utf8 build-suite.py --output-root <ドライブ>:\lo4fh6-trial
```

## 出力

`<作業の場所>\release\`に、次のファイルができます（ダブルクリックでビルドしたときは、`このフォルダー\out\<日時>\release\` にも同じものができます）。

| ファイル | 内容 |
| --- | --- |
| `Livery-Organizer-for-FH6-v<バージョン>.zip` | 配布 ZIP。下のフォルダーを、フォルダーごと収めます。<バージョン> は 3 つのツールに共通のバージョンで、Organizer の `VERSION` から読みます |
| `Livery-Organizer-for-FH6-v<バージョン>\Livery-Organizer-for-FH6.exe` | 1 ファイル形式 |
| `Livery-Organizer-for-FH6-v<バージョン>\Navigator-Bridge-for-FH6.exe` | 1 ファイル形式 |
| `Livery-Organizer-for-FH6-v<バージョン>\Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` | フォルダー形式（自分自身を何度も起動するため、起動のたびに展開しないようにしています）。独自の DLL `tools\livery\native\lo4fh6_native.dll` を含みます。pywebview の Android 用のファイル（`pywebview-android.jar`）は入れません |
| `Livery-Organizer-for-FH6-v<バージョン>\THIRD-PARTY-NOTICES.txt` | 同梱する第三者のコンポーネントの一覧とライセンスの文書（下の「ライセンスの文書」） |
| `Livery-Organizer-for-FH6-v<バージョン>\README.txt` ほか | ソースの `docs/releases` の文書と、`LICENSE`（`LICENSE.txt` として） |
| `BUILD-INPUTS.json` | ビルドの記録（ZIP には入れません）。ソースのフォルダーの名前・`origin` の URL・コミット・未コミットの変更の有無、パッケージと Rust のバージョン、入力と出力と ZIP の SHA-256。PC のパスは書きません |
| `SHA256SUMS.txt`（`--release` のときだけ） | ZIP の SHA-256（`sha256sum` と同じ形式）。ZIP と一緒に公開します |

作業の場所には、ほかにビルド用の環境（`.build-venv`）・Tcl/Tk のコピー（`.build-tk`）・作業のフォルダー（`build-work`）・Nuitka のレポート（`build-reports`）ができます。これらには PC のパスが入るので、配布しません。

## 独自の DLL（Rust）

- ソースは `src/viewer/tools/livery/native/lo4fh6_native`（外部の crate を使わない cdylib。標準ライブラリは使います）。
- キットは、ソースを作業の場所へコピーして `cargo build --release --locked --target x86_64-pc-windows-gnu` で作ります。
  同じソースから同じバイト列になるよう、場所（`--remap-path-prefix`）・時刻（`SOURCE_DATE_EPOCH=0`・`--no-insert-timestamp`）・ベースアドレス（`--image-base=0x6b4f0000`）による違いが出ないようにします。
- ビルドした DLL の SHA-256 が、ソースの `src/viewer/tools/livery/native_kernels.py` の `DLL_SHA256` と同じでなければ停止します（Viewer は違う DLL を読み込みません）。
- DLL は Viewer の EXE のフォルダーにだけ入れます（`--include-data-files`。`--include-data-dir` は DLL を外します）。作った後に、EXE のフォルダーの DLL のハッシュ値も確認します。
- ソースから動かすとき（DLL が無いとき）は、`native_kernels.py` が Python で同じ計算をします。

## Viewer の EXE の作り方の注意

- Nuitka 4.1.3 の pywebview 用の処理は、pywebview 6 の `webview.platforms.win32` を外します（起動時に「pythonnet cannot be loaded」のエラーになります）。明示して含めると、衝突してビルドが失敗します。
  そのため `--disable-plugin=pywebview --include-package=webview --include-package-data=webview` とし、Windows 以外の画面のモジュールは `--nofollow-import-to` で外します。
- Viewer は Tkinter を使わないので `--nofollow-import-to=tkinter` で外します。
- Viewer の EXE のアイコンは `assets/livery-viewer-for-fh6.ico` です。同じ ICO の SHA-256 を、ソースの `src/viewer/viewer_app_icon.py` の `APP_ICON_SHA256` に書いています（ウィンドウのアイコン）。違うときは停止します。
- 画面の HTML・JavaScript（`tools/livery-inspector`）、バイナルグループの画面のページ（`tools/vinyl-group-viewer`）、材質の表（`tools/livery/*.json`）、`organizer-preview-request.schema.json` をデータとして含めます。
- バイナルグループの画面（`--lo4fh6-run=vinyl-groups`）は、処理の振り分けの中で読み込むので、`--include-module=vinyl_group_viewer --include-package=vinyl_groups` で名前を指定します。
- Organizer の EXE の `--help` は、出力をパイプへ回すと Windows の既定の文字コード（cp932）で「¥」を出力できずにエラーになります。キットの確認では `PYTHONIOENCODING=utf-8` を付けて動かします。

## ライセンスの文書

`tools/collect-third-party-notices.py` が、ビルド用の環境から `THIRD-PARTY-NOTICES.txt` を作ります。

- Python のパッケージは、配布情報（dist-info）のライセンスのファイルから集めます。
- 配布情報に本文が無いコンポーネント（WebView2 の SDK・proxy_tools・MinGW-w64 のランタイム・GCC の例外）は、`licenses/` に収めた元の本文を使います（出典は `licenses/README.md`）。
- Rust の標準ライブラリの本文は、ビルドに使った Rust の配布物から、Nuitka のランタイムと Nuitka が内蔵する Zstandard の本文は、ビルド用の環境の Nuitka の配布物から取り込みます。
- 本文が見つからないものは「要確認」と書き、表示せずに省くことはしません。ビルドの後に、`THIRD-PARTY-NOTICES.txt` に「要確認」が無いことを確認してください（ビルドの出力の「要確認 N か所」）。
- MinGW64 のバージョンは、Nuitka が取得するもので決まります（GCC 15.2.0・MinGW-w64 13.0.0 で確認しています）。バージョンが変わったら、`licenses/` の MinGW-w64 の本文も同じバージョンのものに差し替え、`collect-third-party-notices.py` のバージョンの表記も修正します。

## 公開してよいかの検査

`tools/check-publishable.py` は、キットのフォルダー（と、渡したビルドの記録）に、PC の絶対パス・メールアドレス・非公開のリポジトリの名前・認証情報などが入っていないかを調べます（読み取り専用）。
製品や作者に固有の語は、`--deny-list` に一覧のファイル（1 行に 1 つの正規表現）を渡して追加します。

```powershell
uv run --no-project --python 3.12 python -X utf8 tools\check-publishable.py --deny-list <一覧のファイル>
uv run --no-project --python 3.12 python -X utf8 tools\check-publishable.py <出力>\release\BUILD-INPUTS.json --deny-list <一覧のファイル>
```

検出が 0 件なら、終了コードは 0 です。

## フォルダーの中身

| ファイル・フォルダー | 説明 |
| --- | --- |
| `build-suite.bat` | ダブルクリックで起動するファイル（`uv run` で `build-suite.py` を動かす） |
| `build-suite.py` | ビルドの本体 |
| `tools/prepare-tk-runtime.py` | ビルド用の Python の Tcl/Tk をコピーする（Organizer・Navigator Bridge の画面で使います） |
| `tools/collect-third-party-notices.py` | `THIRD-PARTY-NOTICES.txt` を作る |
| `tools/check-publishable.py` | 公開してよいかの検査 |
| `licenses/` | 配布情報に本文が無いコンポーネントのライセンスの本文（元の本文のまま）と、その出典 |
| `assets/` | 3 つの EXE のアイコン |
| `README.md`・`README_EN.md` | この説明（日本語・英語） |

## ライセンス

- このキット（スクリプト・ツール・アイコン）は、`fh6-livery-organizer` のリポジトリの [`LICENSE`](https://github.com/yomogigari/fh6-livery-organizer/blob/main/LICENSE)（MIT License、Copyright (c) 2026 yomogigari）に従います。ビルドした EXE のバージョン情報にある著作権の表示（`build-suite.py` の `COPYRIGHT`）も同じです。
- `licenses/` のファイルは、配布物に含む第三者のコンポーネントのライセンスの本文です。このキットのライセンスの対象ではなく、それぞれの本文の条件に従います（出典は `licenses/README.md`）。
