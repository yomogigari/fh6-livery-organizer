"""車体の変換の GLB の組み立てを、自前の部品（Rust、convert_glb.rs）で行う包み（2026-11-23）。

- make_writer：independent_chassis.source_stock_glb._Writer と同じ窓口の書き手を作る。
  - bufferView・accessor は辞書を作らず、数の並び（array）に記録する（BIN の区切りは今までどおり bytes の一覧）。
  - pack は、node・mesh の名前・extras・primitives を「行」にして 1 回の json.dumps（C）で書き、部品が値の切れ目を
    探して文書の JSON を組み立てる。node と mesh が同じ extras の辞書を指すときは 1 回だけ書く（今までは文書の
    全体の json.dumps で 2 回書いていた）。出来上がりは今までの json.dumps(doc) と同じ並び・同じ形。
  - 部品が無い・想定外の型（views・accessors を外から読まれた場合も）は、今までの _Writer の処理に戻る。
- functional_from_research：standard_converter._functional_static_preview_glb の書き換え（場面の extras と
  作り手の名前だけを変える）を、組み立てたときの断片から行う。研究用の GLB の JSON を読み直さない。
  同じ糸で直前に組み立てた GLB（同じ bytes のオブジェクト）だけを扱い、ほかは None（呼び出し側の今までの処理）。
  変換の場（native_convert_stock、2026-11-28）が組み立てた GLB は、その場が組み立て直す。
- 環境変数 LO4FH6_NATIVE=0 で部品を使わない（native_kernels が読み込まない）。
"""
from __future__ import annotations

import ctypes
import json
import struct
import threading
from array import array
from itertools import chain

import numpy as np

from . import native_kernels

_ENCODE = json.JSONEncoder(separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode
_LAYOUT = 2  # convert_glb.rs の LAYOUT（入力の形の版）
_NO_TARGET = (1 << 64) - 1
_EXACT_INT = 1 << 53
_FLOAT_ONLY = {float}
_INT_ONLY = {int}
_NODE_KEYS = ("mesh", "name", "extras")
_MESH_KEYS = ("name", "primitives", "extras")
RESEARCH_GENERATOR = "LO4FH6 firstparty source-geometry coverage research"
FUNCTIONAL_GENERATOR = "LO4FH6 firstparty original-static functional Viewer candidate"

_DECLARED: dict = {}
_CLASSES: dict = {}
_LOCAL = threading.local()


def _function():
    """部品の lo4_convert_glb_document（無い・古い部品なら None）。"""
    lib = native_kernels.library()
    if lib is None:
        return None
    found = _DECLARED.get(id(lib))
    if found is not None and found[0] is lib:
        return found
    try:
        function = lib.lo4_convert_glb_document
    except AttributeError:
        return None
    size_p = ctypes.POINTER(ctypes.c_size_t)
    function.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p,
                         ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, size_p]
    function.restype = ctypes.c_void_p
    found = (lib, function)
    _DECLARED[id(lib)] = found
    return found


def _document(words: array, floats: array, text: bytes, head: bytes, generator_len: int) -> bytes | None:
    """部品で文書の JSON（4 バイトの倍数）を組み立てる。扱えなければ None。"""
    found = _function()
    if found is None:
        return None
    lib, function = found
    from .native_glb import _take_bytes
    size = ctypes.c_size_t(0)
    buffer = function(words.buffer_info()[0], len(words), floats.buffer_info()[0], len(floats), text, len(text),
                      head, len(head), generator_len, ctypes.byref(size))
    if not buffer:
        return None
    try:
        return _take_bytes(lib.lo4_buffer_take, (buffer,), int(size.value))
    finally:
        lib.lo4_buffer_free(buffer)


def _glb(js: bytes, length: int, chunks: list) -> bytes:
    return b"".join([struct.pack("<4sII", b"glTF", 2, 28 + len(js) + length), struct.pack("<I4s", len(js), b"JSON"),
                     js, struct.pack("<I4s", length, b"BIN\0"), *chunks])


