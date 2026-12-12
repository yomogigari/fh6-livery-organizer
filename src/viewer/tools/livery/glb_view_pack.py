"""車体の形の GLB の区画（bufferView）を、glTF の標準の拡張 EXT_meshopt_compression の形に詰める・戻す（2026-12-05）。

キャッシュに置く車体の形の GLB（_fh6-vehicle-cache/meshes の *.local-chassis-v*.glb）を小さくする。詰めた GLB を
今までどおり gzip（cache_gzip）で置くと、gzip だけのときの約 74% になる（手元の 6 台・部品 11 個）。

- 詰め方は Khronos の拡張の仕様（Appendix A のビットの並び）のとおり。頂点の属性は ATTRIBUTES、三角形のリストの
  番号は TRIANGLES、それ以外の番号は INDICES。頂点・三角形の順番は変えない。詰めるのは自前の部品（Rust、
  native/lo4fh6_native/src/view_pack.rs の lo4_glb_view_pack）だけで行う。部品が無いときは詰めない（今までの形で置く）。
- 戻すと、詰める前とまったく同じバイト列になる（JSON は元の文字列に拡張の記述を足しただけなので、足した記述を
  外して戻す。区画の外は 0 であることを詰めるときに確かめる）。Python の読み手（大きさ・頂点・SHA・差分・検査）は、
  cache_gzip が戻した中身（詰める前の GLB）を読む。
- 戻すのは部品（lo4_glb_view_unpack。区画ごとに糸で並べる）で行い、部品が無いとき（公開のソースから動かすときに、
  配布の EXE が詰めたキャッシュを読む場合など）は、下の Python の処理で同じバイト列に戻す（遅いが結果は同じ）。
- ページは詰めた区画を戻さない。表示のサーバーは、詰めて置いた GLB（車体・重ね合わせ・部品の選択肢）を、いつも
  詰める前の形に戻して渡す（inspector_server._glb_file_payload・_send_glb。車体の GLB はページが SHA-256 も照合する）。
  2026-12-05 に、ページの糸で three の展開器を使って戻す形も試したが、初めて開く時間が速くならなかったので外した
  （ページの CSP の script-src に 'wasm-unsafe-eval' が要り、展開器も後から取得する必要があった）。
- 車体の形は位置合わせの後の書き出し（wheel_morph_internal._write_chassis_glb）、ボディキット・部品の選択肢の
  重ね合わせは変換の入口（portable_mesh_converter.convert_vehicle_model_to_glb）で、検査の済んだ中身を詰める。
"""
from __future__ import annotations

import ctypes
import json
import re
import struct

from . import native_kernels

EXTENSION = "EXT_meshopt_compression"
_JSON_CHUNK = 0x4E4F534A
_BIN_CHUNK = 0x004E4942
# 足した記述（view_pack.rs と同じ文字列）
_VIEW_PREFIX = b'{"buffer":1,"extensions":{"EXT_meshopt_compression":{'
_VIEW_ORIGINAL = b'{"buffer":0,'
_FALLBACK_SUFFIX = b',"extensions":{"EXT_meshopt_compression":{"fallback":true}}}]'
_LIST_INSERT = b',"EXT_meshopt_compression"'
_BUFFERS = re.compile(rb'"buffers":\[\{"byteLength":(\d+)\},\{"byteLength":(\d+)' + re.escape(_FALLBACK_SUFFIX))
_DECLARED: dict = {}


class ViewPackError(ValueError):
    """詰めた GLB を戻せない（壊れている・詰めた形でない）。"""


def _function(name: str):
    lib = native_kernels.library()
    if lib is None:
        return None
    key = (id(lib), name)
    found = _DECLARED.get(key)
    if found is not None and found[0] is lib:
        return found
    try:
        function = getattr(lib, name)
    except AttributeError:
        return None
    function.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t),
                         ctypes.POINTER(ctypes.c_int32)]
    function.restype = ctypes.c_void_p
    found = (lib, function)
    _DECLARED[key] = found
    return found


def _call(name: str, data: bytes) -> tuple[bytes | None, int]:
    found = _function(name)
    if found is None:
        return None, -2
    lib, function = found
    from .native_glb import _take_bytes
    size = ctypes.c_size_t(0)
    status = ctypes.c_int32(-1)
    buffer = function(data, len(data), ctypes.byref(size), ctypes.byref(status))
    if not buffer:
        return None, int(status.value)
    try:
        out = _take_bytes(lib.lo4_buffer_take, (buffer,), int(size.value))
    finally:
        lib.lo4_buffer_free(buffer)
    return out, 0 if out is not None else -1


