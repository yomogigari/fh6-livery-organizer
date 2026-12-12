"""Viewer のソースの版（コミット）を、プロセスを起動せずに読む（2026-11-20）。

以前は版の表示のためだけに git を何回も起動していた（Viewer の窓からは黒い窓が出ていた）。git は起動しない。
1. 写し（リリース）：git archive が取り出すときに、版の札（tools/livery-inspector/lo4fh6-source-version.json）の
   $Format:…$ をコミットの番号と日付に置き換える（.gitattributes の export-subst）。.git が無くても読める。
2. 開発の作業ツリー：札は置き換わっていないので、作業ツリーの .git の中のファイル（HEAD・ブランチの参照・
   packed-refs、worktree なら gitdir と commondir）を直接読む。作業ツリーの変更の有無は分からない（git が要る）。
画面へは、コミットの番号・日付・ブランチの名前（安全な文字だけ）のほかは出さない（場所・remote・設定は出さない）。
"""
from __future__ import annotations

import json
from pathlib import Path
import re

STAMP_RELATIVE = Path("tools") / "livery-inspector" / "lo4fh6-source-version.json"
STAMP_SCHEMA = "lo4fh6.viewer.source-version-stamp.v1"
_SHA_RE = re.compile(r"[0-9a-fA-F]{40}")
_SAFE_BRANCH_RE = re.compile(r"[A-Za-z0-9._/-]{1,100}")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})")