def _writer_class(base):
    """base（_Writer）の窓口のまま、記録の仕方と pack を部品向けにした書き手の型。"""

    def _initial_list(self, value):
        # 元の __init__ の「self.views = []」「self.accessors = []」だけを受ける
        if value != [] or self._count or self._plain is not None:
            raise AttributeError("native GLB writer lists are read-only")

    class NativeStockWriter(base):
        """自前の部品で文書の JSON を組み立てる書き手（2026-11-23）。

        accessor ごとに 9 個の数の組（_rows）と、最小・最大の一覧（今までと同じ list の物）を覚える。型の確かめと
        数の並び（array）への詰めは pack で 1 回にまとめて行う（1 つずつ確かめると append が遅くなる）。
        """

        def __init__(self, error, limit):
            self._error = error
            self._limit = limit
            self._rows: list = []
            self._bounds: list = []
            self._float_bounds: list = []
            self._int_bounds: list = []
            self._bound_count = 0
            self._kinds: dict = {}
            self._count = 0
            self._plain = None
            super().__init__()

        def _lists(self):
            """今までの形（辞書の一覧）の views・accessors を作り、以後は今までの処理で記録する。"""
            if self._plain is None:
                names = {index: name for name, index in self._kinds.items()}
                views, accessors = [], []
                bounds = iter(self._bounds)
                for index, (offset, size, target, component, count, kind, bounds_kind, _width,
                            _start) in enumerate(self._rows):
                    view = {"buffer": 0, "byteOffset": offset, "byteLength": size}
                    if target != _NO_TARGET:
                        view["target"] = target
                    views.append(view)
                    accessor = {"bufferView": index, "componentType": component, "count": count, "type": names[kind]}
                    if bounds_kind:
                        accessor["min"] = next(bounds)
                        accessor["max"] = next(bounds)
                    accessors.append(accessor)
                self._plain = (views, accessors)
            return self._plain

        views = property(lambda self: self._lists()[0], _initial_list)
        accessors = property(lambda self: self._lists()[1], _initial_list)

        def _record(self, offset, size, count, kind, component, target, bounds) -> bool:
            kind_index = self._kinds.get(kind)
            if kind_index is None:
                if type(kind) is not str:
                    return False
                kind_index = self._kinds[kind] = len(self._kinds)
            if bounds is None:
                self._rows.append((offset, size, _NO_TARGET if target is None else target, component, count,
                                   kind_index, 0, 0, 0))
            else:
                low, high = bounds
                width = len(low)
                if type(low) is not list or type(high) is not list or not width or len(high) != width:
                    return False
                first = type(low[0])
                if first is float:
                    group, bounds_kind = self._float_bounds, 2
                elif first is int:
                    group, bounds_kind = self._int_bounds, 1
                else:
                    return False
                group.append(low)
                group.append(high)
                self._bounds.append(low)
                self._bounds.append(high)
                self._rows.append((offset, size, _NO_TARGET if target is None else target, component, count,
                                   kind_index, bounds_kind, width, self._bound_count))
                self._bound_count += 2 * width
            self._count += 1
            return True

        def _store(self, data, count, kind, component, target, bounds=None):
            if self._plain is not None:
                return super()._store(data, count, kind, component, target, bounds)
            size = len(data)
            if count == 0 or size == 0 or size > self._limit:
                raise self._error('source mesh has unsupported vertex/index buffer size')
            self._pad4()
            offset = self._length
            if offset + size > self._limit:
                raise self._error('research full-stock GLB would exceed safety limit')
            if not self._record(offset, size, count, kind, component, target, bounds):
                self._lists()
                return super()._store(data, count, kind, component, target, bounds)
            self._chunks.append(data)
            self._length += size
            return self._count - 1

        def accessor(self, values, kind, component, target, bounds=False):
            if self._plain is not None:
                return super().accessor(values, kind, component, target, bounds)
            source = np.ascontiguousarray(values)
            if source.size == 0 or source.nbytes > self._limit:
                raise self._error('source mesh has unsupported vertex/index buffer size')
            self._pad4()
            offset = self._length
            if offset + source.nbytes > self._limit:
                raise self._error('research full-stock GLB would exceed safety limit')
            limits = None
            if bounds:
                if source.ndim == 1:
                    limits = ([int(source.min())], [int(source.max())])
                else:
                    limits = ([float(x) for x in source.min(axis=0)], [float(x) for x in source.max(axis=0)])
            if not self._record(offset, source.nbytes, len(source), kind, component, target, limits):
                self._lists()
                return super().accessor(values, kind, component, target, bounds)
            data = source.tobytes()
            self._chunks.append(data)
            self._length += len(data)
            return self._count - 1

        def pack(self, scene_options, *, original_source_options=None, static_undeformed=False,
                 part_option_overlay=None, part_ao=None):
            if self._plain is None and self.meshes:
                result = _pack(self, scene_options, original_source_options, static_undeformed, part_option_overlay,
                               part_ao)
                if result is not None:
                    return result
            self._lists()
            return super().pack(scene_options, original_source_options=original_source_options,
                                static_undeformed=static_undeformed, part_option_overlay=part_option_overlay,
                                part_ao=part_ao)

    return NativeStockWriter


