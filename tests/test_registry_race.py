"""The registry-edit race (task tooling/21, re-cut for the burst transport —
task tooling/63): a burst of adds rides one branch, and the push race still
arbitrates when two riders collide on the same branch name.

With the reuse rule a sequential burst has no conflict at all: the second
`add` joins the open registry branch and allocates the next free id. The
truly concurrent case — two riders, same branch name, different commits —
is simulated by hand here, and the server arbitrates exactly as before: the
second push is rejected, the stale duplicate is dropped, the registry keeps
every delivered task and no id is reused.
"""

from pathlib import Path

import pytest

import conftest as conftest_helpers
from jearless import add as add_mod
from jearless import forge as forge_module
from jearless import gitwrap, registry
from jearless.errors import JearlessError
from jearless.gitwrap import GitError

REGISTRY = "tasks:\n  p:\n    - id: 1\n      summary: seed task\n"


@pytest.fixture
def two_clones(tmp_path):
    bare = tmp_path / "origin.git"
    bare.mkdir()
    gitwrap.run(["init", "--quiet", "--bare", "-b", "main"], bare)
    alpha = tmp_path / "alpha"
    alpha.mkdir()
    gitwrap.run(["init", "-q", "-b", "main"], alpha)
    gitwrap.run(["config", "user.email", "test@example.com"], alpha)
    gitwrap.run(["config", "user.name", "Test"], alpha)
    gitwrap.run(["remote", "add", "origin", str(bare)], alpha)
    (alpha / "tasks.yml").write_text(REGISTRY, encoding="utf-8")
    gitwrap.run(["add", "tasks.yml"], alpha)
    gitwrap.run(["commit", "-q", "-m", "registry"], alpha)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], alpha)
    beta = tmp_path / "beta"
    gitwrap.run(["clone", "--quiet", str(bare), str(beta)], tmp_path)
    gitwrap.run(["config", "user.email", "test@example.com"], beta)
    gitwrap.run(["config", "user.name", "Test"], beta)
    return alpha, beta


def test_registry_race_conflict_and_resolution(two_clones, monkeypatch, capsys):
    # this test IS about the ride — restore the real one (the autouse fixture
    # stands it in everywhere else)
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)

    alpha, beta = two_clones

    # alpha takes the lead: id 2 allocated, the ride lands it on registry/p/2
    assert add_mod.add(alpha, "p", "task from alpha") == 2
    assert "registry/p/2" in gitwrap.out(["ls-remote", "--heads", "origin"], alpha)

    # beta, without pulling, builds its own registry/p/2 from its stale main —
    # a concurrent rider with the same branch name and a different commit
    gitwrap.run(["checkout", "-q", "-b", "registry/p/2", "main"], beta)
    (beta / "tasks.yml").write_text(
        REGISTRY + "    - id: 2\n      summary: task from beta\n", encoding="utf-8"
    )
    gitwrap.run(["add", "tasks.yml"], beta)
    gitwrap.run(["commit", "-q", "-m", "task from beta"], beta)
    with pytest.raises(GitError, match=r"rejected|fetch first"):
        gitwrap.run(["push", "origin", "registry/p/2"], beta)  # the race arbitrates HERE

    # the resolution: alpha's PR merges first (the forge); beta drops the
    # stale duplicate, pulls the merged registry, re-adds — no id reuse
    gitwrap.run(["checkout", "-q", "main"], alpha)
    gitwrap.run(
        ["merge", "--no-ff", "-q", "-m", "Merge pull request #1: registry/p/2", "registry/p/2"],
        alpha,
    )
    gitwrap.run(["push", "-q", "origin", "main"], alpha)
    gitwrap.run(["push", "-q", "origin", "--delete", "registry/p/2"], alpha)  # the forge auto-delete
    gitwrap.run(["checkout", "-q", "main"], beta)
    gitwrap.run(["pull", "--no-rebase", "-q", "origin", "main"], beta)
    gitwrap.run(["branch", "-q", "-D", "registry/p/2"], beta)

    assert add_mod.add(beta, "p", "task from beta, re-added") == 3  # a fresh burst: id 3

    # beta's PR merges (the forge): main gains the re-added task
    gitwrap.run(["fetch", "-q", "origin"], beta)
    gitwrap.run(["checkout", "-q", "main"], beta)
    gitwrap.run(
        ["merge", "--no-ff", "-q", "-m", "Merge pull request #2: registry/p/3 (re-added)",
         "origin/registry/p/3"],
        beta,
    )
    gitwrap.run(["push", "-q", "origin", "main"], beta)

    # alpha pulls the resolution: three tasks, ids unique, nothing lost
    gitwrap.run(["pull", "--no-rebase", "-q", "origin", "main"], alpha)
    reg = registry.load_all(alpha)
    assert reg.count() == 3
    assert sorted(t.id for t in reg.all()) == [1, 2, 3]
    summaries = {t.summary for t in reg.all()}
    assert {"seed task", "task from alpha", "task from beta, re-added"} == summaries


