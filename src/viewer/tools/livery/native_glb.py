"""GLB の文書（JSON）の処理を、自前の部品（Rust、native_kernels）で行う包み（部品の版 6、2026-11-22）。

- 部品は、Python の json と同じ値・同じバイト列で GLB の JSON を読み書きする（json.rs）。
- ここの関数は、部品が使えない・部品が扱わない入力のときは None を返す。呼び出し側は今までの Python の処理を使う
  （結果は同じ。例外とその文言も今までの Python の処理が出す）。
- 環境変数 LO4FH6_NATIVE=0 で部品を使わない（突き合わせの試験で使う）。
"""
from __future__ import annotations

import ctypes
import json
import struct

from . import native_kernels

SCOPES = {
    None: 0,
    "ORIGINAL_STOCK_STATIC__VIEWER_FUNCTIONAL_CANDIDATE": 1,
    "ORIGINAL_MODELBIN_LOOSE_OVERLAY__VIEWER_FUNCTIONAL_CANDIDATE": 2,
}
CHASSIS_COUNT_NAMES = ("mesh_count", "paint_meshes", "glass_meshes", "triangle_count", "direct_uv3_meshes",
                       "projected_livery_meshes", "part_option_count")


class ChassisCounts(ctypes.Structure):
    """glbcheck.rs の ChassisCounts と同じ並び。"""
    _fields_ = [(name, ctypes.c_int64) for name in CHASSIS_COUNT_NAMES]


def available() -> bool:
    return native_kernels.library() is not None


def _bytes(data) -> bytes:
    return data if type(data) is bytes else bytes(data)


def validate_chassis(data, *, require_product_accepted: bool, required_firstparty_scope: str | None) -> dict | None:
    """車体の GLB（バイト列）を、portable_mesh_converter._validate_local_chassis_glb と同じ判定で検査する。

    通れば同じ 7 つの数の辞書。部品が無い・通らない・扱わない形なら None（呼び出し側が Python の処理で検査し直し、
    不合格なら今までと同じ例外を出す）。
    """
    lib = native_kernels.library()
    if lib is None:
        return None
    scope = SCOPES.get(required_firstparty_scope, 3) if (required_firstparty_scope is None
                                                         or isinstance(required_firstparty_scope, str)) else 3
    if scope == 3:
        return None
    data = _bytes(data)
    counts = ChassisCounts()
    code = lib.lo4_glb_validate_chassis(data, len(data), 1 if require_product_accepted else 0, scope,
                                        ctypes.byref(counts))
    if code != 0:
        return None
    return {name: int(getattr(counts, name)) for name in CHASSIS_COUNT_NAMES}


def json_roundtrip(data) -> bytes | None:
    """試験用：`json.dumps(json.loads(data), ensure_ascii=False, separators=(",", ":"))` を部品で作る。"""
    lib = native_kernels.library()
    if lib is None:
        return None
    data = _bytes(data)
    return native_kernels._buffer_call(lib.lo4_json_roundtrip, (data, len(data)), len(data) + 64)


def float_repr(value: float) -> str | None:
    """試験用：小数 1 つの Python の repr を部品で作る。"""
    lib = native_kernels.library()
    if lib is None:
        return None
    out = ctypes.create_string_buffer(32)
    size = lib.lo4_float_repr(float(value), out)
    return out.raw[:size].decode("ascii") if size >= 0 else None


# ---- 文書を部品に持たせ、Python には必要な部分だけを渡す（doc.rs） ----

_OPEN_MODES = {"read_glb": 1, "payloads": 2}
_VIEW_KINDS = {"tire": 1, "morph": 2}
COMMIT_SEAL = 1
COMMIT_DROP_HIDDEN = 2
_STUB = "\x00stub"
_STUB_LEN = "\x00len"
_SLOT = "\x00s"  # accessor・bufferView の身代わり（位置で元に戻す）
# 身代わりで答えられる鍵（それ以外に触れたら、その段を今までの Python の処理でやり直す）
_ITEM_KEYS = (frozenset({"extras"}), frozenset({"mesh", "extras"}))
_EXTRAS_KEYS = {
    1: frozenset({"lo4fh6_part_type", "lo4_part_type", "lo4fh6_wheel_morph_wheel", "lo4_wheel_morph_wheel",
                  "lo4fh6_wheel_morph_source", "lo4_wheel_morph_source"}),
    2: frozenset({"lo4fh6_part_type", "lo4_part_type", "lo4fh6_instance_identity", "lo4_instance_identity",
                  "lo4fh6_role", "lo4_role"}),
}


