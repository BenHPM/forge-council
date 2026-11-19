"""CLI UX regressions: timeout defaults and non-TTY progress."""

from __future__ import annotations

from forge_council import cli
from forge_council.config import get_defaults


def test_default_model_timeout_covers_slow_provider(monkeypatch):
    """The default must clear the observed ~100s provider latency."""
    monkeypatch.setattr("forge_council.config.load_config", lambda: {})
    assert get_defaults()["timeout_seconds"] == 180


def test_config_can_override_model_timeout(monkeypatch):
    monkeypatch.setattr(
        "forge_council.config.load_config",
        lambda: {"timeout_seconds": 240},
    )
    assert get_defaults()["timeout_seconds"] == 240


def test_plain_progress_prints_to_stderr(capsys):
    progress = cli.PlainProgress()
    progress("round_start", "Round 1/2")
    progress("member_call", "SystemArchitect responding...")
    progress("round_complete", "Round 1 done")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Round 1/2" in captured.err
    assert "model call can take" in captured.err
    assert "Round 1 done in" in captured.err