def test_sequential_burst_joins_the_open_branch(two_clones, monkeypatch, capsys):
    """The reuse rule (task tooling/63): a sequential burst rides the open
    registry branch — one pull request carries both adds, no conflict, and
    the ids allocate against the ride branch too."""
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)

    alpha, _beta = two_clones
    assert add_mod.add(alpha, "p", "first of the burst") == 2
    assert add_mod.add(alpha, "p", "second of the burst") == 3

    heads = gitwrap.out(["ls-remote", "--heads", "origin"], alpha)
    assert "registry/p/2" in heads and "registry/p/3" not in heads  # ONE branch for the burst
    branch_file = gitwrap.out(["show", "origin/registry/p/2:tasks.yml"], alpha)
    assert "first of the burst" in branch_file and "second of the burst" in branch_file
    # the ride returned to main and the trunk never saw the burst directly
    assert gitwrap.lines(["log", "origin/main", "--merges", "--format=%s"], alpha) == []


def test_three_add_burst_allocates_from_the_content(two_clones, monkeypatch, capsys):
    """Task tooling/78: the ride branch's NAME freezes at the burst's first
    add, its content grows with every add. The parseable name (tooling/69)
    made the branch match the work-branch pattern, and the name-based read
    buried the content-read — the third add allocated the taken id again.
    A registry-type branch is read by content, never by name."""
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)

    alpha, _beta = two_clones
    assert add_mod.add(alpha, "p", "first of the burst") == 2
    assert add_mod.add(alpha, "p", "second of the burst") == 3
    assert add_mod.add(alpha, "p", "third of the burst") == 4  # the name says 2; the content says 3

    branch_file = gitwrap.out(["show", "origin/registry/p/2:tasks.yml"], alpha)
    assert "third of the burst" in branch_file
    ids = [line.strip() for line in branch_file.splitlines() if line.strip().startswith("- id:")]
    assert len(ids) == len(set(ids))  # no duplicates


# --- bookkeeping rides claim nothing (task tooling/77) -------------------------


def _states(clone):
    from jearless import config as config_mod
    from jearless import state as state_mod

    cfg = config_mod.load(clone)
    view = state_mod.compute(clone, cfg, registry.load(clone))
    return {tv.task.id: tv.state for tv in view.tasks}


def _register_never_taken(alpha, monkeypatch):
    """A task added through the ride and merged as a registration — the work
    never happened: no take, no work branch, no delivery."""
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    add_mod.add(alpha, "p", "registered, never taken")
    gitwrap.run(["fetch", "-q", "origin"], alpha)
    gitwrap.run(["checkout", "-q", "-B", "registry/p/2", "origin/registry/p/2"], alpha)
    gitwrap.run(["checkout", "-q", "main"], alpha)
    gitwrap.run(
        ["merge", "--no-ff", "-q", "-m", "Merge branch 'registry/p/2'", "origin/registry/p/2"],
        alpha,
    )
    gitwrap.run(["push", "-q", "origin", "main"], alpha)
    gitwrap.run(["fetch", "-q", "origin"], alpha)


