from __future__ import annotations

import sys

from typing import TYPE_CHECKING

import pytest

from poetry_plugin_shell.shell import Shell


if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture


@pytest.mark.skipif(sys.platform != "win32", reason="COMSPEC is a Windows fallback")
@pytest.mark.parametrize(
    ("executable", "args", "script"),
    [
        ("CMD.EXE", ["/K"], "activate.bat"),
        ("PowerShell.exe", ["-NoExit", "-File"], "activate.ps1"),
        ("PwSh.exe", ["-NoExit", "-File"], "activate.ps1"),
    ],
)
def test_comspec_fallback(
    mocker: MockerFixture,
    monkeypatch: pytest.MonkeyPatch,
    executable: str,
    tmp_path: Path,
    args: list[str],
    script: str,
) -> None:
    path = rf"C:\Program Files\Shell\{executable}"
    monkeypatch.setenv("COMSPEC", path)
    monkeypatch.setattr(Shell, "_shell", None)
    mocker.patch("poetry_plugin_shell.shell.detect_shell", side_effect=RuntimeError)

    env = mocker.Mock(path=tmp_path)
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    run = mocker.patch("poetry_plugin_shell.shell.subprocess.run")

    Shell.get().activate(env)

    run.assert_called_once_with([path, *args, str(scripts / script)])


@pytest.mark.skipif(sys.platform == "win32", reason="SHELL is a POSIX fallback")
def test_shell_fallback_preserves_case(
    mocker: MockerFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SHELL", "/opt/MyShell")
    monkeypatch.setattr(Shell, "_shell", None)
    mocker.patch("poetry_plugin_shell.shell.detect_shell", side_effect=RuntimeError)

    assert Shell.get().name == "MyShell"
