"""rM003：r485 の正規の面の経路のための、独立した FH6 のグループ・葉の正とする情報。

このプロジェクトの r32・rL の構造の読み取りで、並んだ描ける葉をすべて確かめてから、
語・色・オフセットを使う。変換・マスクの受け継ぎ・画像の描き方・シェーダー・
カメラ・画面は、すべて r485 のまま。知らない形のときや、
少しでも合わないときは、推測した意味でなく、r485 の層の値をバイトのまま使う。

元のバイト列・元の絵・非公開のオフセットは、記録に書かない。
"""
from __future__ import annotations

from .native_structure import decode_livery_structure
from .native_graphic_dispatch import classify_original_graphics
from .source_leaf_records import reference_word_alias


def bind_native_leaf_identity(payload: bytes, layers: list[dict]) -> tuple[list[dict], dict]:
    """自前の元データの葉の項目は、r485 と並びまで完全に一致したときだけ使う。

    (layers, aggregate_report) を返す。入力の並びとその中身は
    変えない。変換・マスクは、すべて r485 の層の並びから取る。
    """
    fallback = {'mode': 'r485_fallback', 'identity_source': 'r485',
                'transform_source': 'r485', 'mask_source': 'r485',
                'native_transform_parity_verified': False,
                'xbox_parity_verified': False}
    try:
        parsed = decode_livery_structure(payload)
        own = [shape for section in parsed.sections for shape in section.shapes]
        if len(own) != len(layers):
            return layers, {**fallback, 'reason': 'leaf_count_mismatch',
                            'r485_leaves': len(layers), 'native_leaves': len(own)}
        # どの値を変える前にも、並び全体を確かめる。集合だけの確かめは
        # 避ける。オフセットの重複や層の順の入れ替わりで、マスクが壊れるため。
        for shape, layer in zip(own, layers):
            if (shape.section != layer.get('section')
                    or shape.source_offset != layer.get('source_offset')
                    or reference_word_alias(shape.shape_word) != layer.get('shape_id')
                    or list(shape.color_rgba) != layer.get('color_rgba')):
                return layers, {**fallback, 'reason': 'ordered_leaf_identity_mismatch',
                                'r485_leaves': len(layers), 'native_leaves': len(own)}
        # rL の絵の振り分けでは、上位ビットの立った元の画像の ID と、
        # Vinyls.zip のベクターを区別する。四角形や、知らない ID の代用はしない。
        dispatch = classify_original_graphics(payload, parsed)
        raster_count = sum(bool(layer.get('is_raster_logo')) for layer in layers)
        if raster_count != dispatch['rasterLeaves']:
            return layers, {**fallback, 'reason': 'raster_dispatch_mismatch',
                            'r485_leaves': len(layers), 'native_leaves': len(own)}
        native_layers = []
        for shape, layer in zip(own, layers):
            item = dict(layer)
            item['shape_id'] = reference_word_alias(shape.shape_word)
            item['color_rgba'] = list(shape.color_rgba)
            item['source_offset'] = shape.source_offset
            native_layers.append(item)
        return native_layers, {
            'mode': 'native_leaf_fields', 'identity_source': 'rL-first-party',
            'transform_source': 'r485', 'mask_source': 'r485',
            'native_leaves': len(own),
            'native_groups': sum(len(s.groups) for s in parsed.sections),
            'max_group_depth': max((len(s.group_chain) for s in own), default=0),
            'native_raster_leaves': dispatch['rasterLeaves'],
            'native_vector_leaves': dispatch['vectorLeaves'],
            'all_ordered_leaves_verified': True,
            'native_transform_parity_verified': False,
            'xbox_parity_verified': False,
        }
    except Exception as error:  # 失敗しても安全に：うまく動いている r485 の経路は決して壊さない
        return layers, {**fallback, 'reason': 'native_decoder_rejected',
                        'error_type': type(error).__name__,
                        'r485_leaves': len(layers)}
