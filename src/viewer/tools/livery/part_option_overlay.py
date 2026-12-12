"""部品の選択肢（バンパー・ボンネット・サイドスカート・リアウイング）ごとの重ね合わせのGLB。

- 選択肢を初めて選んだときに、その選択肢で加わる部品だけを変換し（Carbinの配置のまま）、
  車種ごとのキャッシュ（_fh6-vehicle-cache/part-options）に保存する。全選択肢を一括では作らない。
- GLBのシーンの lo4fh6_part_option_overlay に、置き換える純正の部品の識別子を記録する。
  Viewerは、その部品を隠して重ね合わせの部品を描く。
- 選べる選択肢は、車体のGLBに記録した原本Carbinの選択肢の一覧（lo4fh6_original_carbin_part_options）から、
  今の車体（CarBody）の選択肢に限る。表示名は段階（Level）と番号。
- 製造元の名前（日本語・英語）は、GameDB の選択肢の表の ManufacturerId から、ゲームの文字列の表
  （List_PartManufacturer）で引いて加える（with_manufacturer_names）。引けなければ付けない。
"""
from __future__ import annotations

from contextlib import closing
import json
import os
import re
import sqlite3
import struct
from pathlib import Path

from .vehicle_analysis_cache import mark_used

PART_OPTION_FAMILIES = ("FrontBumper", "RearBumper", "Hood", "SideSkirts", "RearWing")
# 重ね合わせのGLBの版。作り方を変えたら上げる（車体のGLBの版 LOCAL_CHASSIS_FORMAT_REVISION も名前に入る）。
# 2：車全体の LOD を 1 つの段階にそろえる（2026-11-22）。
# 3（2026-12-05）：区画を EXT_meshopt_compression の形に詰めて gzip で置く（読む所は cache_gzip が同じ中身に戻す）。
PART_OPTION_OVERLAY_REVISION = 3
PART_OPTION_CACHE_DIR = "part-options"
# 種類ごとの GameDB の選択肢の表（Id は原本Carbinの選択肢の番号と同じ）
PART_OPTION_GAMEDB_TABLES = {
    "FrontBumper": "List_UpgradeCarBodyFrontBumper",
    "RearBumper": "List_UpgradeCarBodyRearBumper",
    "Hood": "List_UpgradeCarBodyHood",
    "SideSkirts": "List_UpgradeCarBodySideSkirt",
    "RearWing": "List_UpgradeRearWing",
}
# List_PartManufacturer の 0（なし）と 1（「ストック」）は製造元として表示しない。
_NO_MANUFACTURER_IDS = (0, 1)


class PartOptionOverlayError(ValueError):
    pass


def glb_document(path: Path | str, spec: dict | None = None) -> dict:
    """GLB の文書。spec（native_glb.project_json の型）を渡すと、自前の部品でその所だけを取り出す（2026-11-23。
    使えないときは全部を読む。取り出した値を読む処理は、全部を読んだときと同じ結果になる）。"""
    # gzip で置いた車体の GLB（cache_gzip。2026-11-29）は展開して読む。以前は置いたままのバイト列を読んでいたので、
    # gzip で置くようになってから「GLBではありません」で止まり、ブリッジが部品の選択肢を登録しなかった（2026-11-30 に直した）
    # 文書だけを読む（詰めて置いた物は、区画を戻さずに先頭だけを作る。2026-12-05）
    from .cache_gzip import open_content
    with open_content(path) as handle:
        head = handle.read(20)
        size = struct.unpack_from("<I", head, 12)[0] if len(head) == 20 else 0
        raw = head + handle.read(size) if 0 < size <= 256 * 1024 * 1024 else head
    if len(raw) < 20 or raw[:4] != b"glTF":
        raise PartOptionOverlayError("GLBではありません")
    length, tag = struct.unpack_from("<I4s", raw, 12)
    if tag != b"JSON":
        raise PartOptionOverlayError("GLBのJSONがありません")
    chunk = raw[20:20 + length]
    if spec is not None:
        from .native_glb import project_json
        projected = project_json(chunk, spec)
        if projected is not None:
            return projected
    return json.loads(chunk)