def read_archive_stamp(viewer_root: Path | str) -> dict | None:
    """写し（git archive）で置き換わった版の札。置き換わっていない（開発の作業ツリー）・無い・壊れていれば None。"""
    try:
        data = json.loads((Path(viewer_root) / STAMP_RELATIVE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != STAMP_SCHEMA:
        return None
    commit = str(data.get("commit") or "")
    if not _SHA_RE.fullmatch(commit):
        return None
    committed = str(data.get("committed") or "")
    return {"commit": commit.lower(), "committed": committed if _DATE_RE.fullmatch(committed) else ""}


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None


def _git_dirs(repo_root: Path) -> tuple[Path, Path] | None:
    """作業ツリーの .git から、その作業ツリーの git の場所と、共通の場所（参照・packed-refs）を返す。"""
    dot_git = repo_root / ".git"
    if dot_git.is_dir():
        git_dir = dot_git
    elif dot_git.is_file():
        text = _read_text(dot_git) or ""
        if not text.startswith("gitdir:"):
            return None
        git_dir = Path(text.split(":", 1)[1].strip())
        if not git_dir.is_absolute():
            git_dir = repo_root / git_dir
    else:
        return None
    common = git_dir
    commondir = _read_text(git_dir / "commondir")
    if commondir:
        common = Path(commondir) if Path(commondir).is_absolute() else git_dir / commondir
    return git_dir, common


def _resolve_ref(git_dir: Path, common: Path, ref: str) -> str | None:
    if not ref.startswith("refs/") or ".." in ref:
        return None
    for base in (git_dir, common):
        value = _read_text(base / ref)
        if value:
            return value
    packed = _read_text(common / "packed-refs")
    for line in (packed or "").splitlines():
        if line.startswith(("#", "^")):
            continue
        parts = line.split(" ", 1)
        if len(parts) == 2 and parts[1].strip() == ref:
            return parts[0]
    return None


def read_git_head(repo_root: Path | str) -> tuple[str, str] | None:
    """作業ツリーの一番上の .git から、先頭のコミット（40 桁）とブランチの名前（切り離しなら空）を読む。"""
    dirs = _git_dirs(Path(repo_root))
    if dirs is None:
        return None
    git_dir, common = dirs
    head = _read_text(git_dir / "HEAD")
    if not head:
        return None
    branch = ""
    if head.startswith("ref:"):
        ref = head[4:].strip()
        if ref.startswith("refs/heads/"):
            branch = ref[len("refs/heads/"):]
        head = _resolve_ref(git_dir, common, ref) or ""
    if not _SHA_RE.fullmatch(head):
        return None
    return head.lower(), branch


def safe_branch(branch: str) -> str:
    """画面に出すブランチの名前（安全な文字だけ。そうでなければ detached-HEAD）。"""
    return branch if _SAFE_BRANCH_RE.fullmatch(branch or "") else "detached-HEAD"


def source_revision(viewer_root: Path | str) -> dict | None:
    """Viewer のソースの版。写しの札、なければ作業ツリーの .git。どちらも無ければ None。"""
    viewer_root = Path(viewer_root)
    stamp = read_archive_stamp(viewer_root)
    if stamp is not None:
        return {"source_type": "git-archive", "commit": stamp["commit"], "committed": stamp["committed"], "branch": ""}
    head = read_git_head(viewer_root.parent.parent)
    if head is not None:
        return {"source_type": "git-checkout", "commit": head[0], "committed": "", "branch": head[1]}
    return None


# ---- コミットの日時（2026-12-09）。設定画面の窓の題名に出す。git は起動せず、.git の中の物を読むだけ ----
_COMMITTER_RE = re.compile(rb"^committer .* (\d+) ([+-])(\d{2})(\d{2})$", re.MULTILINE)


def _commit_text_from_loose(common: Path, commit: str) -> bytes | None:
    import zlib
    try:
        data = zlib.decompress((common / "objects" / commit[:2] / commit[2:]).read_bytes())
    except (OSError, zlib.error):
        return None
    head, _, body = data.partition(b"\0")
    return body if head.startswith(b"commit ") else None


def _commit_text_from_packs(common: Path, commit: str) -> bytes | None:
    """pack の索引（v2）でコミットを探し、差分でない形で入っている物だけを読む（差分なら None）。"""
    import struct
    import zlib
    wanted = bytes.fromhex(commit)
    try:
        indexes = sorted((common / "objects" / "pack").glob("pack-*.idx"))
    except OSError:
        return None
    for index in indexes:
        try:
            idx = index.read_bytes()
        except OSError:
            continue
        if idx[:8] != b"\377tOc\0\0\0\2":
            continue
        fanout = struct.unpack_from(">256I", idx, 8)
        count = fanout[255]
        low = fanout[wanted[0] - 1] if wanted[0] else 0
        high = fanout[wanted[0]]
        names = 8 + 1024
        position = None
        while low < high:
            middle = (low + high) // 2
            name = idx[names + middle * 20: names + middle * 20 + 20]
            if name == wanted:
                position = middle
                break
            if name < wanted:
                low = middle + 1
            else:
                high = middle
        if position is None:
            continue
        offsets = names + count * 24
        offset = struct.unpack_from(">I", idx, offsets + position * 4)[0]
        if offset & 0x80000000:
            offset = struct.unpack_from(">Q", idx, offsets + count * 4 + (offset & 0x7FFFFFFF) * 8)[0]
        try:
            with open(index.with_suffix(".pack"), "rb") as pack:
                pack.seek(offset)
                raw = pack.read(1 << 16)
        except OSError:
            return None
        kind = (raw[0] >> 4) & 7
        at = 1
        while raw[at - 1] & 0x80:
            at += 1
        if kind != 1:  # 1 はコミット。差分（6・7）などは読まない
            return None
        try:
            return zlib.decompressobj().decompress(raw[at:])
        except zlib.error:
            return None
    return None


def read_git_commit_time(repo_root: Path | str, commit: str):
    """作業ツリーのコミットの日時（committer の時刻、時差つきの datetime）。読めなければ None。"""
    from datetime import datetime, timedelta, timezone
    if not _SHA_RE.fullmatch(commit or ""):
        return None
    dirs = _git_dirs(Path(repo_root))
    if dirs is None:
        return None
    commit = commit.lower()
    text = _commit_text_from_loose(dirs[1], commit) or _commit_text_from_packs(dirs[1], commit)
    match = _COMMITTER_RE.search(text or b"")
    if not match:
        return None
    sign = -1 if match.group(2) == b"-" else 1
    offset = timedelta(hours=int(match.group(3)), minutes=int(match.group(4))) * sign
    return datetime.fromtimestamp(int(match.group(1)), timezone(offset))


def source_commit_time_jst(viewer_root: Path | str, commit: str = "") -> str:
    """ソースのコミットの日時を、日本時間の「YYYY-MM-DD HH:MM JST」で返す（写しの札、なければ作業ツリーの .git）。
    commit を渡したときは、そのコミットの日時だけを返す（画面に出す番号と日時を食い違わせない）。
    分からなければ空。表示の形（言語の形）は呼び出し側で決める。"""
    from datetime import datetime, timedelta, timezone
    viewer_root = Path(viewer_root).resolve()
    commit = (commit or "").lower()
    moment = None
    stamp = read_archive_stamp(viewer_root)
    if stamp is not None:
        if stamp["committed"] and (not commit or commit == stamp["commit"]):
            moment = datetime.fromisoformat(stamp["committed"].replace("Z", "+00:00"))
    else:
        head = read_git_head(viewer_root.parent.parent)
        if head is not None:
            moment = read_git_commit_time(viewer_root.parent.parent, commit or head[0])
    if moment is None:
        return ""
    return moment.astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M JST")
