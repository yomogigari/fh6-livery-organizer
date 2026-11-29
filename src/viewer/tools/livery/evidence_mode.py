"""開発用の証拠・確かめの切り替え（環境変数 LO4FH6_EVIDENCE=1。2026-11-23）。

表示に要らない証拠（除いた extras の記録・原本の画像の SHA-256 の照合など）は、普段は作らず、開発用のときだけ作る。
"""
from __future__ import annotations

import os

ENVIRONMENT_NAME = "LO4FH6_EVIDENCE"


def evidence_enabled() -> bool:
    """開発用の証拠を作る・照合するか（LO4FH6_EVIDENCE=1 のときだけ）。呼ぶたびに環境変数を読む（試験で切り替える）。"""
    return os.environ.get(ENVIRONMENT_NAME, "").strip() == "1"


__all__ = ["ENVIRONMENT_NAME", "evidence_enabled"]
