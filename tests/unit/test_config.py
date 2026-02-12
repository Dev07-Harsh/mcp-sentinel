"""Tests for configuration models and loader."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mcpsentinel.config.loader import load_config
from mcpsentinel.config.models import ExecutionConfig, ReportingConfig, ServerConfig
from mcpsentinel.errors import ConfigError
from mcpsentinel.models.enums import TestMode, Transport


class TestServerConfig:
    def test_default_values(self) -> None:
        config = ServerConfig(command="python", args=["server.py"])
        assert config.transport == Transport.STDIO
        assert config.startup_timeout == 30
        assert config.url is None
        assert config.env is None


class TestExecutionConfig:
    def test_default_values(self) -> None:
        config = ExecutionConfig()
        assert config.concurrency == 1
        assert config.rate_limit_ms == 0

    def test_concurrency_zero_raises(self) -> None:
        with pytest.raises(ValidationError, match="concurrency must be >= 1"):
            ExecutionConfig(concurrency=0)

    def test_concurrency_negative_raises(self) -> None:
        with pytest.raises(ValidationError, match="concurrency must be >= 1"):
            ExecutionConfig(concurrency=-1)

    def test_rate_limit_negative_raises(self) -> None:
        with pytest.raises(ValidationError, match="rate_limit_ms must be >= 0"):
            ExecutionConfig(rate_limit_ms=-1)

    def test_valid_concurrency(self) -> None:
        config = ExecutionConfig(concurrency=4, rate_limit_ms=100)
        assert config.concurrency == 4
        assert config.rate_limit_ms == 100


class TestReportingConfig:
    def test_valid_formats(self) -> None:
        config = ReportingConfig(formats=["terminal", "json"])
        assert config.formats == ["terminal", "json"]

    def test_invalid_format_raises(self) -> None:
        with pytest.raises(ValidationError, match="Unknown format"):
            ReportingConfig(formats=["terminal", "xlsx"])


class TestLoadConfig:
    def test_basic_config_from_cli(self) -> None:
        config = load_config(server_command="python server.py")

        assert config.server.command == "python"
        assert config.server.args == ["server.py"]
        assert config.server.transport == Transport.STDIO
        assert TestMode.SCHEMA in config.modes
        assert TestMode.FUZZ in config.modes

    def test_custom_modes(self) -> None:
        config = load_config(
            server_command="python server.py",
            modes=[TestMode.SCHEMA],
        )

        assert config.schema_mode.enabled is True
        assert config.fuzz_mode.enabled is False

    def test_empty_command_raises(self) -> None:
        with pytest.raises(ConfigError, match="cannot be empty"):
            load_config(server_command="")

    def test_invalid_transport_raises(self) -> None:
        with pytest.raises(ConfigError, match="Unknown transport"):
            load_config(server_command="python server.py", transport="grpc")

    def test_fuzz_seed_passthrough(self) -> None:
        config = load_config(server_command="python server.py", fuzz_seed=42)

        assert config.fuzz_mode.seed == 42

    def test_timeout_passthrough(self) -> None:
        config = load_config(server_command="python server.py", timeout=60)

        assert config.execution.timeout_per_tool == 60

    def test_verbose_and_quiet(self) -> None:
        config = load_config(server_command="python server.py", verbose=True, quiet=False)

        assert config.reporting.verbose is True
        assert config.reporting.quiet is False

    def test_nonexistent_config_file_raises(self, tmp_path) -> None:
        with pytest.raises(ConfigError, match="Config file not found"):
            load_config(
                server_command="python server.py",
                config_path=tmp_path / "nonexistent.toml",
            )

    def test_concurrency_passthrough(self) -> None:
        config = load_config(server_command="python server.py", concurrency=4)
        assert config.execution.concurrency == 4

    def test_rate_limit_passthrough(self) -> None:
        config = load_config(server_command="python server.py", rate_limit_ms=200)
        assert config.execution.rate_limit_ms == 200

    def test_sse_transport_config(self) -> None:
        config = load_config(
            server_command="http://localhost:8080/sse",
            transport="sse",
        )
        assert config.server.transport == Transport.SSE
        assert config.server.url == "http://localhost:8080/sse"

    def test_streamable_http_transport(self) -> None:
        config = load_config(
            server_command="http://localhost:8080/mcp",
            transport="streamable-http",
        )
        assert config.server.transport == Transport.STREAMABLE_HTTP