def make_writer(base, error, limit):
    """書き手を作る。部品が無ければ base()（今までの _Writer）。"""
    if _function() is None:
        return base()
    cls = _CLASSES.get(base)
    if cls is None:
        cls = _CLASSES[base] = _writer_class(base)
    return cls(error, limit)


def _scene_extras(scene_options, original_source_options, static_undeformed, part_option_overlay,
                  part_ao=None) -> dict:
    """_Writer.pack と同じ場面の extras（同じ鍵・同じ並び）。"""
    return {'lo4fh6_format': 'lo4fh6_source_chassis_scene_v1',
            'lo4fh6_part_options': scene_options,
            **({'lo4fh6_original_carbin_part_options': original_source_options}
               if original_source_options is not None else {}),
            **({'lo4fh6_part_option_overlay': part_option_overlay}
               if part_option_overlay is not None else {}),
            'lo4fh6_research_only': 'SOURCE_GEOMETRY_COVERAGE__NOT_GAME_RUNTIME_POSE_OR_SHADER',
            'lo4fh6_deformations': ('Original Skin/Morph declarations kept; the static preview needs no runtime pose, '
                                    'source payload NOT DECODED' if static_undeformed
                                    else 'Skin/Morph source-linked, coefficients/pose UNAPPLIED'),
            'lo4fh6_original_masks': 'Resource presence only, NOT native mask pixels',
            'lo4fh6_release_approval': False,
            # 部品の陰の画像（independent_chassis.part_ao_maps）
            **({'lo4fh6_part_ao': part_ao} if part_ao is not None else {})}


def _pack(writer, scene_options, original_source_options, static_undeformed, part_option_overlay,
          part_ao=None) -> bytes | None:
    nodes, meshes = writer.nodes, writer.meshes
    if type(nodes) is not list or type(meshes) is not list or len(nodes) != len(meshes):
        return None
    writer._pad4()
    rows: list = []
    append = rows.append
    node_words = array("Q")
    loose_verified = True
    for node, mesh in zip(nodes, meshes):
        if (type(node) is not dict or tuple(node) != _NODE_KEYS or type(mesh) is not dict
                or tuple(mesh) != _MESH_KEYS):
            return None
        primitives = mesh["primitives"]
        ordinal = node["mesh"]
        if type(primitives) is not list or not primitives or type(ordinal) is not int or ordinal < 0:
            return None
        extras = mesh["extras"]
        if loose_verified and not (type(extras) is dict
                                   and extras.get("lo4fh6_original_loose_modelbin_verified") is True):
            loose_verified = False
        node_extras = node["extras"]
        # node と mesh が同じ extras の辞書なら 1 回だけ書く（部品が 2 回写す）
        append((node["name"], mesh["name"], primitives, extras) if node_extras is extras
               else (node["name"], mesh["name"], primitives, extras, node_extras))
        node_words.append(ordinal)
    try:
        # 行は 1 回の json.dumps（C）で書く。部品は値の切れ目だけを探して写す
        text = _ENCODE((sorted(writer._kinds, key=writer._kinds.get), rows)).encode("utf-8")
        generator = _ENCODE(RESEARCH_GENERATOR).encode("utf-8")
        scene_extras = _ENCODE(_scene_extras(scene_options, original_source_options, static_undeformed,
                                             part_option_overlay, part_ao)).encode("utf-8")
    except (TypeError, ValueError, OverflowError, RecursionError, UnicodeEncodeError):
        # 今までの処理（json.dumps の全体）が同じ例外を出す
        return None
    # 最小・最大の型（今までの json.dumps で整数と小数の書き方が変わる）と、数が u64 に入るかを、まとめて確かめる
    if writer._float_bounds and set(map(type, chain.from_iterable(writer._float_bounds))) != _FLOAT_ONLY:
        return None
    if writer._int_bounds:
        ints = list(chain.from_iterable(writer._int_bounds))
        if set(map(type, ints)) != _INT_ONLY or max(ints) > _EXACT_INT or min(ints) < -_EXACT_INT:
            return None
    try:
        words = array("Q", (_LAYOUT, writer._length, writer._count, len(nodes)))
        words.extend(chain.from_iterable(writer._rows))
        floats = array("d", chain.from_iterable(writer._bounds))
    except (TypeError, OverflowError):
        return None
    if len(words) != 4 + 9 * writer._count or len(floats) != writer._bound_count:
        return None
    words.extend(node_words)
    js = _document(words, floats, text, generator + scene_extras, len(generator))
    if js is None:
        return None
    if len(js) + writer._length + 28 > writer._limit:
        raise writer._error('GLB including metadata exceeds research limit')
    glb = _glb(js, writer._length, writer._chunks)
    _LOCAL.research = {"glb": glb, "words": words, "floats": floats, "text": text,
                       "scene_extras": scene_extras, "length": writer._length, "chunks": writer._chunks,
                       "mesh_count": len(meshes), "loose_verified": loose_verified}
    return glb