# 目録と重ね合わせが GLB の文書から読む所（最初の場面の extras の 1 つの鍵だけ）
CATALOG_SPEC = {"scenes": [{"extras": {"lo4fh6_original_carbin_part_options": True}}]}
OVERLAY_SPEC = {"scenes": [{"extras": {"lo4fh6_part_option_overlay": True}}]}


def part_option_catalog(document: dict, *, car_body_id: int | None = None) -> list[dict]:
    """選べる部品の選択肢の一覧（種類ごと。選択肢が 2 つ以上ある種類だけ）。

    car_body_id を省くと、純正の車体（CarBody の純正の選択肢）の番号を使う。
    リアウイング等の car_body_id が -1 の選択肢は、車体に関係なく選べる。
    """
    scenes = document.get("scenes") or []
    extras = (scenes[0].get("extras") if scenes and isinstance(scenes[0], dict) else None) or {}
    rows = [row for row in extras.get("lo4fh6_original_carbin_part_options") or [] if isinstance(row, dict)]
    if car_body_id is None:
        bodies = [row.get("id") for row in rows if row.get("part_type") == "CarBody" and row.get("is_stock") is True]
        car_body_id = bodies[0] if len(bodies) == 1 and type(bodies[0]) is int else None
    catalog = []
    for family in PART_OPTION_FAMILIES:
        options = [
            {"id": row["id"], "level": int(row.get("level") or 0), "is_stock": row.get("is_stock") is True}
            for row in rows
            if row.get("part_type") == family and type(row.get("id")) is int
            and (row.get("car_body_id") in (-1, None) or row.get("car_body_id") == car_body_id)
        ]
        options.sort(key=lambda option: (not option["is_stock"], option["level"], option["id"]))
        if len(options) >= 2 and options[0]["is_stock"]:
            catalog.append({"family": family, "options": options})
    return catalog


def without_missing_shapes(catalog: list[dict], missing: set[tuple[str, int]]) -> list[dict]:
    """形のデータがゲームに無い選択肢を一覧から外す（missing は vehicle_assets.part_options_without_shape。2026-12-03）。

    原本の一覧にだけ残る選択肢で、選ぶと標準の部品を隠すだけになる。標準は外さず、標準だけになった種類は一覧から外す。
    """
    if not missing:
        return catalog
    kept = []
    for entry in catalog:
        options = [option for option in entry["options"]
                   if option["is_stock"] or (entry["family"].casefold(), option["id"]) not in missing]
        if len(options) >= 2:
            kept.append({**entry, "options": options})
    return kept


def changed_families(variant: dict) -> set[str]:
    """ボディキットの計画が、標準と違う形にする部品の種類。"""
    known = variant.get("changed_families")
    if isinstance(known, list):
        return {str(name) for name in known}
    plans = variant.get("families")
    return {str(plan.get("part_enum")) for plan in (plans if isinstance(plans, list) else [])
            if isinstance(plan, dict) and (plan.get("removed_entries") or plan.get("added_entries"))}