def _trace_write(text: str) -> None:
    """開発用：環境変数 LO4FH6_NATIVE_TRACE にファイルの場所があれば、そこに 1 行足す（無ければ何もしない）。"""
    import os
    target = os.environ.get("LO4FH6_NATIVE_TRACE")
    if not target:
        return
    try:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text.rstrip("\n") + "\n")
    except OSError:
        pass


def _trace(what) -> None:
    """開発用：身代わりの外に触れた所（呼び出しの道すじ）を書く。"""
    import os
    if os.environ.get("LO4FH6_NATIVE_TRACE"):
        import traceback
        _trace_write(f"[native_glb] 身代わりの外に触れた: {what!r}\n" + "".join(traceback.format_stack(limit=6)))


class NativeStubAccess(LookupError):
    """部品が持つ部分（身代わり）の、決めた鍵より外に触れた。その段は今までの Python の処理でやり直す。"""


class _Owner:
    """1 つの文書の身代わりの状態（触れてはいけない所に触れた回数・書き出しの最中か）。"""
    __slots__ = ("violations", "dumping")

    def __init__(self):
        self.violations = 0
        self.dumping = False


class _Stub(dict):
    """身代わり（読み取り専用）。答えられる鍵だけを今までの辞書と同じに答え、ほかに触れたら NativeStubAccess。

    元の辞書の鍵の数（_length）を持つので、len()・真偽は元と同じ。中身を回せるのは書き出しの最中だけ。
    """
    __slots__ = ("_keys", "_length", "_owner")

    def _deny(self, what):
        self._owner.violations += 1
        _trace(what)
        raise NativeStubAccess(f"部品が持つ GLB の部分に触れた: {what!r}")

    def __getitem__(self, key):
        if key in self._keys:
            return dict.__getitem__(self, key)
        self._deny(key)

    def get(self, key, default=None):
        if key in self._keys:
            return dict.get(self, key, default)
        self._deny(key)

    def __contains__(self, key):
        if key in self._keys:
            return dict.__contains__(self, key)
        self._deny(key)

    def setdefault(self, key, default=None):
        if key in self._keys and dict.__contains__(self, key):
            return dict.__getitem__(self, key)
        self._deny(("setdefault", key))

    def __len__(self):
        if self._length < 0:
            self._deny("len")
        return self._length

    def _write(self, *args, **kwargs):
        self._deny("書き換え")

    __setitem__ = __delitem__ = pop = popitem = update = clear = __ior__ = _write
    copy = __or__ = __ror__ = __reduce__ = __reduce_ex__ = __copy__ = _write

    def __eq__(self, other):
        self._deny("比べ")

    __ne__ = __eq__
    __hash__ = None

    def _iterate(self, name):
        if not self._owner.dumping:
            self._deny(name)
        return getattr(dict, name)(self)

    def keys(self):
        return self._iterate("keys")

    def values(self):
        return self._iterate("values")

    def items(self):
        return self._iterate("items")

    def __iter__(self):
        return self._iterate("__iter__")

    def __reversed__(self):
        return self._iterate("__reversed__")

    def __deepcopy__(self, memo):
        import copy as _copy
        clone = _Stub()
        for key, value in dict.items(self):
            dict.__setitem__(clone, key, _copy.deepcopy(value, memo))
        clone._keys, clone._length, clone._owner = self._keys, self._length, self._owner
        return clone


class _StubList(list):
    """身代わりの入った accessor・bufferView の一覧。位置が変わる書き換え（削除・挿入・並べ替え）をさせない。

    身代わりは位置で元に戻すので、後ろに足すこと・身代わりでない位置の置き換えだけを許す。
    """
    __slots__ = ("_owner",)

    def _deny(self, what):
        self._owner.violations += 1
        raise NativeStubAccess(f"部品が持つ GLB の一覧を並べ替えた: {what!r}")

    def __setitem__(self, index, value):
        if type(index) is int and not isinstance(list.__getitem__(self, index), _Stub):
            return list.__setitem__(self, index, value)
        self._deny(("置き換え", index))

    def _structure(self, *args, **kwargs):
        self._deny("削除・挿入・並べ替え")

    __delitem__ = insert = pop = remove = reverse = sort = clear = __imul__ = _structure

    def __iadd__(self, other):
        self.extend(other)
        return self

    def __deepcopy__(self, memo):
        import copy as _copy
        clone = _StubList(_copy.deepcopy(item, memo) for item in list.__iter__(self))
        clone._owner = self._owner
        return clone


def _make_slot_stub(kind: int, owner: _Owner) -> _Stub:
    stub = _Stub({_STUB: [kind, -1]})
    stub._keys, stub._length, stub._owner = frozenset(), -1, owner
    return stub


