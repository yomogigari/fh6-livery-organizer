# licenses（配布物の部品の配布情報に入っていないライセンスの本文）

`tools/collect-third-party-notices.py` は、各部品の配布情報（dist-info）からライセンスの本文を集めます。
配布情報に本文が無い部品は、ここの本文を使います。どれも元の配布物・作者のリポジトリの本文をそのままコピーしたもので、変更していません。
部品のバージョンを上げたときは、同じバージョンの本文を取得し直してください（ファイル名にバージョンを入れています。バージョンが合わないと「要確認」になります）。

| ファイル | 出典（取得日は各行。書いていないものは 2026-11-18） | SHA-256 |
|---|---|---|
| `Microsoft.Web.WebView2-1.0.3856.49-LICENSE.txt` | NuGet の `Microsoft.Web.WebView2` 1.0.3856.49（https://www.nuget.org/api/v2/package/Microsoft.Web.WebView2/1.0.3856.49 、配布物の SHA-256 `bc0f76eb911b569838dc4aa8f8d325269b966bedb592863d26211aef3a099f1a`）の中の `LICENSE.txt` | `0af8f1b807512aae39c2ac1aa4d0cae65cabecb6fd554b8439a5162a0d6eca55` |
| `Microsoft.Web.WebView2-1.0.3856.49-NOTICE.txt` | 同じ配布物の中の `NOTICE.txt`（WebView2 の SDK が含む第三者の部品の告知） | `106423785c5b7eba0a8e61d1837f2132e9c828e20ad530f565d981c1df60dd90` |
| `proxy_tools-0.1.0-LICENSE.txt` | 作者のリポジトリ https://github.com/jtushman/proxy_tools の既定のブランチ（master）の `LICENSE.txt` | `a428fb8a2e762af3eb0a6edbbb88e9b42ccfee80fd9b423958bcacf9b9abbfe4` |
| `mingw-w64-13.0.0-COPYING.MinGW-w64-runtime.txt` | mingw-w64 の公式リポジトリのミラー https://github.com/mingw-w64/mingw-w64 の `v13.0.0` の `COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt`（2026-11-20 取得） | `e9b2dc02451ea29092a1f25fa0f3c07207ed421f1807dffb0c4e6dce69dee7bd` |
| `mingw-w64-13.0.0-winpthreads-COPYING.txt` | 同じリポジトリの `v13.0.0` の `mingw-w64-libraries/winpthreads/COPYING`（2026-11-20 取得） | `63263614cdd29f2f93cba85e992f041b31f9fc7b4033692f31269489a8a1b177` |
| `GCC-Runtime-Library-Exception-3.1.txt` | Rust 1.100.0（`x86_64-pc-windows-gnu`）の配布物の `share/doc/COPYING.RUNTIME`（GCC の `COPYING.RUNTIME` と同じ本文、2026-11-20 取得） | `28e85c5aa4af9b4f1dfe6b4817aa3eefb3eaaee7fd735045016f29ccf50276a1` |
| `acl-2.1.0-LICENSE.txt` | Animation Compression Library の作者のリポジトリ https://github.com/nfrechette/acl のタグ `v2.1.0`（414689d5）の `LICENSE`（2026-12-07 取得） | `ab0c6a6be7d5585aeeda7e8930b4635f724586205c13aae280df2498f686309e` |
| `rtm-2.2.0-LICENSE.txt` | 同じリポジトリの `external/rtm`（Realtime Math https://github.com/nfrechette/rtm のタグ `v2.2.0`、d7982f2b）の `LICENSE`（2026-12-07 取得） | `dd364da8887a7f5bcf2e36ec23d4de06649ce08179becc42e1cf157f952a386b` |

## 部品ごとの補足

- **Microsoft WebView2 SDK**：pywebview 6 が `webview/lib` に同梱している `Microsoft.Web.WebView2.Core.dll`・`Microsoft.Web.WebView2.WinForms.dll`・`WebView2Loader.dll`（どれもバージョン 1.0.3856.49）。
  ライセンスは Microsoft の BSD 形式（著作権の表示・条件・免責の文を、配布物の文書に収めることが条件）。
  WebView2 の実行環境（Evergreen Runtime）は Windows に入っているものを使い、同梱しない。
- **proxy_tools 0.1.0**（pywebview が使う）：PyPI の配布物（wheel・sdist とも）にはライセンスのファイルが無い。
  配布情報の `License` の欄は「MIT」だが、作者のリポジトリの `LICENSE.txt` は BSD 形式（Werkzeug からの抜粋で、著作権者は Armin Ronacher と Jonathan Tushman）。
  本文のある BSD 形式をそのまま収め、THIRD-PARTY-NOTICES.txt に食い違いを注記する。
  この `LICENSE.txt` は免責の文の後ろに MIT のライセンスの文の一部が続いている（作者のリポジトリの原文のまま）。
- **MinGW-w64 の実行時の部品**（2026-11-20）：3 つの EXE は、Nuitka が取得する MinGW64（WinLibs の GCC 15.2.0・MinGW-w64 13.0.0）でビルドする。
  Viewer の独自の部品 `lo4fh6_native.dll` は、Rust（`x86_64-pc-windows-gnu`）が同梱する MinGW のスタートアップの部品とリンクする。
  どちらも MinGW-w64 の実行時の部品を静的にリンクする。本文の冒頭のとおり、一部の部品のライセンスは、配布物の文書に著作権とライセンスの表示を収めることを条件にしている。
  - winpthreads（GCC の posix のスレッドの部品）の本文も同じリポジトリから収める。
  - GCC の実行時の部品（libgcc など）は GPLv3 に GCC Runtime Library Exception 3.1 を付けたもの。例外により、ビルドしたものはどの条件でも配布できる。本文は例外の文を収める。
- **Tcl/Tk**：ビルドに使う Python（uv の配布）には Tk の `license.terms` だけがあり、Tcl の `license.terms` は無い。
  Tcl と Tk のライセンスの本文は、Python の `LICENSE.txt` の中にも収められているので、THIRD-PARTY-NOTICES.txt では Python の項を参照先にする（`collect-third-party-notices.py` が本文の有無を確認する）。
- **Animation Compression Library 2.1.0・Realtime Math 2.2.0**（2026-12-08）：Viewer の `lo4fh6_native.dll` の中の、開け閉めの動きのデータ（ゲームの `carclips_<ID>.clipd`、ACL の形式のバージョン 10）の展開は、
  ACL と、ACL が使う rtm の展開の手順を Rust で書き直したもの。ソースはコピーしていないが、手順に倣ったので、どちらも MIT の本文と著作権の表示を収める。
