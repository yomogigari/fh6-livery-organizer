"""「下に横の一覧」のときに、窓の高さを横の一覧の分だけ足す・戻す（バイナルグループを見る道具の窓だけ）。

大きさの単位は、Viewer の設定画面の窓を中身に合わせる処理（`viewer_gui.LauncherApi.fit_window`、2026-11-21）と同じ：
pywebview の窓の位置・大きさ（`window.x`・`y`・`width`・`height`・`resize`・`move`）は、表示の倍率を掛ける前の値で、
ページの CSS の px と同じ尺度。作業領域（タスクバーを除いた画面）は、窓のある画面の物を、窓の倍率で割って同じ尺度にする。

- 足すとき（`plan_grow`）：最大化しているときは変えない。作業領域の高さを超えない範囲で足し、下が作業領域から出るときは上へ動かす。
- 戻すとき（`plan_restore`）：足した後に利用者が手で大きさを変えていたら（または最大化していたら）、その大きさのまま。
  そうでなければ足した分だけ縮め、足すときに上へ動かした分も戻す。
計算は純粋な関数にし、Windows への問い合わせ（`window_metrics`）と分ける。
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Any

# 位置・大きさの差がこれ以下なら「変わっていない」とみなす（倍率の丸めの分）
TOLERANCE = 3
# 起動したときに覚えた配置が「下に横の一覧」なら、この分を足した高さで窓を作る（ページの横の一覧の高さの見込み。
# 見出しの行 + 枠 132 × 2 段 + 間 8 + 余白 + 境の線で 335（2026-12-01 に Edge で測った）。正しい値は、開いた後にページが測って直す）
STRIP_ESTIMATE = 335


@dataclass(frozen=True)
class Area:
    """作業領域（倍率を掛ける前の値）。"""
    left: int
    top: int
    right: int
    bottom: int

    @property
    def height(self) -> int:
        return self.bottom - self.top


@dataclass
class Growth:
    """足した高さと、戻すために覚えておく値。"""
    amount: int = 0            # 今足している高さ
    height_after: int = 0      # 足した後の窓の高さ（手で変えたかを見る）
    y_after: int | None = None  # 足した後の窓の上端
    y_before: int | None = None  # 足す前の窓の上端（上へ動かしたときだけ戻す）


def plan_grow(*, x: int, y: int, width: int, height: int, work: Area | None, growth: Growth,
              target: int, maximized: bool) -> dict[str, Any]:
    """横の一覧の高さ target を足した窓の位置・大きさを決める。

    今足している分（growth.amount）を含めて、足す前の高さ＋ target にする（何度呼んでも同じ結果）。
    返す物：resize（(幅, 高さ) か None）・move（(x, y) か None）・growth（新しく覚える Growth）・reason。
    """
    target = max(0, int(target))
    if maximized:
        return {"resize": None, "move": None, "growth": Growth(), "reason": "maximized"}
    base = height - growth.amount
    wanted = base + target
    if work is not None and work.height > 0:
        wanted = min(wanted, max(base, work.height))
    amount = max(0, wanted - base)
    new_y = y
    if work is not None and work.height > 0:
        if new_y + wanted > work.bottom:
            new_y = work.bottom - wanted
        new_y = max(new_y, work.top)
    resize = (width, wanted) if abs(wanted - height) > TOLERANCE else None
    move = (x, new_y) if abs(new_y - y) > TOLERANCE else None
    y_before = growth.y_before if growth.amount > 0 else y
    reason = "grown" if amount >= target else ("limited" if amount > 0 else "no-room")
    return {"resize": resize, "move": move, "reason": reason,
            "growth": Growth(amount=amount, height_after=wanted, y_after=new_y if move else y,
                             y_before=y_before if amount > 0 else None)}


def plan_restore(*, x: int, y: int, width: int, height: int, work: Area | None, growth: Growth,
                 maximized: bool) -> dict[str, Any]:
    """足した分を戻す窓の位置・大きさを決める（手で変えていたら戻さない）。"""
    if growth.amount <= 0:
        return {"resize": None, "move": None, "growth": Growth(), "reason": "not-grown"}
    if maximized:
        return {"resize": None, "move": None, "growth": Growth(), "reason": "maximized"}
    if abs(height - growth.height_after) > TOLERANCE:
        return {"resize": None, "move": None, "growth": Growth(), "reason": "resized-by-user"}
    restored = max(1, height - growth.amount)
    move = None
    if growth.y_before is not None and growth.y_after is not None and abs(y - growth.y_after) <= TOLERANCE:
        new_y = growth.y_before
        if work is not None and work.height > 0:
            new_y = max(work.top, min(new_y, work.bottom - restored))
        if abs(new_y - y) > TOLERANCE:
            move = (x, new_y)
    return {"resize": (width, restored), "move": move, "growth": Growth(), "reason": "restored"}


def startup_height(default_height: int, work_height: int, layout: str) -> tuple[int, int]:
    """起動したときの窓の高さと、足した分。覚えた配置が「下に横の一覧」なら、作業領域に収まる範囲で足す。"""
    if layout != "fh6":
        return default_height, 0
    wanted = default_height + STRIP_ESTIMATE
    if work_height > 0:
        wanted = min(wanted, max(default_height, work_height))
    return wanted, wanted - default_height


def logical_area(rect: tuple[int, int, int, int], scale: float) -> Area:
    """物理の px の作業領域を、倍率で割って pywebview と同じ尺度にする。"""
    scale = scale if scale and scale > 0 else 1.0
    left, top, right, bottom = rect
    return Area(int(round(left / scale)), int(round(top / scale)), int(round(right / scale)), int(round(bottom / scale)))


# ---- Windows への問い合わせ（読むだけ） ----
def _find_own_window(title: str) -> int:
    """この処理の、題が title の見えている窓のハンドル。無ければ 0。"""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found: list[int] = []
    pid = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _param):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            if buffer.value == title:
                found.append(int(hwnd))
                return False
        return True

    user32.EnumWindows(each, 0)
    return found[0] if found else 0


def window_metrics(title: str) -> dict[str, Any] | None:
    """窓のある画面の作業領域（倍率を掛ける前の値）・窓の倍率・最大化しているか。分からなければ None。"""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        hwnd = _find_own_window(title)
        if not hwnd:
            return None

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

        monitor = user32.MonitorFromWindow(wintypes.HWND(hwnd), 2)  # MONITOR_DEFAULTTONEAREST
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return None
        try:
            dpi = user32.GetDpiForWindow(wintypes.HWND(hwnd)) or 96
        except AttributeError:
            dpi = 96
        scale = dpi / 96.0
        work = info.rcWork
        return {"scale": scale, "maximized": bool(user32.IsZoomed(wintypes.HWND(hwnd))),
                "work": logical_area((work.left, work.top, work.right, work.bottom), scale)}
    except Exception:  # noqa: BLE001  問い合わせに失敗したら、窓は変えずにページを送る形にする
        return None