def body_kit_part_option_catalogs(document: dict, variants: list[dict], *,
                                  body_ids: dict[int, int] | None = None) -> dict[int, list[dict]]:
    """ボディキット（body_kit_part_id）ごとの、選べる部品の選択肢の一覧（2026-11-30）。

    - Carbin に CarBody の選択肢があるボディキット（ワイドボディ等の本物の車体）は、その車体の部品だけにする。
      部品の行の car_body_id は車体の番号（GameDB の List_UpgradeCarBody の CarBodyID）で、CarBody の選択肢の番号
      （同じ表の Id。ボディキットの番号）とは違うことがある（例 260100 → 260001）。対応は body_ids（Id → CarBodyID）
      から引く（参考にした製品も GameDB の表の結び付けで対応させ、番号の形からは推し量らない）。対応が分からない
      標準でない車体は、車体に関係しない部品（car_body_id が -1。リアウイング等）だけにする。
    - CarBody の選択肢が無い車（ボディキットは、同じ番号の部品の組。3307・295・4038 など）は、どのボディキットでも
      標準の車体の部品の一覧を使う。
    - どちらでも、ボディキットが標準でない選択肢を決めている種類（ボディキットの part_selection）は一覧から外す。
      その種類の部品はボディキットの重ね合わせが描いていて、部品の選択肢を重ねると 2 つの部品が重なる。
    """
    scenes = document.get("scenes") or []
    extras = (scenes[0].get("extras") if scenes and isinstance(scenes[0], dict) else None) or {}
    rows = [row for row in extras.get("lo4fh6_original_carbin_part_options") or [] if isinstance(row, dict)]
    car_bodies = {row.get("id"): row for row in rows
                  if row.get("part_type") == "CarBody" and type(row.get("id")) is int}
    # CarBody の無い車の、部品の行が指す車体の番号（ふつうは 1 つ。例 3307000）
    row_bodies = {row.get("car_body_id") for row in rows
                  if type(row.get("car_body_id")) is int and row.get("car_body_id") != -1}
    catalogs: dict[int, list[dict]] = {}
    for variant in variants or []:
        if not isinstance(variant, dict):
            continue
        try:
            part_id = int(variant.get("body_kit_part_id"))
        except (TypeError, ValueError):
            continue
        body = car_bodies.get(part_id)
        if body is None:
            # 部品の組のボディキット：標準の車体の部品（行の車体が 1 つなら、それ。違えば番号が同じ車体）
            if car_bodies:
                car_body_id = None
            elif len(row_bodies) == 1:
                car_body_id = next(iter(row_bodies))
            else:
                car_body_id = part_id if part_id in row_bodies else -2
        elif body_ids and type(body_ids.get(part_id)) is int:
            car_body_id = body_ids[part_id]
        elif body.get("is_stock") is True:
            car_body_id = None
        else:
            car_body_id = -2  # どの部品の行とも合わない番号（車体に関係しない部品だけが残る）
        catalog = part_option_catalog(document, car_body_id=car_body_id)
        selection = variant.get("part_selection") if isinstance(variant.get("part_selection"), dict) else {}
        fixed = set()
        for entry in catalog:
            stock = next((option["id"] for option in entry["options"] if option["is_stock"]), None)
            chosen = selection.get(entry["family"])
            if type(chosen) is int and chosen != stock:
                fixed.add(entry["family"])
        # キットの重ね合わせが形を替えた種類も外す（その車体用の標準の部品。選択肢を重ねると 2 つの部品が重なる）
        fixed.update(changed_families(variant))
        catalogs[part_id] = [entry for entry in catalog if entry["family"] not in fixed]
    return catalogs


def body_kit_part_option_catalogs_for_file(path: Path | str, variants: list[dict], *,
                                           body_ids: dict[int, int] | None = None) -> dict[int, list[dict]]:
    """body_kit_part_option_catalogs(glb_document(path), ...) と同じ一覧（同じプロセスで同じ入力なら覚えた写し）。"""
    from .process_file_memo import RECENT_VEHICLES, remembered
    target = Path(path)
    slim = [{"body_kit_part_id": item.get("body_kit_part_id"), "part_selection": item.get("part_selection"),
             "changed_families": sorted(changed_families(item))}
            for item in variants or [] if isinstance(item, dict)]
    key = json.dumps([slim, sorted((body_ids or {}).items())], sort_keys=True, default=str)
    return remembered("body-kit-part-option-catalogs", [target], key,
                      lambda: body_kit_part_option_catalogs(glb_document(target, CATALOG_SPEC), slim,
                                                            body_ids=body_ids),
                      limit=RECENT_VEHICLES)


def car_body_ids_from_gamedb(database: Path | str, car_id: int) -> dict[int, int]:
    """GameDB の List_UpgradeCarBody の、CarBody の選択肢の番号（Id）→ 車体の番号（CarBodyID）。読めなければ空。"""
    from .process_file_memo import RECENT_VEHICLES, remembered

    def read() -> dict[int, int]:
        path = Path(database).resolve()
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
            return {int(option_id): int(body_id) for option_id, body_id in connection.execute(
                "select Id, CarBodyID from List_UpgradeCarBody where Ordinal = ?", (int(car_id),))
                if type(option_id) is int and type(body_id) is int}
    try:
        return remembered("car-body-ids", [Path(database)], int(car_id), read, limit=RECENT_VEHICLES)
    except (sqlite3.Error, OSError, ValueError):
        return {}


