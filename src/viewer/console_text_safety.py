from __future__ import annotations

import sys
from typing import Any


def configure_console_text_streams(*streams: Any) -> None:
    """Unicode の診断の文を Windows のコンソール・パイプへ出すとき、失敗しても止まらないようにする。

    Windows PowerShell では、ネイティブのプロセスの出力をパイプでつなぐと
    （例：Select-String を通す）、対話のコンソールを UTF-8 にしていても、
    stdout・stderr が CP932 になることがある。今の文字コードは保つので、
    表せる日本語の文は、ふだんどおりに出る。表せない文字だけを置き換え、
    準備を途中で止めない。
    """

    targets = streams or (sys.stdout, sys.stderr)
    for stream in targets:
        reconfigure = getattr(stream, "reconfigure", None)
        if not callable(reconfigure):
            continue
        try:
            reconfigure(errors="replace")
        except (OSError, TypeError, ValueError):
            # StringIO や独自の画面のストリームは、設定を変えられないことがある。
            continue