def forget() -> None:
    """この糸で覚えた組み立ての断片を捨てる。"""
    _LOCAL.research = None


def functional_from_research(glb, *, mesh_count: int, source_paint_count: int, loose: bool, topology,
                             limit: int) -> bytes | None:
    """standard_converter._functional_static_preview_glb の書き換え（後半）を、組み立てたときの断片から行う。

    呼び出し側が前半の確かめ（証拠の数・入れ物の見出し）をしてから呼ぶ。扱えない・確かめに通らないときは None
    （呼び出し側の今までの処理が書き換え、不合格なら今までと同じ例外を出す）。
    """
    state = getattr(_LOCAL, "research", None)
    _LOCAL.research = None
    if state is None or state["glb"] is not glb or state["mesh_count"] != mesh_count:
        return None
    extras = json.loads(state["scene_extras"])
    if (not isinstance(extras, dict) or not extras.get("lo4fh6_research_only")
            or extras.get("lo4fh6_release_approval") is not False):
        return None
    # standard_converter._functional_static_preview_glb と同じ書き換え・同じ並び
    extras.pop("lo4fh6_research_only")
    extras["lo4fh6_static_preview_source_verified"] = True
    extras["lo4fh6_original_paint_surface_mesh_count"] = source_paint_count
    extras["lo4fh6_paint_livery_supported"] = bool(source_paint_count)
    extras["lo4fh6_paint_capability"] = (
        "SOURCE_PAINT_SURFACE_PRESENT__XBOX_UNVERIFIED"
        if source_paint_count else
        "NO_SOURCE_PAINT_SURFACE__LIVERY_APPLICATION_UNSUPPORTED"
    )
    if isinstance(topology, dict) and type(topology.get("standard_four_corner_eligible")) is bool:
        extras["lo4fh6_standard_four_corner_feow_eligible"] = topology["standard_four_corner_eligible"]
        extras["lo4fh6_original_wheelstyle_instance_count"] = topology.get(
            "original_unique_wheelstyle_instances", 0
        )
    extras["lo4fh6_static_preview_scope"] = (
        "ORIGINAL_MODELBIN_LOOSE_OVERLAY__VIEWER_FUNCTIONAL_CANDIDATE"
        if loose else "ORIGINAL_STOCK_STATIC__VIEWER_FUNCTIONAL_CANDIDATE"
    )
    if loose:
        if not state["loose_verified"]:
            return None
        extras["lo4fh6_loose_entry_source_verified"] = True
    extras["lo4fh6_release_approval"] = False
    extras["lo4fh6_xbox_visual_approval"] = False
    try:
        generator = _ENCODE(FUNCTIONAL_GENERATOR).encode("utf-8")
        scene_extras = _ENCODE(extras).encode("utf-8")
    except (TypeError, ValueError, OverflowError, RecursionError):
        return None
    session = state.get("session")
    if session is not None:
        # 変換の場（native_convert_stock）が組み立てた GLB は、同じ場が組み立て直す（2026-11-28）
        return session.repack(generator + scene_extras, len(generator), limit)
    js = _document(state["words"], state["floats"], state["text"], generator + scene_extras, len(generator))
    if js is None or 28 + len(js) + state["length"] > limit:
        return None
    return _glb(js, state["length"], state["chunks"])
