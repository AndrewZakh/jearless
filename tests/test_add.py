import sys
from pathlib import Path

import pytest

from jearless import add as add_mod
from jearless import gitwrap, registry
from jearless.errors import JearlessError

REGISTRY_WITH_COMMENT = """\
# The eternal registry header comment — must survive the append.
tasks:
  tooling:
    - id: 1
      summary: first
"""


def test_append_preserves_comments_and_style(tmp_path: Path):
    (tmp_path / "tasks.yml").write_text(REGISTRY_WITH_COMMENT, encoding="utf-8")
    new_id = add_mod.add(tmp_path, "tooling", "second task", points=2)
    assert new_id == 2
    text = (tmp_path / "tasks.yml").read_text(encoding="utf-8")
    assert "The eternal registry header comment — must survive the append." in text
    assert "    - id: 2\n      summary: second task\n      story_points: 2\n" in text


def test_append_new_project_starts_from_one(tmp_path: Path):
    (tmp_path / "tasks.yml").write_text(
        "tasks:\n  tooling:\n    - id: 1\n      summary: a\n", encoding="utf-8"
    )
    # numbering is per subproject (README): door_design starts its own sequence
    assert add_mod.add(tmp_path, "door_design", "paint it black") == 1
    text = (tmp_path / "tasks.yml").read_text(encoding="utf-8")
    assert "  door_design:\n    - id: 1\n      summary: paint it black\n" in text


def test_registry_birth_from_template(tmp_path: Path):
    assert add_mod.add(tmp_path, "tooling", "the very first task") == 1
    home_reg = tmp_path / ".jearless" / "tasks.yml"
    assert home_reg.exists()  # newborn registries live in the .jearless home
    text = home_reg.read_text(encoding="utf-8")
    assert text.startswith("# The eternal jearless task registry")
    assert "tasks:" in text


def test_next_id_accounts_for_branches(origin_and_clone):
    _, clone = origin_and_clone
    # the registry on main knows id 2; a branch for id 12 already exists on origin
    (clone / "tasks.yml").write_text(
        "tasks:\n  tooling:\n    - id: 1\n      summary: a\n    - id: 2\n      summary: b\n",
        encoding="utf-8",
    )
    gitwrap.run(["add", "tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    gitwrap.run(["push", "-q", "origin", "main:refs/heads/feature/tooling/12-future-task"], clone)
    assert add_mod.add(clone, "tooling", "c") == 13


def test_offline_falls_back_to_registry(tmp_path: Path, capsys):
    (tmp_path / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 4\n      summary: a\n", encoding="utf-8"
    )
    # not even a git repo: origin is unreachable, the warning goes to stderr
    assert add_mod.add(tmp_path, "p", "b") == 5
    assert "registry and archives only" in capsys.readouterr().err


def test_invalid_project_rejected(tmp_path: Path):
    with pytest.raises(JearlessError, match="project names"):
        add_mod.add(tmp_path, "Bad-Name", "x")


# --- the duplicate guard (task tooling/10) ---

DUP_REGISTRY = "tasks:\n  p:\n    - id: 1\n      summary: add a task to the registry\n"


def test_duplicate_warning_and_decline(tmp_path: Path, monkeypatch, capsys):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *_: "")  # Enter = the safe default N
    with pytest.raises(JearlessError, match="declined"):
        add_mod.add(tmp_path, "p", "add a task to the registry")
    out = capsys.readouterr().out
    assert "warning: similar tasks exist" in out
    assert "p/1" in out and "100%" in out
    # the prompt itself belongs to the real input() — the mock replaces it
    # declined — the registry is untouched
    assert registry.load(tmp_path).count() == 1


def test_duplicate_confirmed_with_y(tmp_path: Path, monkeypatch, capsys):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *_: "y")
    assert add_mod.add(tmp_path, "p", "add a task to the registry") == 2
    captured = capsys.readouterr()
    assert "warning: similar tasks exist" in captured.out
    # task tooling/85: a confirmed add says so aloud, greppably
    assert "confirmed" in captured.err
    assert registry.load(tmp_path).count() == 2