def pack(data: bytes) -> bytes | None:
    """詰めた GLB。部品が無い・扱わない形（画像の区画など）・壊れた GLB は None（呼ぶ側は詰めずに置く）。"""
    if type(data) is not bytes or not data:
        return None
    out, _status = _call("lo4_glb_view_pack", data)
    return out


def unpack(data: bytes | bytearray | memoryview) -> bytes:
    """詰めた GLB を、詰める前とまったく同じバイト列に戻す。戻せなければ ViewPackError。"""
    data = bytes(data)
    out, status = _call("lo4_glb_view_unpack", data)
    if out is not None:
        return out
    if status != -2:
        raise ViewPackError("詰めた GLB を戻せない")
    return unpack_python(data)


# ---- 部品が無いときの戻し（view_pack.rs と同じ結果） ----

def _chunks(data: bytes) -> tuple[bytes, bytes]:
    if len(data) < 20 or data[:4] != b"glTF" or struct.unpack_from("<I", data, 4)[0] != 2 \
            or struct.unpack_from("<I", data, 8)[0] != len(data):
        raise ViewPackError("GLB でない")
    found = []
    at = 12
    while at < len(data):
        if at + 8 > len(data):
            raise ViewPackError("GLB のチャンクが切れている")
        length, kind = struct.unpack_from("<II", data, at)
        if at + 8 + length > len(data):
            raise ViewPackError("GLB のチャンクが切れている")
        found.append((kind, data[at + 8:at + 8 + length]))
        at += 8 + length
    if len(found) != 2 or found[0][0] != _JSON_CHUNK or found[1][0] != _BIN_CHUNK:
        raise ViewPackError("JSON と BIN の 2 つのチャンクでない")
    return found[0][1], found[1][1]


def _json_body(chunk: bytes) -> bytes:
    body = chunk.rstrip(b" ")
    if (len(body) + 3) // 4 * 4 != len(chunk):
        raise ViewPackError("JSON の詰め物が違う")
    return body


def restore_json(text: bytes) -> bytes:
    """詰めた GLB の JSON の文字列から、足した記述を外す（view_pack.rs の restore_json と同じ）。"""
    out = bytearray()
    at = 0
    while True:
        found = text.find(_VIEW_PREFIX, at)
        if found < 0:
            break
        close = text.find(b"}},", found + len(_VIEW_PREFIX))
        if close < 0 or b"{" in text[found + len(_VIEW_PREFIX):close] or b"}" in text[found + len(_VIEW_PREFIX):close]:
            raise ViewPackError("区画の記述が違う")
        out += text[at:found] + _VIEW_ORIGINAL
        at = close + 3
    out += text[at:]
    restored = bytes(out)
    matches = list(_BUFFERS.finditer(restored))
    if len(matches) != 1 or restored.count(b'"buffers":[{"byteLength":') != 1:
        raise ViewPackError("buffers の記述が違う")
    match = matches[0]
    restored = restored[:match.start()] + b'"buffers":[{"byteLength":' + match.group(2) + b"}]" + restored[match.end():]
    if restored.count(_LIST_INSERT) != 2:
        raise ViewPackError("拡張の一覧の記述が違う")
    restored = restored.replace(_LIST_INSERT, b"")
    if EXTENSION.encode("ascii") in restored:
        raise ViewPackError("拡張の記述が残っている")
    return restored


def _unzigzag8(value: int) -> int:
    return (value >> 1) ^ (-(value & 1) & 0xFF)


