"""Tests for the implicit 'run' subcommand dispatch logic."""

from __future__ import annotations

import pytest

from mcpsentinel.cli.app import _is_default_invocation


class TestIsDefaultInvocation:
    """Tests for _is_default_invocation — decides whether to inject 'run'."""

    def test_server_command_string(self) -> None:
        assert _is_default_invocation(["python my_server.py"]) is True

    def test_server_command_with_options(self) -> None:
        assert _is_default_invocation(["python server.py", "-m", "schema"]) is True

    def test_url_server(self) -> None:
        assert _is_default_invocation(["http://localhost:8080/sse"]) is True

    def test_docker_command(self) -> None:
        assert _is_default_invocation(["docker exec -i my-container python server.py"]) is True

    def test_npx_command(self) -> None:
        assert _is_default_invocation(["npx my-mcp-server"]) is True

    def test_run_subcommand_passes_through(self) -> None:
        assert _is_default_invocation(["run", "python server.py"]) is False

    def test_discover_subcommand_passes_through(self) -> None:
        assert _is_default_invocation(["discover", "python server.py"]) is False

    def test_init_subcommand_passes_through(self) -> None:
        assert _is_default_invocation(["init"]) is False

    def test_help_flag(self) -> None:
        assert _is_default_invocation(["--help"]) is False

    def test_short_help_flag(self) -> None:
        assert _is_default_invocation(["-h"]) is False

    def test_version_flag(self) -> None:
        assert _is_default_invocation(["--version"]) is False

    def test_short_version_flag(self) -> None:
        assert _is_default_invocation(["-V"]) is False

    def test_empty_args(self) -> None:
        assert _is_default_invocation([]) is False

    @pytest.mark.parametrize(
        "args",
        [
            ["python my_server.py", "--format", "html"],
            ["python my_server.py", "-v", "--fuzz-seed", "42"],
            ["python my_server.py", "-t", "sse"],
            ["http://localhost:3000/mcp", "-m", "fuzz"],
        ],
    )
    def test_server_commands_with_various_flags(self, args: list[str]) -> None:
        assert _is_default_invocation(args) is True