def test_merged_registration_credits_nothing(two_clones, monkeypatch):
    """The registration merge names the task — and credits nothing anywhere:
    no done, no bar, no report merge, no event merged."""
    import contextlib
    import io

    from jearless import changelog as changelog_mod
    from jearless import config as config_mod
    from jearless import events as events_mod
    from jearless import report as report_mod
    from jearless import timeline as timeline_mod

    alpha, _beta = two_clones
    _register_never_taken(alpha, monkeypatch)

    assert _states(alpha) == {1: "available", 2: "available"}

    cfg = config_mod.load(alpha)
    refs = cfg.integration_refs(alpha, "origin")
    bars = timeline_mod.merge_bars(alpha, cfg, registry.load(alpha), refs)
    assert bars == []

    first_sha, _fb, _returns, total, _fix = report_mod._task_merges(alpha, cfg, None, refs)
    assert first_sha == {} and total == 0

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        changelog_mod.run(alpha)
    out = buf.getvalue()
    assert "p-2" not in out
    assert "off-taxonomy" not in out  # sanctioned bookkeeping: not a hole either

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        events_mod.run(alpha)
    stream = buf.getvalue()
    assert "task.created:p/2" in stream
    assert "task.merged:p/2" not in stream


def test_a_work_merge_after_a_registration_still_credits(two_clones, monkeypatch):
    """The exclusion is scoped to bookkeeping kinds: the real delivery — a
    work branch merged after the registration — credits exactly as before."""
    alpha, _beta = two_clones
    _register_never_taken(alpha, monkeypatch)
    branch = alpha_git_take(alpha)
    _work_and_merge(alpha, branch)
    assert _states(alpha) == {1: "available", 2: "done"}


def alpha_git_take(alpha):
    from jearless import take as take_mod

    return take_mod.take(alpha, "p", 2)


def _work_and_merge(alpha, branch):
    (alpha / "work.txt").write_text("done\n", encoding="utf-8")
    gitwrap.run(["add", "work.txt"], alpha)
    gitwrap.run(["commit", "-q", "-m", "the real work"], alpha)
    gitwrap.run(["push", "-q", "-u", "origin", branch], alpha)
    gitwrap.run(["checkout", "-q", "main"], alpha)
    gitwrap.run(["merge", "--no-ff", "-q", "-m", f"Merge branch '{branch}'", branch], alpha)
    gitwrap.run(["push", "-q", "origin", "main"], alpha)
    gitwrap.run(["fetch", "-q", "origin"], alpha)


def test_race_loser_gets_honest_directions(two_clones, monkeypatch, capsys):
    """Task tooling/75: the loser knows the race was lost, WHO took the id,
    and that nothing was written — no duplicate staged on the trunk."""
    alpha, beta = two_clones
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(alpha, "p", "task from alpha") == 2

    real_run = gitwrap.run

    def sneaky_alpha_push(args, cwd, env=None):
        result = real_run(args, cwd, env)
        # alpha lands the SAME id on the branch while beta is mid-ride — the
        # timing race the push arbitrates, made deterministic. (The tooling/97
        # fetch closed the stale-view race: beta's allocation sees the branch
        # content and takes id 3; the collision moved into the commit-to-push
        # window, where the arbitration always lived.)
        if args and args[0] == "commit" and Path(cwd) == Path(beta):
            gitwrap.run(["checkout", "-q", "registry/p/2"], alpha)
            body = (alpha / "tasks.yml").read_text(encoding="utf-8")
            (alpha / "tasks.yml").write_text(
                body + "    - id: 3\n      summary: task from alpha\n", encoding="utf-8"
            )
            gitwrap.run(["add", "tasks.yml"], alpha)
            real_run(["commit", "-q", "-m", "alpha sneaks in"], alpha)
            real_run(["push", "-q", "origin", "registry/p/2"], alpha)
            gitwrap.run(["checkout", "-q", "main"], alpha)
        return result

    monkeypatch.setattr(gitwrap, "run", sneaky_alpha_push)
    # beta works from a view where the branch carries only id 2 — and loses
    # id 3 in the commit-to-push window
    assert add_mod.add(beta, "p", "task from beta") == 3
    out = capsys.readouterr().out
    assert "the race for p/3 was lost" in out
    assert "the push was rejected" in out  # forge names the arbitration
    assert "task from alpha" in out  # the winner's summary, named
    assert "re-run" in out
    assert gitwrap.out(["status", "--porcelain"], beta) == ""  # nothing staged on the trunk