def test_non_tty_declines_with_hint(tmp_path: Path, monkeypatch, capsys):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(JearlessError, match=r"NOT ADDED.*--yes"):
        add_mod.add(tmp_path, "p", "add a task to the registry")
    assert "warning: similar tasks exist" in capsys.readouterr().out
    assert registry.load(tmp_path).count() == 1


def test_decline_names_the_outcome_for_scripts(tmp_path: Path, monkeypatch, capsys):
    """task tooling/85: the declined add says NOT ADDED aloud — greppable
    even where a pipe eats the exit code (the 2026-12-04 report; the exit-0
    itself stayed unconfirmed)."""
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *_: "")  # Enter = the safe default N
    with pytest.raises(JearlessError, match="NOT ADDED"):
        add_mod.add(tmp_path, "p", "add a task to the registry")
    assert registry.load(tmp_path).count() == 1


def test_eof_at_the_prompt_declines_cleanly(tmp_path: Path, monkeypatch, capsys):
    """task tooling/85: Ctrl-D (or Ctrl-C) at the confirm prompt is a
    decline, not a raw traceback."""
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)

    def eof(*_):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    with pytest.raises(JearlessError, match="NOT ADDED"):
        add_mod.add(tmp_path, "p", "add a task to the registry")
    assert registry.load(tmp_path).count() == 1


def test_yes_flag_skips_the_guard(tmp_path: Path, capsys):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    assert add_mod.add(tmp_path, "p", "add a task to the registry", yes=True) == 2
    assert "warning" not in capsys.readouterr().out


def test_unrelated_summary_passes_silently(tmp_path: Path, capsys):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    assert add_mod.add(tmp_path, "p", "deploy the production cluster") == 2
    assert "warning" not in capsys.readouterr().out


# --- --depends (task tooling/12) ---


def test_add_with_depends_writes_the_link(tmp_path: Path):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    assert add_mod.add(tmp_path, "p", "linked task", depends=["1"]) == 2
    reg = registry.load(tmp_path)
    assert reg.tasks["p"][1].depends_on == (("p", 1),)
    assert "depends_on" in (tmp_path / "tasks.yml").read_text(encoding="utf-8")


def test_add_depends_cross_project(tmp_path: Path):
    (tmp_path / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 1\n      summary: a\n  door:\n    - id: 1\n      summary: b\n",
        encoding="utf-8",
    )
    add_mod.add(tmp_path, "p", "cross", depends=["door/1"])
    reg = registry.load(tmp_path)
    assert reg.tasks["p"][1].depends_on == (("door", 1),)


def test_add_depends_missing_target(tmp_path: Path):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    with pytest.raises(JearlessError, match="no such task"):
        add_mod.add(tmp_path, "p", "dangling", depends=["99"])
    assert registry.load(tmp_path).count() == 1  # untouched


def test_add_depends_self_rejected(tmp_path: Path):
    (tmp_path / "tasks.yml").write_text(DUP_REGISTRY, encoding="utf-8")
    with pytest.raises(JearlessError, match="cannot point at itself"):
        add_mod.add(tmp_path, "p", "ouroboros", depends=["2"])  # 2 is the next id


