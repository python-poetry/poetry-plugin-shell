from __future__ import annotations

import shlex
import sys

from typing import TYPE_CHECKING

import pytest

from poetry_plugin_shell import shell as shell_module
from poetry_plugin_shell.shell import Shell


if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any

    from pytest_mock import MockerFixture


def _make_env(mocker: MockerFixture, tmp_path: Path) -> Any:
    env = mocker.MagicMock()
    env.path = tmp_path / "venv"
    (env.path / "bin").mkdir(parents=True)
    (env.path / "Scripts").mkdir()
    return env


@pytest.mark.parametrize(
    ("name", "path", "extra_args", "expected_args"),
    [
        ("bash", "/bin/bash", [], ["-i"]),
        ("bash", "/bin/bash", ["--norc"], ["-i", "--norc"]),
        ("zsh", "/bin/zsh", ["-d"], ["-i", "-d"]),
        ("fish", "/usr/bin/fish", ["--no-config"], None),
        ("nu", "/usr/bin/nu", ["--no-config-file"], None),
        ("xonsh", "/usr/bin/xonsh", ["--no-rc"], ["-i", "--no-rc"]),
    ],
)
def test_activate_forwards_extra_args_on_posix(
    mocker: MockerFixture,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    name: str,
    path: str,
    extra_args: list[str],
    expected_args: list[str] | None,
) -> None:
    monkeypatch.setattr(shell_module, "WINDOWS", False)
    monkeypatch.setattr(sys, "platform", "linux")
    env = _make_env(mocker, tmp_path)
    activate_path = (
        env.path
        / "bin"
        / f"activate{'.fish' if name == 'fish' else '.nu' if name == 'nu' else ''}"
    )
    quoted = shlex.quote(str(activate_path))

    if name == "fish":
        expected_args = [
            "-i",
            "--init-command",
            f"source {quoted}",
            *extra_args,
        ]
    elif name == "nu":
        expected_args = [
            "-e",
            f"overlay use {quoted}",
            *extra_args,
        ]

    spawn = mocker.patch("pexpect.spawn", create=True)
    child = spawn.return_value
    child.exitstatus = 0
    fake_signal = mocker.Mock()
    fake_signal.SIGWINCH = 28
    monkeypatch.setattr(shell_module, "signal", fake_signal)

    with pytest.raises(SystemExit):
        Shell(name, path).activate(env, extra_args)

    assert spawn.call_args.args[0] == path
    assert spawn.call_args.args[1] == expected_args


def test_activate_forwards_extra_args_to_powershell(
    mocker: MockerFixture,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(shell_module, "WINDOWS", True)
    monkeypatch.setattr(sys, "platform", "win32")
    env = _make_env(mocker, tmp_path)
    run = mocker.patch("poetry_plugin_shell.shell.subprocess.run")
    run.return_value.returncode = 0

    assert Shell("pwsh", "pwsh.exe").activate(env, ["-NoProfile", "-NoLogo"]) == 0
    run.assert_called_once_with(
        [
            "pwsh.exe",
            "-NoProfile",
            "-NoLogo",
            "-NoExit",
            "-File",
            str(env.path / "Scripts" / "activate.ps1"),
        ]
    )


def test_activate_forwards_extra_args_to_cmd(
    mocker: MockerFixture,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(shell_module, "WINDOWS", True)
    monkeypatch.setattr(sys, "platform", "win32")
    env = _make_env(mocker, tmp_path)
    run = mocker.patch("poetry_plugin_shell.shell.subprocess.run")
    run.return_value.returncode = 0

    assert Shell("cmd", "cmd.exe").activate(env, ["/Q"]) == 0
    run.assert_called_once_with(
        [
            "cmd.exe",
            "/Q",
            "/K",
            str(env.path / "Scripts" / "activate.bat"),
        ]
    )


def test_activate_forwards_extra_args_to_other_windows_shell(
    mocker: MockerFixture,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(shell_module, "WINDOWS", True)
    monkeypatch.setattr(sys, "platform", "win32")
    env = _make_env(mocker, tmp_path)
    env.execute.return_value = 0

    assert Shell("bash", "bash.exe").activate(env, ["--login"]) == 0
    env.execute.assert_called_once_with("bash.exe", "--login")