def part_option_catalog_for_file(path: Path | str, *, car_body_id: int | None = None) -> list[dict]:
    """part_option_catalog(glb_document(path)) と同じ一覧。

    同じプロセスで同じ GLB のファイル（場所・大きさ・更新日時が同じ）と同じ車体の一覧は覚えて写しを返す
    （同じ車のペイントを続けて開くたびに、約 35 MB の GLB を読んで目次を解析していた。約 0.04 秒。2026-11-20）。
    """
    from .process_file_memo import RECENT_VEHICLES, remembered
    target = Path(path)
    return remembered("part-option-catalog", [target], car_body_id,
                      lambda: part_option_catalog(glb_document(target, CATALOG_SPEC), car_body_id=car_body_id),
                      limit=RECENT_VEHICLES)


def with_manufacturer_names(catalog: list[dict], *, database: Path | str,
                            content_root: Path | str) -> list[dict]:
    """純正以外の選択肢に製造元の名前 {"ja": ..., "en": ...} を加えた一覧を返す（元の一覧は変えない）。

    GameDB・文字列の表が読めない、または名前が無い選択肢には付けない（表示は段階と番号のまま）。
    同じプロセスで、同じ GameDB・文字列の表のファイル（場所・大きさ・更新日時）と同じ一覧の結果は覚えて写しを返す
    （入れ替えのたびに GameDB を開いていた。1 台 約 7 ms。2026-11-28）。
    """
    from .game_string_table import LANGUAGE_ARCHIVES, STRING_TABLE_DIR
    from .process_file_memo import RECENT_VEHICLES, remembered
    files = [Path(database)] + [Path(content_root) / STRING_TABLE_DIR / f"{name}.zip"
                                for name in LANGUAGE_ARCHIVES.values()]
    key = (os.path.normcase(os.path.abspath(content_root)), json.dumps(catalog, sort_keys=True, default=str))
    return remembered("part-option-maker-names", files, key,
                      lambda: _with_manufacturer_names(catalog, database=database, content_root=content_root),
                      limit=RECENT_VEHICLES)


def _with_manufacturer_names(catalog: list[dict], *, database: Path | str,
                             content_root: Path | str) -> list[dict]:
    from .game_string_table import LANGUAGE_ARCHIVES, load_string_table, resolve_string_key

    result = [{**entry, "options": [dict(option) for option in entry["options"]]} for entry in catalog]
    wanted = {entry["family"]: [option["id"] for option in entry["options"] if not option["is_stock"]]
              for entry in result if entry["family"] in PART_OPTION_GAMEDB_TABLES}
    if not any(wanted.values()):
        return result
    path = Path(database).resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        keys = dict(connection.execute("select Id, PartManufacturer from List_PartManufacturer"))
        makers: dict[tuple[str, int], int] = {}
        for family, ids in wanted.items():
            if not ids:
                continue
            table = PART_OPTION_GAMEDB_TABLES[family]
            marks = ",".join("?" * len(ids))
            for option_id, maker in connection.execute(
                    f"select Id, ManufacturerId from {table} where Id in ({marks})", ids):
                if type(maker) is int and maker not in _NO_MANUFACTURER_IDS:
                    makers[(family, option_id)] = maker
    tables = {language: load_string_table(content_root, language, "List_PartManufacturer")
              for language in LANGUAGE_ARCHIVES}
    for entry in result:
        for option in entry["options"]:
            maker = makers.get((entry["family"], option["id"]))
            if maker is None:
                continue
            names = {language: resolve_string_key(table, keys.get(maker)) for language, table in tables.items()}
            if all(names.values()):
                option["manufacturer"] = names
    return result