def test_push_failure_claims_nothing(two_clones, monkeypatch, capsys):
    """A failed push (network, auth) is not a lost race: the message says
    nothing was claimed, and the id-free edit stays staged — manual territory."""
    alpha, _beta = two_clones
    real_run = gitwrap.run

    def no_push(args, cwd, env=None):
        if args and args[0] == "push":
            raise gitwrap.GitError("git push: ssh: Could not resolve hostname")
        return real_run(args, cwd, env)

    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    monkeypatch.setattr(gitwrap, "run", no_push)
    assert add_mod.add(alpha, "p", "lonely task") == 2
    out = capsys.readouterr().out
    assert "the ride failed before the remote answered" in out
    assert "nothing was claimed" in out
    assert "written and staged" in out  # the id was free — staging is honest
    assert "tasks.yml" in gitwrap.out(["status", "--porcelain"], alpha)


def test_failed_commit_writes_no_twin(two_clones, monkeypatch, capsys):
    """task tooling/84: a hook (or anything) failing the ride's COMMIT leaves
    the entry uncommitted in the worktree — the checkout back to the trunk
    used to CARRY it there and the direct-path fallback appended the twin
    (three devops twins on 2026-12-03/04, then this repo's own registration
    of tooling/84 itself). The ride undoes its write before leaving, and the
    fallback lands the entry exactly once."""
    alpha, _beta = two_clones
    real_run = gitwrap.run

    def failing_commit(args, cwd, env=None):
        if args and args[0] == "commit":
            raise GitError("git commit: hook refused (simulated)")
        return real_run(args, cwd, env)

    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    monkeypatch.setattr(gitwrap, "run", failing_commit)
    assert add_mod.add(alpha, "p", "twin bait") == 2
    out = capsys.readouterr().out
    assert "the ride failed before the remote answered" in out
    assert "written and staged" in out
    text = (alpha / "tasks.yml").read_text(encoding="utf-8")
    assert text.count("twin bait") == 1, "the entry was written twice"
    assert "registry/p/2" not in gitwrap.out(["ls-remote", "--heads", "origin"], alpha)


def test_twin_guard_when_even_the_undo_fails(two_clones, monkeypatch, capsys):
    """task tooling/84's net: if the ride's undo fails too, the carried-over
    entry still sits in the trunk's worktree — the fallback's apply_entry
    must recognize it and skip instead of appending the twin."""
    alpha, _beta = two_clones
    real_run = gitwrap.run

    def failing_commit_and_restore(args, cwd, env=None):
        if args and args[0] == "commit":
            raise GitError("git commit: hook refused (simulated)")
        if args and args[0] == "checkout" and "--" in args:  # the ride's undo
            raise GitError("git checkout: index locked (simulated)")
        return real_run(args, cwd, env)

    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    monkeypatch.setattr(gitwrap, "run", failing_commit_and_restore)
    assert add_mod.add(alpha, "p", "twin bait") == 2
    captured = capsys.readouterr()
    assert "the ride failed before the remote answered" in captured.out
    assert "already sits" in captured.err  # the net spoke
    assert "written and staged" in captured.out
    text = (alpha / "tasks.yml").read_text(encoding="utf-8")
    assert text.count("twin bait") == 1, "the entry was written twice"


