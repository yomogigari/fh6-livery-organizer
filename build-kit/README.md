# Livery Organizer for FH6 の Windows ビルドキット

**English:** [README_EN.md](README_EN.md)

Livery Organizer for FH6・Navigator Bridge for FH6・Livery Viewer for FH6 の 3 つの EXE と、配布の ZIP を、
`fh6-livery-organizer` のソースから作るキットです（Windows 用。作るのは [Nuitka](https://nuitka.net/)）。

- ソースの写しや照合値は、キットの中に持ちません。作るソースは、ソースの Git のコミットで決まります。
- 画面は出しません（作った EXE の確かめは `--help` と、Viewer の役割の振り分けだけです）。

## 要る物

| 物 | 説明 |
| --- | --- |
| Windows 10/11（x64） | |
| [uv](https://docs.astral.sh/uv/) | 作成用の Python 3.12 と部品（Nuitka 4.1.3・pywebview 6.2.1 など。版は `build-suite.py` の `BUILD_REQUIREMENTS`）を用意します |
| git | ソースのコミット・未コミットの変更の有無を読みます |
| Rust 1.100.0（形 `x86_64-pc-windows-gnu`） | Viewer の自前の部品 `lo4fh6_native.dll` を作ります。Visual Studio は要りません。`cargo` は環境変数 `LO4FH6_CARGO`、PATH、`%USERPROFILE%\.cargo\bin` の順に探します。版が違うと止まります（下の「自前の部品」） |
| MinGW64 | 初めて作るときに Nuitka が取得します（`--assume-yes-for-downloads`） |
| ソース | `fh6-livery-organizer` の Git の作業ツリー（下の「ソースの場所」） |

ソースには、次の物が要ります（無いと、作る前に止まります）。

- `src/organizer`・`src/navigator_bridge`・`src/viewer` のソース。
- 配布の ZIP に入れる文書：`docs/releases` の `README.txt`・`README_EN.txt`・`CHANGELOG.md`・`NAVIGATOR-BRIDGE-README.txt`・`NAVIGATOR-BRIDGE-README_EN.txt` と、`LICENSE`。
- `src/viewer` に、作った物（`.dll`・`.exe`・`.pyd`）と、名前に `research` を含むファイルが無いこと（あると止まります。ソースには EXE にする前の物だけを置きます）。
- 3 つのツールの版がそろっていること（Organizer の `VERSION` が `X.Y.Z` なら、Navigator Bridge の `APP_VERSION` は `vX.Y.Z`）。

## ソースの場所

`--source-root` で、ソースの作業ツリーを渡します。省いたときは、次の順に探します。

1. キットを含む Git のリポジトリ（ソースのリポジトリの中にキットを置いたとき）
2. そのリポジトリの隣の `fh6-livery-organizer`（キットを別のリポジトリに置いたとき）

どちらにも無ければ、`--source-root` を求めて止まります。

## 使い方

`build-suite.bat` をダブルクリックします（引数なし）。

- 作る作業（作成用の環境・Tcl/Tk・EXE の作成・報告）は、キットと同じドライブの短い場所 `<ドライブ>:\lo4fh6-build\<日時>` で行います。
- 出来上がった物（配布の ZIP・配布のフォルダー・作成の記録）は、`このフォルダー\out\<日時>\release` にも写します（`out\` は Git の管理外）。
- 作る場所を短くする理由：Nuitka は作業の場所に `module.<部品の名前>.c` を作ります。その場所が Windows の上限（260 文字）を超えると、C のコンパイルが「No such file or directory」で止まります。キットは、作り始める前に、いちばん長い部品の名前で場所の長さを確かめ、250 文字を超えれば止めます。

引数を付けるとき（PowerShell）：

```powershell
cd <このフォルダー>
.\build-suite.bat --output-root <ドライブ>:\lo4fh6-trial --lto no
```

| 引数 | 説明 |
| --- | --- |
| `--source-root <フォルダー>` | ソースの作業ツリー（上の「ソースの場所」） |
| `--output-root <フォルダー>` | 作る作業と出力の場所。新しく作ります（空でないと止まります）。このときは `out\` へは写しません。短い場所にしてください |
| `--lto yes\|no` | リンク時の最適化。既定は `no`（v0.9.0 から配布もこの作り方）。`yes` は前の作り方で、作る時間が長い |
| `--release` | 配布として作ります。コミットしていない変更があるソースや、`origin/main` に入っていないコミットからは作りません。作成の記録の `draft` を `false` にし、ZIP の隣に `SHA256SUMS.txt` を書きます |
| `--resume` | 途中で止まった出力のフォルダーで続きから進めます（できている作成用の環境・Tcl/Tk・EXE は作り直しません。自前の部品は毎回 cargo で確かめます） |
| `--cache-root <フォルダー>` | 使い回しの置き場（既定は `<ドライブ>:\lo4fh6-build\_cache`）。下の「使い回し」 |
| `--no-exe-cache` | EXE を使い回さず、置き場にも残さずに作ります |

所要時間の目安（2026-12-10 に測った値。ほかの重い処理と並べないとき）：

| | 置き場が空（全部を作る） | 3 つとも変わっていない | 3 つが使う 1 ファイルを変えた |
| --- | --- | --- | --- |
| `--lto yes`（全体） | 約 12.5 分（749 秒） | 約 33 秒 | 約 9 分（548 秒） |
| 　Organizer・Bridge・Viewer | 125・76・495 秒 | 使い回し | 99・74・345 秒 |
| `--lto no`（全体） | 約 13.5 分（803 秒） | 約 33 秒 | 約 4.7 分（284 秒） |
| 　Organizer・Bridge・Viewer | 180・95・494 秒 | 使い回し | 69・50・129 秒 |

1 ファイルを変えたときは、C のファイルは ccache でほぼ全部当たります（Viewer 458/459・Organizer 27/29・Bridge 14/16）。`--lto yes` では Viewer の LTO のリンクが毎回かかるので、既定の `--lto no` のほうが速く作れます。
作成の記録（`BUILD-INPUTS.json`）の `timings_seconds` に、段ごとの時間（自前の部品・EXE ごと・全体）を書きます。

### 使い回し

作り直しを減らすため、次の物を置き場（`--cache-root`）に残して使い回します。

- **EXE**：EXE ごとに、Nuitka へ渡す材料の照合値を鍵にします。材料は、作る作業の場所へ写したファイルの中身・Nuitka の引数・作成の環境に入ったすべての部品と版（`uv pip freeze`）・Python の版・Tcl/Tk・キットの `assets`・`build-suite.py` です。置くときに中のファイルの照合値を記録し、使う前に確かめます（違えば作り直します）。同じ鍵の物があれば作らずに写します。EXE ごとに新しい 3 つまで残します。
  Viewer の版の情報（`lo4fh6-build-identity.json`、ソースのコミットを含む）は鍵から外し、作った後の配布のフォルダーへ書きます。ソースのコミットが変わっても、Viewer のソースが同じなら作り直しません。
- **自前の部品（Rust）**：作る場所を残し、cargo の差分の作成を使います。ソースの中身が前と違えば作る場所を空にします（cargo の更新日時の判断に頼りません）。DLL の照合値は毎回確かめます。
  ソースが同じなら cargo は何もしません。変わったときは crate 全体を作り直します（約 20 秒）。外の crate が無く、DLL をソースの `DLL_SHA256` と同じバイト列にするため `lto`・`codegen-units = 1`・`incremental = false` で作るので、これより細かくは使い回せません。
- **Tcl/Tk**：Python の版ごとに残します。
- **C のファイル（ccache）**：Nuitka が作る C のファイルを 1 ファイルずつ使い回します。置き場は `<cache-root>\ccache`（上限 4 GB）。ccache の本体は、Nuitka が取ってくる WinLibs の GCC 15.2.0 に入っている ccache 4.12.3 を使い、SHA-256 を確かめます（`build-suite.py` の `CCACHE_SHA256`。Nuitka の版を上げて GCC の配布が変わったら合わせます）。
  作る作業の場所は毎回違うので、`CCACHE_BASEDIR` を作る作業と出力のフォルダーにして、その中の場所を相対にして照合します（付けないと、場所が違うだけで全部が外れます）。ソースの 1 ファイルを変えたときは、その部品の C のファイルだけをコンパイルし直します。当たり・外れの数は作成の記録の `exe_cache` の `ccache` に書きます。
  毎回かかるのは、Nuitka の Python の段（最適化と C の生成。Viewer 約 2 分・Organizer 約 40 秒・Bridge 約 20 秒）と、リンク（`--lto yes` では LTO のコンパイルを含みます）です。
  Nuitka の作る場所（`.build`）は残しません（Nuitka は毎回すべての C のファイルを作り直してから渡すので、残しても ccache より減りません）。GCC 15 の増分の LTO（`-flto-incremental`）は、Windows ではファイルの鍵が使えないと警告が出て、試しでも使い回されなかったので使いません。
  ccache は作成の道具で、配布物には入りません（第三者の表示には載せません）。

使い回したかどうかと EXE ごとの鍵は、作成の記録（`BUILD-INPUTS.json`）の `exe_cache` に書きます。

`uv run` から直接動かすこともできます。

```powershell
uv run --no-project --python 3.12 python -X utf8 build-suite.py --output-root <ドライブ>:\lo4fh6-trial
```

## 出力

`<作る作業の場所>\release\`（ダブルクリックで作ったときは、`このフォルダー\out\<日時>\release\` にも同じ物）

| ファイル | 内容 |
| --- | --- |
| `Livery-Organizer-for-FH6-v<版>.zip` | 配布の ZIP。下のフォルダーを、フォルダーの名前を先頭にして収めます。<版> は 3 つのツールの共通の版で、Organizer の `VERSION` から読みます |
| `Livery-Organizer-for-FH6-v<版>\Livery-Organizer-for-FH6.exe` | 1 ファイル形式 |
| `Livery-Organizer-for-FH6-v<版>\Navigator-Bridge-for-FH6.exe` | 1 ファイル形式 |
| `Livery-Organizer-for-FH6-v<版>\Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` | フォルダー形式（自分自身を何度も起動し直すため、毎回の展開を避けます）。自前の部品 `tools\livery\native\lo4fh6_native.dll` を含みます。pywebview の Android 用の部品（`pywebview-android.jar`）は入れません |
| `Livery-Organizer-for-FH6-v<版>\THIRD-PARTY-NOTICES.txt` | 同梱する第三者の部品の一覧とライセンスの文書（下の「ライセンスの文書」） |
| `Livery-Organizer-for-FH6-v<版>\README.txt` ほか | ソースの `docs/releases` の文書と、`LICENSE`（`LICENSE.txt` として） |
| `BUILD-INPUTS.json` | 作成の記録（ZIP には入れません）。ソースのフォルダーの名前・`origin` の URL・コミット・未コミットの変更の有無、部品と Rust の版、入力と出力と ZIP の SHA-256。PC の場所は書きません |
| `SHA256SUMS.txt`（`--release` のときだけ） | ZIP の SHA-256（`sha256sum` と同じ形）。ZIP と一緒に載せます |

作る作業の場所には、ほかに作成用の環境（`.build-venv`）・Tcl/Tk の写し（`.build-tk`）・作業のフォルダー（`build-work`）・Nuitka の報告（`build-reports`）ができます。これらには PC の場所が入るので、配布しません。

## 自前の部品（Rust）

- ソースは `src/viewer/tools/livery/native/lo4fh6_native`（外の crate を使わない cdylib。標準ライブラリは使います）。
- キットは、ソースを作業の場所へ写して `cargo build --release --locked --target x86_64-pc-windows-gnu` で作ります。
  同じソースから同じバイト列になるよう、場所（`--remap-path-prefix`）・時刻（`SOURCE_DATE_EPOCH=0`・`--no-insert-timestamp`）・基準の番地（`--image-base=0x6b4f0000`）の揺れを入れません。
- 作った DLL の SHA-256 が、ソースの `src/viewer/tools/livery/native_kernels.py` の `DLL_SHA256` と同じでなければ止まります（Viewer は違う DLL を読み込みません）。
- DLL は Viewer の EXE のフォルダーにだけ入れます（`--include-data-files`。`--include-data-dir` は DLL を外します）。作った後に、EXE のフォルダーの DLL の照合値も確かめます。
- ソースから動かすとき（DLL が無いとき）は、`native_kernels.py` が Python で同じ計算をします。

## Viewer の EXE の作り方の注意

- Nuitka 4.1.3 の pywebview 用の処理は、pywebview 6 の `webview.platforms.win32` を外します（起動時に「pythonnet cannot be loaded」で止まります）。明示して含めると衝突で止まります。
  そのため `--disable-plugin=pywebview --include-package=webview --include-package-data=webview` とし、Windows 以外の画面の部品は `--nofollow-import-to` で外します。
- Viewer は Tkinter を使わないので `--nofollow-import-to=tkinter` で外します。
- Viewer の EXE のアイコンは `assets/livery-viewer-for-fh6.ico` です。同じ ICO の SHA-256 を、ソースの `src/viewer/viewer_app_icon.py` の `APP_ICON_SHA256` に書いています（窓のアイコン）。違えば止まります。
- 画面の HTML・JavaScript（`tools/livery-inspector`）、バイナルグループを見る道具のページ（`tools/vinyl-group-viewer`）、材質の表（`tools/livery/*.json`）、`organizer-preview-request.schema.json` をデータとして含めます。
- バイナルグループを見る道具（`--lo4fh6-run=vinyl-groups`）は、役割の振り分けの中で読み込むので、`--include-module=vinyl_group_viewer --include-package=vinyl_groups` で名前を指定します。
- Organizer の EXE の `--help` は、出力をパイプへ回すと Windows の既定の文字コード（cp932）で「¥」を書けずに止まります。キットの確かめでは `PYTHONIOENCODING=utf-8` を付けて動かします。

## ライセンスの文書

`tools/collect-third-party-notices.py` が、作成用の環境から `THIRD-PARTY-NOTICES.txt` を作ります。

- Python の部品は、配布情報（dist-info）のライセンスのファイルから集めます。
- 配布情報に本文が無い部品（WebView2 の SDK・proxy_tools・MinGW-w64 の実行時の部品・GCC の例外）は、`licenses/` に収めた元の本文を使います（出どころは `licenses/README.md`）。
- Rust の標準の部品の本文は、作るのに使った Rust の配布物から、Nuitka の実行時の部品と Nuitka が内蔵する Zstandard の本文は、作成用の環境の Nuitka の配布物から収めます。
- 見つからない物は「要確認」と書き、黙って省きません。作った後に、`THIRD-PARTY-NOTICES.txt` に「要確認」が無いことを確かめてください（作成の出力の「要確認 N か所」）。
- MinGW64 の版は、Nuitka が取得する物で決まります（GCC 15.2.0・MinGW-w64 13.0.0 で確かめています）。版が変わったら、`licenses/` の MinGW-w64 の本文も同じ版の物に取り直し、`collect-third-party-notices.py` の版の表記も直します。

## 公開してよいかの検査

`tools/check-publishable.py` は、キットのフォルダー（と、渡した作成の記録）に、PC の絶対パス・メールアドレス・非公開のリポジトリの名前・秘密の値などが入っていないかを調べます（読むだけ）。
製品ごと・人ごとの語は、`--deny-list` に一覧のファイル（1 行に 1 つの正規表現）を渡して足します。

```powershell
uv run --no-project --python 3.12 python -X utf8 tools\check-publishable.py --deny-list <一覧のファイル>
uv run --no-project --python 3.12 python -X utf8 tools\check-publishable.py <出力>\release\BUILD-INPUTS.json --deny-list <一覧のファイル>
```

見つけた物が 0 件なら、終わりのコードは 0 です。

## フォルダーの中身

| 物 | 説明 |
| --- | --- |
| `build-suite.bat` | ダブルクリックの入口（`uv run` で `build-suite.py` を動かす） |
| `build-suite.py` | 作成の本体 |
| `tools/prepare-tk-runtime.py` | 作成用の Python の Tcl/Tk を写す（Organizer・Navigator Bridge の画面の部品） |
| `tools/collect-third-party-notices.py` | `THIRD-PARTY-NOTICES.txt` を作る |
| `tools/check-publishable.py` | 公開してよいかの検査 |
| `licenses/` | 配布情報に本文が無い部品のライセンスの本文（元の本文のまま）と、その出どころ |
| `assets/` | 3 つの EXE のアイコン |
| `README.md`・`README_EN.md` | この説明（日本語・英語） |

## ライセンス

- このキット（台本・道具・アイコン）は、`fh6-livery-organizer` のリポジトリの [`LICENSE`](https://github.com/yomogigari/fh6-livery-organizer/blob/main/LICENSE)（MIT License、Copyright (c) 2026 yomogigari）に従います。作った EXE の版の情報の著作権の表示（`build-suite.py` の `COPYRIGHT`）も同じです。
- `licenses/` のファイルは、配布物に含む第三者の部品のライセンスの本文です。このキットのライセンスの対象ではなく、それぞれの本文の条件に従います（出どころは `licenses/README.md`）。