def body_kit_makers(database: Path | str, car_id: int, content_root: Path | str) -> dict[int, dict[str, str]]:
    """ボディキット（CarBody の番号）→ 製造元の名前 {"ja": ..., "en": ...}（ゲームの文字列の表から。2026-12-03）。

    同じプロセスで、同じ GameDB・文字列の表のファイルの結果は覚える。
    """
    from .game_string_table import LANGUAGE_ARCHIVES, STRING_TABLE_DIR, load_string_table, resolve_string_key
    from .process_file_memo import RECENT_VEHICLES, remembered
    path = Path(database).resolve()
    files = [path] + [Path(content_root) / STRING_TABLE_DIR / f"{name}.zip" for name in LANGUAGE_ARCHIVES.values()]

    def read() -> dict[int, dict[str, str]]:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
            rows = connection.execute("select Id, ManufacturerID from List_UpgradeCarBody where Ordinal=? and IsStock=0",
                                      (int(car_id),)).fetchall()
            keys = dict(connection.execute("select Id, PartManufacturer from List_PartManufacturer")) if rows else {}
        tables = {language: load_string_table(content_root, language, "List_PartManufacturer")
                  for language in LANGUAGE_ARCHIVES} if rows else {}
        result = {}
        for part_id, maker in rows:
            names = {language: resolve_string_key(table, keys.get(maker)) for language, table in tables.items()}
            if maker not in _NO_MANUFACTURER_IDS and all(names.values()):
                result[int(part_id)] = names
        return result
    return remembered("body-kit-makers", files, (os.path.normcase(os.path.abspath(content_root)), int(car_id)), read,
                      limit=RECENT_VEHICLES)


def single_part_family(variant: dict) -> tuple[str, int] | None:
    """ボディキットの計画が、車体（CarBody）を替えずに部品を 1 種類だけ替える物なら（種類, 部品の番号）。違えば None。

    CarBody の無い車（例：4354 Jaguar XJS）のキットは、同じ番号の部品の組で、1 つだけの物はフロントバンパー等の交換部品
    そのものである（GameDB の List_UpgradeCarBody には無く、List_UpgradeCarBodyFrontBumper 等にある）。
    """
    selection = variant.get("part_selection")
    if not isinstance(selection, dict) or any(str(key).casefold() == "carbody" for key in selection):
        return None
    # 形の変わる種類で決める。形が標準と同じ部品だけの組（例：1478002 のフロントバンパー）は、選んだ種類で決める
    changed = changed_families(variant) or {str(key) for key in selection}
    if len(changed) != 1:
        return None
    family = next(iter(changed))
    part_id = next((value for key, value in selection.items() if str(key).casefold() == family.casefold()), None)
    return (family, part_id) if type(part_id) is int else None


