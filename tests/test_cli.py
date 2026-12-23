from pathlib import Path

import pytest

from jearless import __version__, cli, gitwrap

ALL_COMMANDS = [
    "add", "take", "sprint", "changelog", "doctor", "graph", "timeline", "retro", "archive",
    "release", "plan", "report",
]


def test_version():
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert __version__


def test_help_exits_zero():
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0


@pytest.mark.parametrize("command", ALL_COMMANDS)
def test_subcommand_help(command):
    with pytest.raises(SystemExit) as exc:
        cli.main([command, "--help"])
    assert exc.value.code == 0


def test_sprint_without_remote_fails_cleanly(empty_repo: Path, monkeypatch, capsys):
    """A clean single-line error, not a traceback (the charter for every empty state)."""
    monkeypatch.chdir(empty_repo)
    assert cli.main(["sprint"]) == 1
    assert "cannot fetch" in capsys.readouterr().err


def test_changelog_latest_and_notes_wiring(origin_and_clone, monkeypatch, capsys):
    """task tooling/108: the flags reach the command — `--latest` resolves the
    last release's range and `--notes` its form; `--latest` beside `--from`
    refuses loudly (the range is its own)."""
    _, clone = origin_and_clone
    (clone / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 1\n      summary: first task\n", encoding="utf-8"
    )
    gitwrap.run(["add", "."], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["checkout", "-q", "-b", "feature/p/1-first"], clone)
    (clone / "f.txt").write_text("done", encoding="utf-8")
    gitwrap.run(["add", "."], clone)
    gitwrap.run(["commit", "-q", "-m", "work"], clone)
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(
        ["merge", "--no-ff", "-q", "-m", "Merge branch 'feature/p/1-first'", "feature/p/1-first"],
        clone,
    )
    gitwrap.run(["tag", "v0.1.0"], clone)
    monkeypatch.chdir(clone)
    assert cli.main(["changelog", "--latest", "--notes"]) == 0
    assert capsys.readouterr().out.startswith("## Added\n- p-1: first task")
    assert cli.main(["changelog", "--latest", "--from", "v0.1.0"]) == 1
    assert "not together with --from/--to" in capsys.readouterr().err