def test_add_id_counts_archives_in_both_homes(origin_and_clone, capsys):
    """task tooling/46: the allocator counts archives in BOTH homes — a root-only
    glob allocated ids that collided with archived tasks."""
    _, clone = origin_and_clone
    home = clone / ".jearless"
    home.mkdir()
    (home / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 2\n      summary: a live task\n", encoding="utf-8"
    )
    (home / "archive_v1.yml").write_text(
        "tasks:\n  p:\n    - id: 5\n      summary: an archived task\n", encoding="utf-8"
    )
    gitwrap.run(["add", ".jearless"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry + archive"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    add_mod.add(clone, "p", "a fresh task", None, yes=True)
    text = (home / "tasks.yml").read_text(encoding="utf-8")
    assert "- id: 6" in text  # union max 5 + 1; the root-only glob allocated 3


def test_same_burst_depends_sees_the_open_ride(origin_and_clone, monkeypatch):
    """task tooling/92: the carve add rides an OPEN registry branch — a
    --depends on it resolves BY CONTENT of that branch (hit live on
    2026-12-08 registering tooling/89-91: two 'no such task' refusals in
    one burst, because the validator read the trunk only)."""
    import conftest as conftest_helpers
    from jearless import forge as forge_module

    _bare, clone = origin_and_clone
    (clone / ".jearless").mkdir()
    (clone / ".jearless" / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 1\n      summary: seed\n", encoding="utf-8"
    )
    gitwrap.run(["add", ".jearless/tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)

    assert add_mod.add(clone, "p", "the umbrella", yes=True) == 2  # the open ride
    # the split depends on the umbrella: its id lives on the OPEN branch only
    assert add_mod.add(clone, "p", "the split", depends=["2"]) == 3
    branch_file = gitwrap.out(["show", "origin/registry/p/2:.jearless/tasks.yml"], clone)
    assert "the split" in branch_file
    assert "depends_on" in branch_file and "- 2" in branch_file  # the link to the umbrella


def test_same_burst_depends_still_refuses_unknown_ids(origin_and_clone, monkeypatch):
    """task tooling/92: reading open rides widens the known set, it does not
    open the door to phantom ids."""
    import conftest as conftest_helpers
    from jearless import forge as forge_module

    _bare, clone = origin_and_clone
    (clone / ".jearless").mkdir()
    (clone / ".jearless" / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 1\n      summary: seed\n", encoding="utf-8"
    )
    gitwrap.run(["add", ".jearless/tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(clone, "p", "the umbrella", yes=True) == 2
    with pytest.raises(JearlessError, match="open ride branch"):
        add_mod.add(clone, "p", "the split", depends=["99"])


def test_history_merged_id_is_not_reused(origin_and_clone):
    """issue #112: a task merged historically, then its registry entry was
    removed in a cleanup — the allocator's registry+archives+branches tiers
    forget it, and the reused id is BORN done (take refuses, the board lies).
    The id floor gains the merge-history tier: the same scan that powers
    done-detection feeds the allocator."""
    _bare, clone = origin_and_clone
    (clone / ".jearless").mkdir()
    (clone / ".jearless" / "tasks.yml").write_text(
        "tasks:\n  planning:\n    - id: 1\n      summary: s1\n"
        "    - id: 2\n      summary: s2\n    - id: 3\n      summary: s3\n",
        encoding="utf-8",
    )
    gitwrap.run(["add", ".jearless/tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    # planning/4 lives, merges — then the cleanup removes the entry
    gitwrap.run(["checkout", "-q", "-b", "feature/planning/4-the-plan"], clone)
    (clone / "plan.md").write_text("the plan", encoding="utf-8")
    gitwrap.run(["add", "plan.md"], clone)
    gitwrap.run(["commit", "-q", "-m", "planning/4: the plan"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "feature/planning/4-the-plan"], clone)
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(
        ["merge", "-q", "--no-ff", "feature/planning/4-the-plan",
         "-m", "Merge branch 'feature/planning/4-the-plan'"], clone)
    gitwrap.run(["push", "-q", "origin", "main"], clone)
    gitwrap.run(["push", "-q", "origin", "--delete", "feature/planning/4-the-plan"], clone)
    # the forge auto-delete + the registry cleanup: registry max 3, no branch
    # claims 4 — only the MERGE HISTORY remembers planning/4 ever existed
    assert add_mod.add(clone, "planning", "the next planning task") == 5


def test_add_receipt_names_the_next_step(origin_and_clone, monkeypatch, capsys):
    """task tooling/103: the moment-3 seam the owner tripped on (devops
    2026-12-11: add succeeded, take refused, the receipt never said why).
    The receipt names the next step explicitly: merge the ride first, then
    take — with the exact command."""
    import conftest as conftest_helpers
    from jearless import forge as forge_module

    _bare, clone = origin_and_clone
    (clone / ".jearless").mkdir()
    (clone / ".jearless" / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 1\n      summary: seed\n", encoding="utf-8"
    )
    gitwrap.run(["add", ".jearless/tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)

    assert add_mod.add(clone, "p", "the new task", yes=True) == 2
    out = capsys.readouterr().out
    assert "merge first, then `jear take p/2`" in out