def _decode_attributes(src: bytes, count: int, stride: int) -> bytearray:
    if stride <= 0 or stride % 4 or stride > 256:
        raise ViewPackError("区画の幅が違う")
    tail = max(stride, 32)
    if len(src) < 1 + tail or src[0] != 0xA0:
        raise ViewPackError("頂点の区画の見出しが違う")
    end = len(src) - tail
    out = bytearray(count * stride)
    previous = bytearray(src[len(src) - stride:])
    max_block = min((8192 // stride) & ~15, 256)
    at = 1
    start = 0
    unzig = [_unzigzag8(v) for v in range(256)]
    while start < count:
        n = min(count - start, max_block)
        groups = (n + 15) // 16
        header_len = (groups + 3) // 4
        for k in range(stride):
            if at + header_len > end:
                raise ViewPackError("頂点の区画が短い")
            header = src[at:at + header_len]
            at += header_len
            deltas = []
            for g in range(groups):
                mode = (header[g // 4] >> ((g % 4) * 2)) & 3
                if mode == 0:
                    deltas.extend((0,) * 16)
                elif mode == 3:
                    if at + 16 > end:
                        raise ViewPackError("頂点の区画が短い")
                    deltas.extend(src[at:at + 16])
                    at += 16
                else:
                    bits = 2 if mode == 1 else 4
                    packed = 4 if mode == 1 else 8
                    sentinel = (1 << bits) - 1
                    if at + packed > end:
                        raise ViewPackError("頂点の区画が短い")
                    per = 8 // bits
                    group = [(src[at + i // per] >> (8 - bits * (i % per + 1))) & sentinel for i in range(16)]
                    at += packed
                    for i in range(16):
                        if group[i] == sentinel:
                            if at >= end:
                                raise ViewPackError("頂点の区画が短い")
                            group[i] = src[at]
                            at += 1
                    deltas.extend(group)
            value = previous[k]
            base = start * stride + k
            for i in range(n):
                value = (value + unzig[deltas[i]]) & 0xFF
                out[base + i * stride] = value
        previous = out[(start + n - 1) * stride:(start + n) * stride]
        start += n
    if at != end:
        raise ViewPackError("頂点の区画の長さが違う")
    return out


def _read_varint(src: bytes, at: int, end: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        if at >= end or shift > 28:
            raise ViewPackError("番号の区画が短い")
        byte = src[at]
        at += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, at
        shift += 7


def _unzigzag32(value: int) -> int:
    return (value >> 1) ^ (-(value & 1) & 0xFFFFFFFF)


def _decode_triangles(src: bytes, count: int) -> list[int]:
    if count % 3 or len(src) < 1 + count // 3 + 16 or src[0] != 0xE1:
        raise ViewPackError("三角形の区画の見出しが違う")
    table = src[len(src) - 16:]
    if table[14] or table[15]:
        raise ViewPackError("三角形の区画の表が違う")
    end = len(src) - 16
    data_at = 1 + count // 3
    edges = [(0, 0)] * 16
    edge_at = edge_count = 0
    vertices = [0] * 16
    vertex_at = vertex_count = 0
    nxt = last = 0
    out = [0] * count
    mask = 0xFFFFFFFF

    for t in range(count // 3):
        code = src[1 + t]
        high, low = code >> 4, code & 15
        if high < 15:
            if high >= edge_count:
                raise ViewPackError("三角形の区画が違う")
            a, b = edges[(edge_at + 15 - high) & 15]
            if low == 0:
                c = nxt
                nxt = (nxt + 1) & mask
                vertices[vertex_at] = c; vertex_at = (vertex_at + 1) & 15; vertex_count = min(vertex_count + 1, 16)
            elif low <= 12:
                if low >= vertex_count:
                    raise ViewPackError("三角形の区画が違う")
                c = vertices[(vertex_at + 15 - low) & 15]
            else:
                if low == 0xD:
                    c = (last - 1) & mask
                elif low == 0xE:
                    c = (last + 1) & mask
                else:
                    value, data_at = _read_varint(src, data_at, end)
                    c = (last + _unzigzag32(value)) & mask
                last = c
                vertices[vertex_at] = c; vertex_at = (vertex_at + 1) & 15; vertex_count = min(vertex_count + 1, 16)
            for edge in ((c, b), (a, c)):
                edges[edge_at] = edge; edge_at = (edge_at + 1) & 15; edge_count = min(edge_count + 1, 16)
        else:
            if low < 14:
                explicit_a, zw = False, table[low]
            else:
                if data_at >= end:
                    raise ViewPackError("三角形の区画が短い")
                zw = src[data_at]
                data_at += 1
                explicit_a = low == 15
                if zw == 0:
                    nxt = 0
            zb, zc = zw >> 4, zw & 15

            def from_fifo(z: int) -> int:
                if z - 1 >= vertex_count:
                    raise ViewPackError("三角形の区画が違う")
                return vertices[(vertex_at + 15 - (z - 1)) & 15]

            a = b = c = 0
            if not explicit_a:
                a = nxt; nxt = (nxt + 1) & mask
            if zb == 0:
                b = nxt; nxt = (nxt + 1) & mask
            elif zb < 15:
                b = from_fifo(zb)
            if zc == 0:
                c = nxt; nxt = (nxt + 1) & mask
            elif zc < 15:
                c = from_fifo(zc)
            if explicit_a:
                value, data_at = _read_varint(src, data_at, end)
                a = last = (last + _unzigzag32(value)) & mask
            if zb == 15:
                value, data_at = _read_varint(src, data_at, end)
                b = last = (last + _unzigzag32(value)) & mask
            if zc == 15:
                value, data_at = _read_varint(src, data_at, end)
                c = last = (last + _unzigzag32(value)) & mask
            pushed = [a] + ([b] if zb in (0, 15) else []) + ([c] if zc in (0, 15) else [])
            for v in pushed:
                vertices[vertex_at] = v; vertex_at = (vertex_at + 1) & 15; vertex_count = min(vertex_count + 1, 16)
            for edge in ((b, a), (c, b), (a, c)):
                edges[edge_at] = edge; edge_at = (edge_at + 1) & 15; edge_count = min(edge_count + 1, 16)
        out[t * 3:t * 3 + 3] = (a, b, c)
    if data_at != end:
        raise ViewPackError("三角形の区画の長さが違う")
    return out


def _decode_indices(src: bytes, count: int) -> list[int]:
    if len(src) < 1 + count + 4 or src[0] != 0xD1:
        raise ViewPackError("番号の区画の見出しが違う")
    end = len(src) - 4
    at = 1
    last = [0, 0]
    out = []
    for _ in range(count):
        value, at = _read_varint(src, at, end)
        base = value & 1
        delta = (value >> 2) ^ (-((value >> 1) & 1) & 0xFFFFFFFF)
        last[base] = (last[base] + delta) & 0xFFFFFFFF
        out.append(last[base])
    if at != end:
        raise ViewPackError("番号の区画の長さが違う")
    return out


def decode_view(src: bytes, count: int, stride: int, mode: str) -> bytes:
    """詰めた流れ 1 つを区画の中身へ戻す（mode は "ATTRIBUTES"・"TRIANGLES"・"INDICES"）。"""
    if mode == "ATTRIBUTES":
        return bytes(_decode_attributes(src, count, stride))
    if stride not in (2, 4):
        raise ViewPackError("番号の幅が違う")
    values = _decode_triangles(src, count) if mode == "TRIANGLES" else _decode_indices(src, count)
    if stride == 2 and any(v > 0xFFFF for v in values):
        raise ViewPackError("16 ビットの番号に入らない")
    return struct.pack(f"<{count}{'H' if stride == 2 else 'I'}", *values)


def unpack_python(data: bytes) -> bytes:
    """詰めた GLB を Python だけで元のバイト列に戻す（部品が無いとき）。"""
    json_chunk, packed = _chunks(data)
    body = _json_body(json_chunk)
    try:
        doc = json.loads(body)
    except ValueError as exc:
        raise ViewPackError("JSON が読めない") from exc
    buffers = doc.get("buffers")
    if not isinstance(buffers, list) or len(buffers) != 2:
        raise ViewPackError("buffers が違う")
    declared = int(buffers[1]["byteLength"])
    original_json = restore_json(body)
    out = bytearray((declared + 3) // 4 * 4)
    for view in doc.get("bufferViews") or []:
        ext = (view.get("extensions") or {}).get(EXTENSION)
        if not isinstance(ext, dict) or view.get("buffer") != 1 or ext.get("buffer") != 0:
            raise ViewPackError("区画の記述が違う")
        if ext.get("filter", "NONE") != "NONE":
            raise ViewPackError("扱わない filter")
        target = int(view.get("byteOffset") or 0)
        length = int(view["byteLength"])
        count, stride = int(ext["count"]), int(ext["byteStride"])
        source = int(ext.get("byteOffset") or 0)
        source_end = source + int(ext["byteLength"])
        if count * stride != length or target + length > declared or source_end > len(packed):
            raise ViewPackError("区画の大きさが違う")
        out[target:target + length] = decode_view(packed[source:source_end], count, stride, str(ext.get("mode")))
    json_pad = (4 - len(original_json) % 4) % 4
    json_chunk_out = original_json + b" " * json_pad
    total = 12 + 8 + len(json_chunk_out) + 8 + len(out)
    return b"".join([b"glTF", struct.pack("<II", 2, total), struct.pack("<I", len(json_chunk_out)), b"JSON",
                     json_chunk_out, struct.pack("<I", len(out)), b"BIN\x00", bytes(out)])