def test_stale_local_ride_branch_resets_when_empty(two_clones, monkeypatch, capsys):
    """issue #85 / tooling/93: a crashed run leaves a local registry branch
    whose remote counterpart is gone. Empty, it resets — the push is the
    claim, the name is free again, and the add lands the entry."""
    alpha, _beta = two_clones
    gitwrap.run(["branch", "registry/p/2"], alpha)  # the empty leftover
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(alpha, "p", "sprint 3 planning") == 2
    captured = capsys.readouterr()
    assert "resetting the stale local ride branch" in captured.out
    assert "task p/2 added" in captured.out  # the receipt, after the write
    # the entry lives on the ride branch; the trunk stays clean until the PR
    # merges (the insertion contract's moment 3)
    branch_text = gitwrap.out(["show", "origin/registry/p/2:tasks.yml"], alpha)
    assert branch_text.count("sprint 3 planning") == 1
    assert "sprint 3 planning" not in (alpha / "tasks.yml").read_text(encoding="utf-8")
    assert "registry/p/2" in gitwrap.out(["ls-remote", "--heads", "origin"], alpha)
    assert gitwrap.out(["branch", "--show-current"], alpha) == "main"


def test_stale_local_ride_branch_with_commits_refuses_loudly(two_clones, monkeypatch, capsys):
    """issue #85 / tooling/93: the stale branch carries unpushed entries —
    the ride refuses loudly, the success line stays silent (it used to print
    before the ride even started), nothing is written anywhere, and a human
    decides the branch's fate."""
    alpha, _beta = two_clones
    gitwrap.run(["checkout", "-q", "-b", "registry/p/2"], alpha)
    (alpha / "tasks.yml").write_text(
        "tasks:\n  p:\n    - id: 1\n      summary: seed task\n"
        "    - id: 2\n      summary: lost draft\n",
        encoding="utf-8",
    )
    gitwrap.run(["add", "tasks.yml"], alpha)
    gitwrap.run(["commit", "-q", "-m", "a crashed run's entry"], alpha)
    gitwrap.run(["checkout", "-q", "main"], alpha)
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    with pytest.raises(JearlessError, match="unpushed"):
        add_mod.add(alpha, "p", "sprint 3 planning")
    captured = capsys.readouterr()
    assert "task p/2 added" not in captured.out, "the success line lied"
    assert "sprint 3 planning" not in (alpha / "tasks.yml").read_text(encoding="utf-8")
    assert gitwrap.out(["branch", "--show-current"], alpha) == "main"


def test_merged_registry_branch_is_closed_history(two_clones, monkeypatch, capsys):
    """issue #93 / tooling/96: a registry branch left on the remote after its
    MR merged is closed history — the burst must not ride it. Riding it used
    to land the new entry on a stale snapshot (without everything the trunk
    gained since) that never reached the trunk, while the receipt claimed an
    open pull request. A fresh ride starts instead."""
    alpha, _beta = two_clones
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(alpha, "p", "second") == 2
    gitwrap.run(["checkout", "-q", "main"], alpha)
    gitwrap.run(
        ["merge", "-q", "--no-ff", "registry/p/2", "-m", "Merge branch 'registry/p/2'"], alpha
    )
    gitwrap.run(["push", "-q", "origin", "main"], alpha)
    # the trunk moves on: a hand-made entry lands while the branch sits stale
    text = (alpha / "tasks.yml").read_text(encoding="utf-8")
    (alpha / "tasks.yml").write_text(text + "  docs:\n    - id: 1\n      summary: later\n", encoding="utf-8")
    gitwrap.run(["add", "tasks.yml"], alpha)
    gitwrap.run(["commit", "-q", "-m", "tasks.yml: docs/1"], alpha)
    gitwrap.run(["push", "-q", "origin", "main"], alpha)

    assert add_mod.add(alpha, "p", "third") == 3
    captured = capsys.readouterr()
    assert "closed history, skipped" in captured.out
    fresh = gitwrap.out(["show", "origin/registry/p/3:tasks.yml"], alpha)
    assert "third" in fresh and "later" in fresh, "the fresh ride must carry the trunk"
    assert "third" not in gitwrap.out(["show", "origin/registry/p/2:tasks.yml"], alpha)
    assert gitwrap.out(["branch", "--show-current"], alpha) == "main"