def _make_stub(content: dict, keys, owner: _Owner) -> _Stub:
    length = content.pop(_STUB_LEN)
    stub = _Stub(content)
    stub._keys, stub._length, stub._owner = keys, int(length), owner
    return stub


class NativeDoc:
    """部品が持つ GLB の文書。view() で身代わり入りの文書と BIN を Python に渡し、commit() で GLB に戻す。

    使い方::

        doc = NativeDoc.open(data, reader="read_glb")   # 部品が無い・扱わない GLB は None
        document, binary = doc.view("tire")
        …（今までの処理。身代わりの外に触れたら NativeStubAccess）…
        glb = doc.commit(document, binary, seal=True)   # 身代わりに触れていれば None（Python の処理でやり直す）
        doc.close()
    """

    def __init__(self, lib, handle, data: bytes, bin_range: tuple[int, int]):
        self._lib = lib
        self._handle = handle
        self._data = data  # 部品が指すので、閉じるまで持つ
        self._bin = bin_range
        self._owner = _Owner()
        self.info: dict | None = None

    @classmethod
    def open(cls, data, *, reader: str) -> "NativeDoc | None":
        lib = native_kernels.library()
        if lib is None:
            return None
        data = _bytes(data)
        out_bin = (ctypes.c_size_t * 2)()
        handle = lib.lo4_doc_open(data, len(data), _OPEN_MODES[reader], out_bin)
        if not handle:
            return None
        return cls(lib, handle, data, (int(out_bin[0]), int(out_bin[1])))

    def close(self) -> None:
        if self._handle:
            self._lib.lo4_doc_close(self._handle)
            self._handle = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __del__(self):
        try:
            self.close()
        except Exception:  # noqa: BLE001  終わりの片付けで例外を出さない
            pass

    @property
    def clean(self) -> bool:
        """身代わりの外に触れていないか。"""
        return self._owner.violations == 0

    def view(self, kind: str) -> tuple[dict, bytearray] | None:
        """身代わり入りの文書（旧名を提示した形）と、BIN の写し（bytearray）。"""
        text = native_kernels._buffer_call(self._lib.lo4_doc_view, (self._handle, _VIEW_KINDS[kind]), 1 << 20)
        if text is None:
            return None
        document = json.loads(text)
        extras_keys = _EXTRAS_KEYS[_VIEW_KINDS[kind]]
        owner = self._owner
        for kind_index, name in enumerate(("meshes", "nodes")):
            items = document.get(name)
            if not isinstance(items, list):
                continue
            for index, item in enumerate(items):
                if type(item) is dict and _STUB in item:
                    extras = item.get("extras")
                    if type(extras) is dict and _STUB_LEN in extras:
                        item["extras"] = _make_stub(extras, extras_keys, owner)
                    items[index] = _make_stub(item, _ITEM_KEYS[kind_index], owner)
        for kind_index, name in ((2, "accessors"), (3, "bufferViews")):
            items = document.get(name)
            if isinstance(items, list) and _SLOT in items:
                shared = _make_slot_stub(kind_index, owner)
                guarded = _StubList(shared if item == _SLOT else item for item in items)
                guarded._owner = owner
                document[name] = guarded
        start, length = self._bin
        return document, bytearray(memoryview(self._data)[start:start + length])

    def commit(self, document: dict, binary, *, seal: bool = False, drop_hidden: bool = False) -> bytes | None:
        """身代わりを元の部品に差し替え、GLB を作る（Python の処理で全部を書き出した物と同じバイト列）。

        身代わりの外に触れていた・部品が扱わない形なら None。drop_hidden のときは、除いた記録を self.info に置く。
        """
        if not self.clean:
            return None
        self._owner.dumping = True
        try:
            text = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError):
            return None
        finally:
            self._owner.dumping = False
        if not self.clean:
            return None
        holder = None
        if isinstance(binary, bytearray):
            if binary:
                holder = (ctypes.c_char * len(binary)).from_buffer(binary)
                pointer = ctypes.addressof(holder)
            else:
                pointer = None
        else:
            binary = _bytes(binary)
            holder = ctypes.c_char_p(binary)
            pointer = ctypes.cast(holder, ctypes.c_void_p).value
        mode = (COMMIT_SEAL if seal else 0) | (COMMIT_DROP_HIDDEN if drop_hidden else 0)
        size = self._lib.lo4_doc_commit(self._handle, text, len(text), pointer, len(binary), mode)
        del holder
        if size < 0:
            return None
        glb = _take_bytes(self._lib.lo4_doc_take, (self._handle, 0), int(size))
        if glb is None:
            return None
        self.info = None
        if drop_hidden:
            info_text = native_kernels._buffer_call(self._lib.lo4_doc_take, (self._handle, 1), 4096)
            if info_text is None:
                return None
            info = json.loads(info_text)
            info["mesh_map"] = {index: (None if value < 0 else value) for index, value in enumerate(info["mesh_map"])}
            self.info = info
        return glb

    def check(self, stage: str) -> bool:
        """直前の commit で作った GLB を読み直して元と比べる（"normal"：法線の段、"compound"：複合の段、"standard"：
        法線の段と複合の段を 1 回にまとめて組み立てた標準タイヤ。2026-11-23）。"""
        return self._lib.lo4_doc_check(self._handle, {"normal": 1, "compound": 2, "standard": 3}[stage]) == 0


