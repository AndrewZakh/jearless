from pathlib import Path

import pytest

from jearless import gitwrap, registry
from jearless import take as take_mod
from jearless.errors import JearlessError

REGISTRY = """\
tasks:
  tooling:
    - id: 1
      summary: add a task to the registry
    - id: 2
      summary: Claim a task with a single push
"""


@pytest.fixture
def work(origin_and_clone):
    """A bare origin with a clone carrying a pushed registry on main."""
    bare, clone = origin_and_clone
    (clone / "tasks.yml").write_text(REGISTRY, encoding="utf-8")
    gitwrap.run(["add", "tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    return bare, clone


def test_take_creates_and_pushes_branch(work):
    _, clone = work
    branch = take_mod.take(clone, "tooling", 2)
    assert branch == "feature/tooling/2-claim-a-task-with-a-single-push"
    assert branch in gitwrap.remote_heads(clone)
    # zero commits: the branch points exactly at the main tip
    assert gitwrap.out(["rev-parse", branch], clone) == gitwrap.out(
        ["rev-parse", "origin/main"], clone
    )
    assert gitwrap.out(["symbolic-ref", "--short", "HEAD"], clone) == branch


def test_take_unknown_task(work):
    _, clone = work
    with pytest.raises(JearlessError, match="no task"):
        take_mod.take(clone, "tooling", 99)


def test_race_second_take_gets_taken(work, tmp_path):
    """Phase 1 DoD: two takes against one remote — the second one gets 'taken'."""
    bare, clone = work
    take_mod.take(clone, "tooling", 1)
    rival = tmp_path / "rival"
    gitwrap.run(["clone", "--quiet", str(bare), str(rival)], tmp_path)
    with pytest.raises(JearlessError, match="already taken"):
        take_mod.take(rival, "tooling", 1)
    # no leftover local branch in the rival clone
    local = gitwrap.out(["branch", "--format", "%(refname:short)"], rival)
    assert "feature/tooling/1-add-a-task-to-the-registry" not in local.splitlines()


def test_take_requires_a_remote(empty_repo: Path):
    (empty_repo / "tasks.yml").write_text(REGISTRY, encoding="utf-8")
    with pytest.raises(JearlessError, match="remote"):
        take_mod.take(empty_repo, "tooling", 1)


# --- typed take (task tooling/19) ---


def test_take_typed_fix_branch(work):
    _, clone = work
    branch = take_mod.take(clone, "tooling", 1, kind="fix")
    assert branch == "fix/tooling/1-add-a-task-to-the-registry"
    assert branch in gitwrap.remote_heads(clone)  # the declared kind rides the push


def test_take_kind_blocked_across_types(work):
    """Occupancy ignores the kind: one task, one live branch — a fix cannot dodge it."""
    _, clone = work
    take_mod.take(clone, "tooling", 1, kind="fix")
    with pytest.raises(JearlessError, match="already taken"):
        take_mod.take(clone, "tooling", 1)  # the default feature kind


def test_take_rejects_unknown_kind(work):
    _, clone = work
    with pytest.raises(JearlessError, match="kind must be one of"):
        take_mod.take(clone, "tooling", 1, kind="hotfix")  # the auto-hotfix, refused


# --- re-take of a DONE task (task tooling/26) ---


def _merge_done(clone):
    branch = "feature/tooling/1-add-a-task-to-the-registry"
    gitwrap.run(["checkout", "-q", "-b", branch], clone)
    (clone / "done.txt").write_text("done", encoding="utf-8")
    gitwrap.run(["add", "done.txt"], clone)
    gitwrap.run(["commit", "-q", "-m", "task work"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", branch], clone)
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(["merge", "--no-ff", "-q", "-m", f"Merge branch '{branch}'", branch], clone)
    gitwrap.run(["push", "-q", "origin", "main"], clone)
    # the charter lifecycle: merged branches are deleted (forge auto-delete does it too)
    gitwrap.run(["push", "-q", "origin", "--delete", branch], clone)
    gitwrap.run(["branch", "-q", "-D", branch], clone)


def test_take_done_task_refused_without_fix_kind(work):
    """Task tooling/26: a done task re-taken is rework — the kind stays declared."""
    _, clone = work
    _merge_done(clone)
    with pytest.raises(JearlessError, match="re-take requires --type fix"):
        take_mod.take(clone, "tooling", 1)  # the default kind on a done task


def test_take_done_task_with_fix_kind_proceeds(work):
    _, clone = work
    _merge_done(clone)
    branch = take_mod.take(clone, "tooling", 1, kind="fix")
    assert branch == "fix/tooling/1-add-a-task-to-the-registry"
    assert branch in gitwrap.remote_heads(clone)  # the re-take is declared on origin


def test_take_warns_on_undone_dependency(work, capsys):
    """task tooling/37: the blocked-warning — a warning on stderr, never a refusal."""
    _, clone = work
    reg_path = clone / "tasks.yml"
    text = reg_path.read_text(encoding="utf-8")
    text = text.replace(
        "    - id: 2\n      summary: Claim a task with a single push\n",
        "    - id: 2\n      summary: Claim a task with a single push\n"
        "      depends_on: 1\n",
    )
    reg_path.write_text(text, encoding="utf-8")
    gitwrap.run(["add", "tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "dependency"], clone)
    gitwrap.run(["push", "-q", "origin", "main"], clone)
    branch = take_mod.take(clone, "tooling", 2)  # tooling/1 is NOT done — warn, proceed
    assert branch == "feature/tooling/2-claim-a-task-with-a-single-push"
    err = capsys.readouterr().err
    assert "blocked by tooling/1 (available)" in err


def test_take_renders_the_configured_work_pattern(work):
    """task tooling/90: the branch name renders from the configured
    convention, and the join reads the SAME pattern — the taken branch is
    in_progress for the state view, not an orphan."""
    from jearless import config as config_mod
    from jearless import state as state_mod

    _, clone = work
    (clone / ".jearless.toml").write_text(
        '[branch]\nwork_pattern = "{project}-{num}-{kind}"\n', encoding="utf-8"
    )
    branch = take_mod.take(clone, "tooling", 2, kind="fix")
    assert branch == "tooling-2-fix"
    assert branch in gitwrap.remote_heads(clone)

    gitwrap.run(["fetch", "-q", "origin"], clone)
    view = state_mod.compute(clone, config_mod.load(clone), registry.load(clone), "origin")
    taken = next(tv for tv in view.tasks if tv.task.id == 2)
    assert taken.state == "in_progress"  # the custom name IS the claim
    assert taken.branch == branch


def test_take_custom_pattern_with_slug_slot(work):
    _, clone = work
    # {kind} stays required: the branch prefix is the declared kind (the
    # charter's one-carrier rule) — sections and rework-rate read it
    (clone / ".jearless.toml").write_text(
        '[branch]\nwork_pattern = "tasks/{kind}/{project}/{num}-{slug}"\n', encoding="utf-8"
    )
    branch = take_mod.take(clone, "tooling", 2)
    assert branch == "tasks/feature/tooling/2-claim-a-task-with-a-single-push"
    assert branch in gitwrap.remote_heads(clone)


def _worked_ride_scenario(work, monkeypatch, kind):
    """The common flow of the tooling/88 tests: register a planning task
    (the ride), merge its ride PR by hand, then take the card with the
    given kind. Returns the clone after the take."""
    import conftest as conftest_helpers
    from jearless import add as add_mod
    from jearless import config as config_mod
    from jearless import forge as forge_module
    from jearless import state as state_mod

    _bare, clone = work
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(clone, "planning", "sprint 3 planning", points=3, yes=True) == 1
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(
        ["merge", "-q", "--no-ff", "registry/planning/1", "-m", "Merge branch 'registry/planning/1'"],
        clone,
    )
    gitwrap.run(["push", "-q", "origin", "main"], clone)

    # before the take: registration is not delivery (task tooling/77)
    view = state_mod.compute(clone, config_mod.load(clone), registry.load(clone), "origin")
    taken = next(tv for tv in view.tasks if tv.task.project == "planning")
    assert taken.state == "available"

    take_mod.take(clone, "planning", 1, kind=kind)
    return clone


def test_worked_ride_closes_a_planning_card(work, monkeypatch):
    """task tooling/88: a card taken with kind=planning declares the carve
    as its work — the registry ride's merge is the delivery, and the view
    reads done without any invented close-merge."""
    from jearless import config as config_mod
    from jearless import state as state_mod

    clone = _worked_ride_scenario(work, monkeypatch, kind="planning")
    view = state_mod.compute(clone, config_mod.load(clone), registry.load(clone), "origin")
    taken = next(tv for tv in view.tasks if tv.task.project == "planning")
    assert taken.state == "done"


def test_chore_take_keeps_the_ride_bookkeeping(work, monkeypatch):
    """task tooling/77 stands for everyone else: a chore take means the work
    is ahead — the merged ride stays silent and the card is in_progress."""
    from jearless import config as config_mod
    from jearless import state as state_mod

    clone = _worked_ride_scenario(work, monkeypatch, kind="chore")
    view = state_mod.compute(clone, config_mod.load(clone), registry.load(clone), "origin")
    taken = next(tv for tv in view.tasks if tv.task.project == "planning")
    assert taken.state == "in_progress"
    assert taken.branch == "chore/planning/1-sprint-3-planning"


def test_changelog_lands_a_worked_ride(work, monkeypatch):
    """task tooling/88: the worked ride attributes under its own kind's
    section; before the take the same ride is silent bookkeeping
    (tooling/77) — the declaration flips the meaning, nothing else."""
    import conftest as conftest_helpers
    from jearless import add as add_mod
    from jearless import changelog as changelog_mod
    from jearless import config as config_mod
    from jearless import forge as forge_module

    _bare, clone = work
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(clone, "planning", "sprint 3 planning", points=3, yes=True) == 1
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(
        ["merge", "-q", "--no-ff", "registry/planning/1", "-m", "Merge branch 'registry/planning/1'"],
        clone,
    )
    gitwrap.run(["push", "-q", "origin", "main"], clone)
    cfg = config_mod.load(clone)
    reg = registry.load(clone)
    sections, _s, _r = changelog_mod._entries_from_history(clone, cfg, reg, ["origin/main"], None)
    assert "planning" not in sections  # a plain registration: silent
    take_mod.take(clone, "planning", 1, kind="planning")
    sections, _s, _r = changelog_mod._entries_from_history(clone, cfg, reg, ["origin/main"], None)
    assert any(k == ("planning", 1) for k, _line in sections.get("planning", []))


def test_log_shows_the_registry_ride(work, monkeypatch, capsys):
    """task tooling/88: the journal sees the ride branch — live or merged —
    for the card whose work it carried."""
    from jearless import log as log_mod

    clone = _worked_ride_scenario(work, monkeypatch, kind="planning")
    assert log_mod.run(clone, "planning", 1) == 0
    out = capsys.readouterr().out
    assert "registry/planning/1" in out
