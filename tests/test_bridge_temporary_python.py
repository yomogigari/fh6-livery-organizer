"""Navigator Bridge の Organizer 連携の登録で、残らない Python・コンソールウィンドウを出す Python を登録しないことの確認。

- 登録する Python は、venv の起動役（Scripts\\pythonw.exe。uv が作った venv ではコンソールのプログラム）ではなく、
  本体の Python（sys._base_executable）の隣の pythonw.exe を先に選ぶ。
- 選んだ Python が窓のアプリ（PE の subsystem 2）でなければ登録しない（起動のたびにコンソールウィンドウが出る）。
- uv run --with などが作る使い捨ての環境（uv のキャッシュの下）や一時フォルダーの Python は登録しない（消えた後は
  Organizer からの移動が動かなくなる）。
- 画面の「連携を登録」と --register-integration の両方で同じ判定。EXE で動いているときは今のまま。

本物の Windows の登録（レジストリ）は書き換えない（winreg を差し替える）。窓も出さない。
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BRIDGE_SOURCE = ROOT / "src" / "navigator_bridge" / "navigator-bridge-for-fh6.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bridge = load_module("navigator_bridge_temporary_python_test", BRIDGE_SOURCE)

LOCAL = r"C:\Users\someone\AppData\Local"
TEMP = LOCAL + r"\Temp"
FAKE_ENV = {"LOCALAPPDATA": LOCAL, "TEMP": TEMP, "TMP": TEMP}
UV_TEMP_PYTHON = LOCAL + r"\uv\cache\builds-v0\.tmpRaD4OS\Scripts\pythonw.exe"
LASTING_PYTHON = r"C:\Users\someone\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\pythonw.exe"

TEMPORARY_PYTHONS = {
    # uv run --no-project --with ... が作る使い捨ての環境
    UV_TEMP_PYTHON: "uv-cache",
    # uv run --with の環境の写し（キャッシュの中は uv cache clean で消える）
    LOCAL + r"\uv\cache\archive-v0\abc123\Scripts\pythonw.exe": "uv-cache",
    # 一時フォルダーの下
    TEMP + r"\some-env\Scripts\pythonw.exe": "temp",
    # pip の build isolation の環境（一時フォルダーの外に置かれていても名前で分かる）
    r"D:\build\pip-build-env-x1y2\overlay\Scripts\python.exe": "pip-build-env",
    # UV_CACHE_DIR を変えていても、…\uv\cache\… の形なら分かる
    r"D:\tools\uv\cache\builds-v0\.tmpABC\Scripts\pythonw.exe": "uv-cache",
}

LASTING_PYTHONS = (
    r"E:\Source\Python\fh6-livery-organizer\.venv\Scripts\pythonw.exe",
    # uv が入れた Python 本体と uv tool の環境はキャッシュの外
    LASTING_PYTHON,
    r"C:\Users\someone\AppData\Roaming\uv\tools\something\Scripts\pythonw.exe",
    r"C:\Program Files\Python312\pythonw.exe",
    # 名前が似ているだけの場所
    LOCAL + r"\uvcache\Scripts\pythonw.exe",
    LOCAL + r"\Templates\Scripts\pythonw.exe",
)


def fake_env(extra: dict | None = None):
    env = {key: value for key, value in os.environ.items() if key not in {"UV_CACHE_DIR", "LOCALAPPDATA", "TEMP", "TMP"}}
    env.update(FAKE_ENV)
    env.update(extra or {})
    return mock.patch.dict(os.environ, env, clear=True)


def fake_registry():
    """書き込みを記録するだけの winreg（本物の登録には触らない）。"""
    registry = mock.MagicMock(name="winreg")
    registry.QueryValueEx.return_value = ("", 1)
    registry.OpenKey.side_effect = FileNotFoundError
    return registry


@contextlib.contextmanager
def registering_with(python: str, subsystem: int | None = 2, packaged: bool = False):
    """登録する Python・その subsystem・EXE かどうかを決め、差し替えた winreg を返す。"""
    registry = fake_registry()
    with fake_env(), mock.patch.object(bridge.tempfile, "gettempdir", return_value=TEMP), \
            mock.patch.object(bridge, "IS_WINDOWS", True), \
            mock.patch.object(bridge, "winreg", registry), \
            mock.patch.object(bridge, "protocol_handler_python", return_value=Path(python)), \
            mock.patch.object(bridge, "windows_pe_subsystem", return_value=subsystem), \
            mock.patch.object(bridge, "running_as_packaged_executable", return_value=packaged), \
            mock.patch.object(bridge, "packaged_executable_path",
                              return_value=Path(r"D:\Apps\Navigator-Bridge-for-FH6.exe")):
        yield registry


def written_commands(registry) -> list:
    # SetValueEx(key, 名前, 0, 種類, 値)
    return [call.args[4] for call in registry.SetValueEx.call_args_list if call.args[1] is None
            and "--uri" in str(call.args[4])]


def write_fake_pe(path: Path, subsystem: int, pe32_plus: bool = True) -> None:
    """subsystem だけを持つ最小の PE の見出し（中身は動かない。読み取りの確認用）。"""
    pe_offset = 0x80
    data = bytearray(pe_offset + 24 + 240)
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, pe_offset)
    data[pe_offset:pe_offset + 4] = b"PE\0\0"
    struct.pack_into("<H", data, pe_offset + 24, 0x20B if pe32_plus else 0x10B)
    struct.pack_into("<H", data, pe_offset + 24 + 68, subsystem)
    path.write_bytes(bytes(data))


class TemporaryPythonLocationTests(unittest.TestCase):
    def test_temporary_locations(self) -> None:
        with fake_env(), mock.patch.object(bridge.tempfile, "gettempdir", return_value=TEMP):
            for path, kind in TEMPORARY_PYTHONS.items():
                with self.subTest(path=path):
                    self.assertEqual(bridge.temporary_python_location(Path(path)), kind)

    def test_lasting_locations(self) -> None:
        with fake_env(), mock.patch.object(bridge.tempfile, "gettempdir", return_value=TEMP):
            for path in LASTING_PYTHONS:
                with self.subTest(path=path):
                    self.assertEqual(bridge.temporary_python_location(Path(path)), "")

    def test_uv_cache_dir_environment_variable(self) -> None:
        with fake_env({"UV_CACHE_DIR": r"D:\caches\astral"}), \
                mock.patch.object(bridge.tempfile, "gettempdir", return_value=TEMP):
            path = Path(r"D:\caches\astral\builds-v0\.tmpXYZ\Scripts\pythonw.exe")
            self.assertEqual(bridge.temporary_python_location(path), "uv-cache")

    def test_case_insensitive(self) -> None:
        with fake_env(), mock.patch.object(bridge.tempfile, "gettempdir", return_value=TEMP):
            path = Path(LOCAL.upper() + r"\UV\CACHE\BUILDS-V0\.TMPA\Scripts\pythonw.exe")
            self.assertEqual(bridge.temporary_python_location(path), "uv-cache")


class PeSubsystemTests(unittest.TestCase):
    def test_reads_subsystem(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            for subsystem in (2, 3):
                for pe32_plus in (True, False):
                    path = Path(folder) / f"p{subsystem}{int(pe32_plus)}.exe"
                    write_fake_pe(path, subsystem, pe32_plus)
                    with self.subTest(subsystem=subsystem, pe32_plus=pe32_plus):
                        self.assertEqual(bridge.windows_pe_subsystem(path), subsystem)

    def test_unreadable_is_none(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            text = Path(folder) / "not-pe.exe"
            text.write_bytes(b"hello")
            self.assertIsNone(bridge.windows_pe_subsystem(text))
            self.assertIsNone(bridge.windows_pe_subsystem(Path(folder) / "missing.exe"))

    def test_current_python_reads_as_pe(self) -> None:
        # 今の Python（読むだけ）は、コンソール（3）か窓のアプリ（2）として読める
        self.assertIn(bridge.windows_pe_subsystem(Path(sys.executable)), (2, 3))


class PythonChoiceTests(unittest.TestCase):
    def test_prefers_base_pythonw_over_venv_launcher(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "base"
            venv = Path(folder) / "venv" / "Scripts"
            base.mkdir()
            venv.mkdir(parents=True)
            write_fake_pe(base / "python.exe", 3)
            write_fake_pe(base / "pythonw.exe", 2)
            write_fake_pe(venv / "python.exe", 3)
            write_fake_pe(venv / "pythonw.exe", 3)  # uv の venv の起動役はコンソール
            with mock.patch.object(bridge.sys, "_base_executable", str(base / "python.exe"), create=True), \
                    mock.patch.object(bridge.sys, "executable", str(venv / "python.exe")):
                chosen = bridge.protocol_handler_python()
            self.assertEqual(os.path.normcase(str(chosen)), os.path.normcase(str(base / "pythonw.exe")))

    def test_windowed_venv_pythonw_is_used_when_base_has_none(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "base"
            venv = Path(folder) / "venv" / "Scripts"
            base.mkdir()
            venv.mkdir(parents=True)
            write_fake_pe(base / "python.exe", 3)
            write_fake_pe(venv / "python.exe", 3)
            write_fake_pe(venv / "pythonw.exe", 2)  # 標準の venv の起動役（venvwlauncher）は窓のアプリ
            with mock.patch.object(bridge.sys, "_base_executable", str(base / "python.exe"), create=True), \
                    mock.patch.object(bridge.sys, "executable", str(venv / "python.exe")):
                chosen = bridge.protocol_handler_python()
            self.assertEqual(os.path.normcase(str(chosen)), os.path.normcase(str(venv / "pythonw.exe")))

    def test_console_only_returns_existing_console_python(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "base"
            base.mkdir()
            write_fake_pe(base / "python.exe", 3)
            with mock.patch.object(bridge.sys, "_base_executable", str(base / "python.exe"), create=True), \
                    mock.patch.object(bridge.sys, "executable", str(base / "python.exe")):
                chosen = bridge.protocol_handler_python()
            self.assertEqual(chosen.name.casefold(), "python.exe")
            self.assertEqual(bridge.windows_pe_subsystem(chosen), 3)


class RegisterProtocolTests(unittest.TestCase):
    def test_temporary_python_is_refused_without_writing(self) -> None:
        with registering_with(UV_TEMP_PYTHON) as registry:
            with self.assertRaises(bridge.TemporaryPythonError) as caught:
                bridge.register_protocol()
        registry.CreateKey.assert_not_called()
        registry.SetValueEx.assert_not_called()
        self.assertIn(UV_TEMP_PYTHON, str(caught.exception))
        self.assertIn(".venv", str(caught.exception))

    def test_console_python_is_refused_without_writing(self) -> None:
        with registering_with(LASTING_PYTHON, subsystem=3) as registry:
            with self.assertRaises(bridge.ConsolePythonError) as caught:
                bridge.register_protocol()
        registry.CreateKey.assert_not_called()
        registry.SetValueEx.assert_not_called()
        self.assertIn(LASTING_PYTHON, str(caught.exception))

    def test_lasting_windowed_python_is_registered(self) -> None:
        with registering_with(LASTING_PYTHON) as registry:
            bridge.register_protocol()
        commands = written_commands(registry)
        self.assertEqual(len(commands), 1, commands)
        self.assertTrue(commands[0].startswith(f'"{LASTING_PYTHON}" '), commands)

    def test_packaged_executable_is_not_checked(self) -> None:
        # EXE では EXE の場所を登録する（Python の場所・subsystem は調べない。今のまま）
        with registering_with(UV_TEMP_PYTHON, subsystem=3, packaged=True) as registry:
            bridge.register_protocol()
        commands = written_commands(registry)
        self.assertEqual(commands, ['"D:\\Apps\\Navigator-Bridge-for-FH6.exe" --uri "%1"'])

    def test_cli_reports_reason_on_one_line(self) -> None:
        output = io.StringIO()
        with registering_with(UV_TEMP_PYTHON) as registry, mock.patch.object(bridge.sys, "stdout", output):
            code = bridge.run_integration_command(False)
        self.assertEqual(code, 1)
        registry.SetValueEx.assert_not_called()
        lines = [line for line in output.getvalue().splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("error: "))
        self.assertIn(UV_TEMP_PYTHON, lines[0])

    def test_gui_button_shows_reason(self) -> None:
        app = mock.MagicMock()
        with registering_with(UV_TEMP_PYTHON) as registry, \
                mock.patch.object(bridge, "show_app_error") as show_error, \
                mock.patch.object(bridge, "show_app_info") as show_info:
            bridge.NavigatorApp.register_organizer_integration(app)
        registry.SetValueEx.assert_not_called()
        show_info.assert_not_called()
        show_error.assert_called_once()
        self.assertIn(UV_TEMP_PYTHON, show_error.call_args.args[1])


class MessageTests(unittest.TestCase):
    def english(self, python: str, subsystem: int, error):
        previous = bridge.BRIDGE_LANGUAGE
        try:
            bridge.set_bridge_language("en")
            with registering_with(python, subsystem=subsystem):
                with self.assertRaises(error) as caught:
                    bridge.ensure_protocol_handler_is_lasting()
        finally:
            bridge.set_bridge_language(previous)
        return str(caught.exception)

    def test_english_temporary(self) -> None:
        text = self.english(UV_TEMP_PYTHON, 2, bridge.TemporaryPythonError)
        self.assertIn("temporary location", text)
        self.assertIn(UV_TEMP_PYTHON, text)
        self.assertNotRegex(text, r"[\u3040-\u30ff]")

    def test_english_console(self) -> None:
        text = self.english(LASTING_PYTHON, 3, bridge.ConsolePythonError)
        self.assertIn("console window", text)
        self.assertNotRegex(text, r"[\u3040-\u30ff]")


if __name__ == "__main__":
    unittest.main()