def test_squash_merged_registry_branch_is_closed_history(two_clones, monkeypatch, capsys):
    """tooling/96: the squash case — the entries live on the trunk but the
    branch tip is not an ancestor of it (ancestry lies on squash). The
    content check (the tooling/78 rule) still recognizes closed history."""
    alpha, _beta = two_clones
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(alpha, "p", "second") == 2
    gitwrap.run(["checkout", "-q", "main"], alpha)
    gitwrap.run(["merge", "--squash", "registry/p/2"], alpha)
    gitwrap.run(["commit", "-q", "-m", "registry/p/2 (squash-merged)"], alpha)
    gitwrap.run(["push", "-q", "origin", "main"], alpha)
    assert "second" in (alpha / "tasks.yml").read_text(encoding="utf-8")

    assert add_mod.add(alpha, "p", "third") == 3
    captured = capsys.readouterr()
    assert "closed history, skipped" in captured.out
    fresh = gitwrap.out(["show", "origin/registry/p/3:tasks.yml"], alpha)
    assert "third" in fresh and "second" in fresh


def test_stale_local_trunk_skips_the_merged_branch(two_clones, monkeypatch, capsys):
    """issue #96 case 1 (the tooling/96 residual): the local trunk predates
    the ride's merge and the merged branch was left on the remote — the
    merge check judges against the REMOTE trunk (fetched), not the stale
    local one, so the branch is skipped and a fresh ride forks from the
    remote truth."""
    alpha, beta = two_clones
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(alpha, "p", "second") == 2
    gitwrap.run(["checkout", "-q", "main"], alpha)
    gitwrap.run(
        ["merge", "-q", "--no-ff", "registry/p/2", "-m", "Merge branch 'registry/p/2'"], alpha
    )
    gitwrap.run(["push", "-q", "origin", "main"], alpha)  # merged, branch NOT deleted
    # beta is stale by construction: it cloned before alpha's merge
    assert add_mod.add(beta, "p", "third") == 3
    captured = capsys.readouterr()
    assert "closed history, skipped" in captured.out
    assert "behind" in captured.err  # the loud warning names the gap
    fresh = gitwrap.out(["show", "origin/registry/p/3:tasks.yml"], beta)
    assert "third" in fresh and "later" not in fresh
    # the fresh ride forked from the remote trunk, not the stale local one
    gitwrap.run(["fetch", "-q", "origin"], beta)
    assert gitwrap.is_ancestor("origin/main", "origin/registry/p/3", beta)


def test_id_floor_reads_the_remote_trunk(two_clones, monkeypatch, capsys):
    """issue #96 case 3: the remote trunk already carries p/2 (merged, the
    ride branch auto-deleted) and the stale local registry does not — the
    allocator reads the remote trunk's registry and the id is NOT reused."""
    alpha, beta = two_clones
    monkeypatch.setattr(forge_module, "add_ride", conftest_helpers.real_add_ride)
    assert add_mod.add(alpha, "p", "second") == 2
    gitwrap.run(["checkout", "-q", "main"], alpha)
    gitwrap.run(
        ["merge", "-q", "--no-ff", "registry/p/2", "-m", "Merge branch 'registry/p/2'"], alpha
    )
    gitwrap.run(["push", "-q", "origin", "main"], alpha)
    gitwrap.run(["push", "-q", "origin", "--delete", "registry/p/2"], alpha)  # the forge auto-delete
    assert add_mod.add(beta, "p", "third") == 3
    fresh = gitwrap.out(["show", "origin/registry/p/3:tasks.yml"], beta)
    assert "third" in fresh
    assert "second" in fresh  # built on the remote trunk's snapshot, nothing lost