_PYBYTES: dict = {}


def _take_bytes(function, args: tuple, size: int) -> bytes | None:
    """部品の中の size バイトを、新しい bytes に直接写してもらう（大きな GLB を 2 回写さない）。"""
    if not _PYBYTES:
        make = ctypes.pythonapi.PyBytes_FromStringAndSize
        make.restype = ctypes.py_object
        make.argtypes = (ctypes.c_void_p, ctypes.c_ssize_t)
        address = ctypes.pythonapi.PyBytes_AsString
        address.restype = ctypes.c_void_p
        address.argtypes = (ctypes.py_object,)
        _PYBYTES.update(make=make, address=address)
    out = _PYBYTES["make"](None, size)
    pointer = _PYBYTES["address"](out)
    needed = ctypes.c_size_t(0)
    code = function(*args, pointer, size, ctypes.byref(needed))
    return out if code == size else None


def open_view(data, *, reader: str, kind: str) -> "tuple[NativeDoc, dict, bytearray] | None":
    """GLB を部品に持たせ、身代わり入りの文書と BIN を返す。部品が無い・扱わない GLB は None。"""
    doc = NativeDoc.open(data, reader=reader)
    if doc is None:
        return None
    parts = doc.view(kind)
    if parts is None:
        doc.close()
        return None
    return doc, parts[0], parts[1]


def wheel_texture_counts(glb) -> tuple[int, int] | None:
    """verify_local_original_wheel_material_proof の数（参照された WheelStyle の primitive、署名付きの材質）。"""
    lib = native_kernels.library()
    if lib is None:
        return None
    glb = _bytes(glb)
    out = (ctypes.c_int64 * 2)()
    if lib.lo4_glb_wheel_texture_check(glb, len(glb), out) != 0:
        return None
    return int(out[0]), int(out[1])


def glb_section(glb, key: str):
    """GLB の JSON の 1 つの鍵の値（旧名の提示なし。json.loads と同じ値）。扱えなければ NotImplemented。"""
    lib = native_kernels.library()
    if lib is None:
        return NotImplemented
    glb = _bytes(glb)
    name = key.encode("utf-8")
    text = native_kernels._buffer_call(lib.lo4_glb_section, (glb, len(glb), name, len(name)), 1 << 16)
    if text is None:
        return NotImplemented
    return json.loads(text)


def glb_views(glb) -> tuple[int, int, list, set] | None:
    """glb_delta._views と同じ（BIN の開始・長さ、区画の [(開始, 長さ)]、画像の区画の集合）。扱えなければ None。"""
    lib = native_kernels.library()
    if lib is None:
        return None
    glb = _bytes(glb)
    needed = ctypes.c_size_t(0)
    capacity = 4096
    for _attempt in range(2):
        out = (ctypes.c_int64 * capacity)()
        count = lib.lo4_glb_views(glb, len(glb), out, capacity, ctypes.byref(needed))
        if count == -3 and int(needed.value) > capacity:
            capacity = int(needed.value)
            continue
        if count < 4:
            return None
        values = list(out[:count])
        bin_start, bin_length, n, m = values[:4]
        pairs = [(values[4 + 2 * i], values[5 + 2 * i]) for i in range(n + m)]
        return bin_start, bin_length, pairs[:n], set(pairs[n:])
    return None