def body_kit_part_names(database: Path | str, car_id: int, content_root: Path | str,
                        variants: list[dict]) -> dict[int, dict]:
    """部品を 1 種類だけ替えるボディキット（body_kit_part_id）→ ゲームの言葉の名前（2026-12-08）。

    返す値は {"part_type_name": {"ja","en"}, "part_manufacturer": {"ja","en"}（あれば）, "part_level": 段階（あれば）}。
    - 部品の種類の名前：GameDB の UpgradeTypes（PartName → Name のキー）を、ゲームの文字列の表 UpgradeTypes で引く
      （アップグレードの画面の「フロントバンパー」等）。
    - 製造元・段階：GameDB の Data_UpgradePart（PartName → 部品の表の名前・製造元の有無）の表（List_UpgradeCarBodyFrontBumper
      等）の、その部品の番号の行の ManufacturerId・Level。製造元の名前は List_PartManufacturer の文字列の表で引く。
    ゲームの言葉が引けない物は入れない（呼び出し側は今までの名前を使う）。同じプロセスで同じファイルの結果は覚える。
    """
    from .game_string_table import LANGUAGE_ARCHIVES, STRING_TABLE_DIR, load_string_table, resolve_string_key
    from .process_file_memo import RECENT_VEHICLES, remembered
    wanted = {}
    for variant in variants or []:
        # 標準は「標準」と出すので引かない
        if not isinstance(variant, dict) or variant.get("variant_hint") == "stock":
            continue
        found = single_part_family(variant)
        if found is not None and type(variant.get("body_kit_part_id")) is int:
            wanted[variant["body_kit_part_id"]] = found
    if not wanted:
        return {}
    path = Path(database).resolve()
    files = [path] + [Path(content_root) / STRING_TABLE_DIR / f"{name}.zip" for name in LANGUAGE_ARCHIVES.values()]

    def read() -> dict[int, dict]:
        rows: dict[int, tuple[str | None, object, object]] = {}
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
            makers = dict(connection.execute("select Id, PartManufacturer from List_PartManufacturer"))
            for kit_id, (family, part_id) in wanted.items():
                types = {row[0] for row in connection.execute(
                    "select Name from UpgradeTypes where PartName = ? collate nocase", (family,))}
                parts = connection.execute("select TableName, HasManufacturerId from Data_UpgradePart "
                                           "where PartName = ? collate nocase", (family,)).fetchall()
                # 種類の名前・部品の表が 1 つに決まらない種類は引かない
                type_key = next(iter(types)) if len(types) == 1 else None
                level = maker = None
                if len(parts) == 1 and re.fullmatch(r"List_Upgrade\w+", str(parts[0][0] or "")):
                    found = connection.execute(f"select Level, ManufacturerId from {parts[0][0]} where Id = ?",
                                               (part_id,)).fetchone()
                    if found is not None:
                        level = found[0]
                        maker = found[1] if parts[0][1] else None
                rows[kit_id] = (type_key, level, maker)
        type_tables = {language: load_string_table(content_root, language, "UpgradeTypes")
                       for language in LANGUAGE_ARCHIVES}
        maker_tables = {language: load_string_table(content_root, language, "List_PartManufacturer")
                        for language in LANGUAGE_ARCHIVES}
        result: dict[int, dict] = {}
        for kit_id, (type_key, level, maker) in rows.items():
            names = {language: resolve_string_key(table, type_key) for language, table in type_tables.items()}
            if not all(names.values()):
                continue
            entry: dict = {"part_type_name": names}
            if type(level) is int:
                entry["part_level"] = level
            if type(maker) is int and maker not in _NO_MANUFACTURER_IDS:
                maker_names = {language: resolve_string_key(table, makers.get(maker))
                               for language, table in maker_tables.items()}
                if all(maker_names.values()):
                    entry["part_manufacturer"] = maker_names
            result[kit_id] = entry
        return result
    key = (os.path.normcase(os.path.abspath(content_root)), int(car_id),
           tuple(sorted((kit_id, family, part_id) for kit_id, (family, part_id) in wanted.items())))
    return remembered("body-kit-part-names", files, key, read, limit=RECENT_VEHICLES)


def part_option_overlay_path(cache_root: Path | str, *, model_code: str, archive_sha256: str,
                             family: str, option_id: int) -> Path:
    from .portable_mesh_converter import LOCAL_CHASSIS_FORMAT_REVISION
    return (Path(cache_root) / PART_OPTION_CACHE_DIR
            / (f"{model_code}-{archive_sha256[:16]}-v{LOCAL_CHASSIS_FORMAT_REVISION}"
               f"-r{PART_OPTION_OVERLAY_REVISION}-{family}-{option_id}.glb"))


def prepared_part_option_overlay(asset, cache_root: Path | str, *, archive_sha256: str, family: str,
                                 option_id: int, catalog: list[dict]) -> Path:
    """選択肢の重ね合わせのGLB（無ければ変換して保存する）。catalog に無い選択肢は拒否する。"""
    allowed = {(entry["family"], option["id"]) for entry in catalog for option in entry["options"]
               if not option["is_stock"]}
    if family not in PART_OPTION_FAMILIES or type(option_id) is not int or (family, option_id) not in allowed:
        raise PartOptionOverlayError("選べない部品の選択肢です")
    if not isinstance(archive_sha256, str) or len(archive_sha256) != 64:
        raise PartOptionOverlayError("車両ZIPのSHA256がありません")
    target = part_option_overlay_path(cache_root, model_code=asset.model_code, archive_sha256=archive_sha256,
                                      family=family, option_id=option_id)
    if target.is_file():
        mark_used(target)
        return target
    from .portable_mesh_converter import convert_vehicle_model_to_glb
    target.parent.mkdir(parents=True, exist_ok=True)
    convert_vehicle_model_to_glb(asset, target, part_selection={family: option_id}, part_overlay_only=True)
    overlay = (glb_document(target, OVERLAY_SPEC)["scenes"][0].get("extras") or {}).get(
        "lo4fh6_part_option_overlay") or {}
    if overlay.get("family") != family or overlay.get("option_id") != option_id:
        target.unlink(missing_ok=True)
        raise PartOptionOverlayError("重ね合わせのGLBの選択肢が一致しません")
    return target
