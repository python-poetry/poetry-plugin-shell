from __future__ import annotations

import signal
import sys

from typing import TYPE_CHECKING

import pexpect
import pytest

from poetry_plugin_shell.shell import Shell


if TYPE_CHECKING:
    from pytest_mock import MockerFixture


@pytest.mark.parametrize(
    ("exitstatus", "signalstatus", "expected"),
    [(0, None, 0), (7, None, 7), (None, 15, 143)],
)
def test_posix_shell_exit_status(
    mocker: MockerFixture,
    exitstatus: int | None,
    signalstatus: int | None,
    expected: int,
) -> None:
    env = mocker.MagicMock()
    mocker.patch("poetry_plugin_shell.shell.WINDOWS", False)
    mocker.patch("poetry_plugin_shell.shell.sys.platform", "linux")
    mocker.patch("poetry_plugin_shell.shell.signal")
    child = mocker.patch(
        "poetry_plugin_shell.shell.pexpect.spawn", create=True
    ).return_value
    child.exitstatus = exitstatus
    child.signalstatus = signalstatus

    with pytest.raises(SystemExit) as exc:
        Shell("bash", "/bin/bash").activate(env)

    assert exc.value.code == expected


@pytest.mark.skipif(sys.platform == "win32", reason="Requires a POSIX pseudo-terminal")
def test_shell_terminated_by_signal(mocker: MockerFixture) -> None:
    child = pexpect.spawn("/bin/sh", ["-c", "kill -TERM $$"])
    mocker.patch("poetry_plugin_shell.shell.pexpect.spawn", return_value=child)
    mocker.patch("poetry_plugin_shell.shell.signal")
    mocker.patch.object(child, "sendline")
    mocker.patch.object(
        child, "interact", side_effect=lambda **kw: child.expect(pexpect.EOF, timeout=5)
    )

    with pytest.raises(SystemExit) as exc:
        Shell("sh", "/bin/sh").activate(mocker.MagicMock())

    assert exc.value.code == 128 + signal.SIGTERM