def functional_preview(glb, *, mesh_count: int, source_paint_count: int, loose: bool, topology) -> bytes | None:
    """standard_converter._functional_static_preview_glb の書き換え（後半）と _validate_glb_container。

    Python が前半の確かめ（証拠の数）をしてから呼ぶ。扱えなければ None（Python の処理で書き換える）。
    """
    lib = native_kernels.library()
    if lib is None:
        return None
    glb = _bytes(glb)
    if isinstance(topology, dict) and type(topology.get("standard_four_corner_eligible")) is bool:
        instances = topology.get("original_unique_wheelstyle_instances", 0)
        if type(instances) is not int:
            return None
        topology_params = {"eligible": topology["standard_four_corner_eligible"], "instances": instances}
    else:
        topology_params = None
    params = json.dumps({"mesh_count": int(mesh_count), "source_paint_count": int(source_paint_count),
                         "loose": bool(loose), "topology": topology_params}).encode("utf-8")
    size = ctypes.c_size_t(0)
    buffer = lib.lo4_glb_functional_preview(glb, len(glb), params, len(params), ctypes.byref(size))
    if not buffer:
        return None
    try:
        return _take_bytes(lib.lo4_buffer_take, (buffer,), int(size.value))
    finally:
        lib.lo4_buffer_free(buffer)


class NativeRetry(RuntimeError):
    """部品の道で作れなかった（身代わりの外に触れた・部品が扱わない形）。その段を今までの Python の処理でやり直す。"""


class NativeSession:
    """1 つの段の中で開いた部品の文書をまとめる。段が終わったら全部閉じる。"""

    def __init__(self):
        self.docs: list[NativeDoc] = []

    def open_view(self, data, *, reader: str, kind: str) -> "tuple[NativeDoc, dict, bytearray] | None":
        opened = open_view(data, reader=reader, kind=kind)
        if opened is not None:
            self.docs.append(opened[0])
        return opened

    @property
    def clean(self) -> bool:
        return all(doc.clean for doc in self.docs)

    def close(self) -> None:
        for doc in self.docs:
            doc.close()
        self.docs.clear()


def run_native_first(build, *args, **kwargs):
    """build(*args, session=NativeSession(), **kwargs) を試し、部品の道で作れなければ build(..., session=None) でやり直す。

    - 身代わりの外に触れた（NativeStubAccess）・部品が扱わない形（NativeRetry）ときは、今までの Python の処理で作る。
    - ほかの例外は、身代わりの外に触れていなければそのまま出す（Python の処理でも同じ例外になる）。
    - build は、書き出し（ファイル）の前に commit で GLB を作り、作れなければ NativeRetry を出すこと。
    """
    if not available():
        return build(*args, session=None, **kwargs)
    session = NativeSession()
    try:
        result = build(*args, session=session, **kwargs)
        _trace_route(build, "部品の道" if session.docs else "部品を使わない道（開けない GLB）")
        return result
    except (NativeStubAccess, NativeRetry) as exc:
        _trace_route(build, f"やり直し（{exc}）")
    except Exception:
        if session.clean:
            raise
        _trace_route(build, "やり直し（例外の前に身代わりの外に触れた）")
    finally:
        session.close()
    return build(*args, session=None, **kwargs)


def _trace_route(build, text: str) -> None:
    """開発用：段がどの道を通ったかを書く（環境変数 LO4FH6_NATIVE_TRACE のファイル）。"""
    _trace_write(f"[native_glb] {getattr(build, '__name__', build)}: {text}")


# ---- 部品の版 8：文書の一部だけを取り出す（2026-11-23） ----
_PROJECT_SPECS: dict = {}


def glb_json_fields(path, spec: dict):
    """GLB のファイルの文書から、spec（project_json の型）で指した所だけを読む。

    形が違う・部品が使えないときは None（呼ぶ側が全部を読み、今までと同じ確かめをする）。
    """
    from . import bytes_memo
    from .viewer_glb_slim import read_chunks
    try:
        chunks = read_chunks(bytes_memo.read_file(path))
    except (OSError, ValueError, struct.error):
        return None
    document = project_json(chunks[0], spec) if chunks is not None else None
    return document if isinstance(document, dict) else None


def project_json(text: bytes, spec: dict):
    """JSON の本文 text を読み、spec（project.rs の型）で指した所だけの値を返す。部品が無い・扱わない形なら None。

    返す値を読む処理は、json.loads(text) の全部を読んだときと同じ結果になる（使う鍵だけを spec に入れること）。
    大きな GLB の文書を Python の値にせずに済む（読みと取り出しは GIL を外した部品の中）。
    """
    lib = native_kernels.library()
    if lib is None:
        return None
    key = json.dumps(spec, sort_keys=True)
    encoded = _PROJECT_SPECS.get(key)
    if encoded is None:
        encoded = _PROJECT_SPECS.setdefault(key, json.dumps(spec, separators=(",", ":")).encode("utf-8"))
    data = bytes(text) if not isinstance(text, bytes) else text
    out = native_kernels._buffer_call(lib.lo4_json_project, (data, len(data), encoded, len(encoded)),
                                      max(1 << 16, len(data) // 8))
    if out is None:
        return None
    return json.loads(out)

