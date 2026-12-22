"""The canonical three-source join (README): available / in_progress / done.

The README risk list demands exactly one implementation of this join —
this module is it. Everything else derives from here.

REOPEN is derived too (task tooling/26): a live branch forked AFTER the
task's done-merge (merge-base date > merge committer date) means rework is
under way — in_progress wins over done. Nothing is stored; the fork date
comes from git.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from jearless import config, gitwrap, registry
from jearless.gitwrap import GitError

AVAILABLE = "available"
IN_PROGRESS = "in_progress"
DONE = "done"
REJECTED = "rejected"  # task tooling/38 — the fourth derived state

# Both merge message forms (README): local merges and forge "Create a merge commit".
# The owner segment carries no slashes; the branch name after it may (feature/p/1-x).
_MERGE_BRANCH_RE = re.compile(r"^Merge branch '([^']+)'")
_MERGE_PR_RE = re.compile(r"^Merge pull request #\d+ from [^/\s]+/(\S+)")
# Forgejo and Gitea "Create a merge commit" (task tooling/104, issue #120):
# the title in quotes, then the reference, then the head branch. Greedy on
# the title, so an apostrophe or a (#12)-like reference inside it does not
# cut the subject short; the head goes to match_branch like any other.
_MERGE_FORGE_PR_RE = re.compile(r"^Merge pull request '.*' \(#\d+\) from (\S+)(?: into \S+)?$")

# Task tooling/64: a commit declares its task with a Task: trailer — the squash
# bridge (the forge's squash kills the branch name) and the hardening against
# hand-edited merge subjects. Git's trailer rule: the message's LAST paragraph;
# the generator (`jear message`) ends the message with the trailer, so the
# declaration rides where the forge keeps it.
_TRAILER_RE = re.compile(r"^Task:\s*([a-z0-9_]+)/(\d+)\s*$")


def branch_from_merge_subject(
    subject: str, extra_patterns: list[re.Pattern] | None = None
) -> str | None:
    """The branch a merge commit delivered: the house shapes first (local
    merge, GitHub PR, Forgejo/Gitea PR), then [merge] extra_subject_patterns
    (custom merge-message templates — the config's regexes, each capturing
    the branch as its first group). None = off-taxonomy, the walk skips."""
    patterns = [_MERGE_BRANCH_RE, _MERGE_PR_RE, _MERGE_FORGE_PR_RE]
    if extra_patterns:
        patterns = patterns + list(extra_patterns)
    for rx in patterns:
        m = rx.match(subject)
        if m:
            return m.group(1)
    return None


def task_trailer(body: str) -> tuple[str, int] | None:
    """The Task: trailer of a commit message body — (project, id), or None.

    Git's semantics: trailers live in the message's last paragraph. A
    mid-body mention never attributes — a PR template's bold ``**Task:**``
    line and a note in prose are text, not a declaration. Only the final
    block declares.
    """
    if not body:
        return None
    block = body.rstrip().rsplit("\n\n", 1)[-1]
    for line in block.splitlines():
        m = _TRAILER_RE.match(line.strip())
        if m:
            return (m.group(1), int(m.group(2)))
    return None


def worked_rides(cwd: Path, cfg: config.Config, refs: list[str]) -> set[tuple[str, int]]:
    """The keys whose live work branch declares kind ``planning`` (task
    tooling/88): the human said the work IS the registration — a planning
    card's deliverable is the carve, and it ships through the registry
    ride. For such keys a merged registry ride is a first-arrival delivery,
    not the bookkeeping tooling/77 keeps silent for everyone else. The
    remote is guessed from the refs (``origin/main`` -> ``origin``) and the
    scan is best effort: unreachable remotes yield nothing — the view
    degrades to today's tooling/77 silence, never lies the other way."""
    remotes: list[str] = ["origin"]
    for ref in refs:
        if "/" in ref:
            remotes.insert(0, ref.split("/", 1)[0])
    out: set[tuple[str, int]] = set()
    for remote in dict.fromkeys(remotes):
        try:
            names = gitwrap.remote_heads(cwd, remote)
        except gitwrap.GitError:
            continue  # a tag, not a remote — or unreachable: best effort
        for name in names:
            m = cfg.match_branch(name)
            if m and m.group("type") == "planning":
                out.add((m.group("project"), int(m.group("num"))))
        return out
    return out


@dataclass(frozen=True)
class TaskView:
    task: registry.Task
    state: str
    branch: str | None = None


@dataclass(frozen=True)
class SprintView:
    tasks: list[TaskView]
    # Task branches whose (project, number) key has no registry entry.
    unknown_branches: list[str]


def compute(
    cwd: Path, cfg: config.Config, reg: registry.Registry, remote: str = "origin"
) -> SprintView:
    # ALL live branches per key: a retaken (reopened) task has two — the stale
    # pre-merge one and the declared fix one (task tooling/26)
    live: dict[tuple[str, int], list[str]] = {}
    unknown: list[str] = []
    registry_keys = {(t.project, t.id) for t in reg.all()}
    for name in gitwrap.remote_heads(cwd, remote):
        m = cfg.match_branch(name)
        if not m:
            continue  # off-taxonomy branches are not jearless business (README open question)
        if m.group("type") == "registry":
            # a bookkeeping ride claims nothing (task tooling/77): a
            # registered task reads available until a work branch takes it —
            # the ride branch is the registration's transport, not a start
            continue
        key = (m.group("project"), int(m.group("num")))
        if key not in registry_keys:
            unknown.append(name)
            continue
        live.setdefault(key, []).append(name)

    done: dict[tuple[str, int], set[str]] = {}  # key -> shas of done-merges, all refs
    # trunk + every family branch (task tooling/67)
    refs_to_walk = cfg.integration_refs(cwd, remote)
    known = {(t.project, t.id) for t in reg.all()}
    # the worked rides (task tooling/88): the keys whose work branch declared
    # planning — for them the registration ride IS the delivery
    worked = worked_rides(cwd, cfg, refs_to_walk)
    for ref in refs_to_walk:
        try:
            merges = gitwrap.lines(["log", ref, "--merges", "--format=%H%x1f%s"], cwd)
        except GitError:
            continue  # the integration branch may not exist yet
        for line in merges:  # newest first
            sha, subject = line.split("\x1f", 1)
            branch = branch_from_merge_subject(subject, cfg.merge_extra_patterns)
            if not branch:
                continue
            m = cfg.match_branch(branch)
            if m and m.group("type") == "registry":
                key = (m.group("project"), int(m.group("num")))
                if key not in worked:
                    continue  # a registration is not a delivery (task tooling/77)
                # task tooling/88: a worked ride — the carve was the work
            if m:
                done.setdefault((m.group("project"), int(m.group("num"))), set()).add(sha)

    # the trailer walk (task tooling/74, the hostile review's P0): commits on
    # the delivery refs' first-parent chains declaring their task — the squash
    # bridge reaches the BOARD, not just the changelog and doctor, and a merge
    # whose subject the reviewer edited away still closes its task via the
    # body. first-parent, merges included; a ghost trailer (no such task)
    # declares nothing; the merge walk above stays the legacy path. REJECTED
    # still wins in the view below — the declaration is about delivery, not
    # about the human's latest word.
    for ref in refs_to_walk:
        try:
            out = gitwrap.out(
                ["log", "--first-parent", ref, "--format=tformat:%H%x1f%B%x00"],
                cwd,
            )
        except GitError:
            continue
        for record in out.split("\x00"):
            record = record.strip("\n")
            if not record.strip():
                continue
            sha, body = record.split("\x1f", 1)
            tkey = task_trailer(body)
            if tkey and tkey in known:
                done.setdefault(tkey, set()).add(sha)

    # the sibling tips that matter for reopen (task tooling/67): non-trunk
    # delivery refs whose tip carries UNPROMOTED work — a retake forked from
    # the newest sprint carries that tip whole, while the done merge may rest
    # on an older unpromoted sibling, outside the fork base. A sibling whose
    # tip is the trunk's own history (promoted, or an empty newborn at the
    # trunk's tip) is trunk-equivalent: carrying it means "forked from the
    # trunk's past", the pre-merge leftover the stale rule protects.
    trunk_ref = f"{remote}/{cfg.trunk_ref}"
    sibling_tips = [
        r for r in refs_to_walk
        if r != trunk_ref and not gitwrap.is_ancestor(r, trunk_ref, cwd)
    ]

    def _reopened(branch_name: str, done_shas: set[str]) -> bool:
        """Derived reopen (task tooling/26) by SHA, not clocks: the live branch
        forked at-or-after ANY done-merge of the task (a done sha is an ancestor
        of — or equal to — the branch's fork point) means rework is under way,
        in_progress wins over done. A stale pre-merge branch (forked before
        every done-merge) stays done. No same-second traps: shas, not dates.

        The fork point is taken against every ref the merges were read from
        (task tooling/61): in GitFlow mode a merge may sit on the integration
        branch alone, before any promotion — measured only against the trunk
        it would be invisible and a live retake would stay done.

        Task tooling/67 adds the sibling case: a retake forked from the newest
        sprint carries that sprint's tip while the done merge rests on an
        older unpromoted sibling — outside the fork base's history, invisible
        to the fork-point rule. A branch carrying a sibling sprint's tip whole
        reopens too. The trunk's tip is deliberately not a sibling: a branch
        forked from the trunk's past is the pre-merge leftover the stale rule
        protects, and no SHA can tell it from a retake."""
        rbranch = f"{remote}/{branch_name}"
        for ref in refs_to_walk:
            try:
                base = gitwrap.out(["merge-base", ref, rbranch], cwd)
            except GitError:
                continue  # no common history with this ref — try the next
            if any(gitwrap.is_ancestor(done_sha, base, cwd) for done_sha in done_shas):
                return True
        for ref in sibling_tips:
            if gitwrap.is_ancestor(ref, rbranch, cwd):
                return True
        return False

    ref = f"{remote}/{cfg.trunk_ref}"
    views: list[TaskView] = []
    for task in reg.all():
        key = (task.project, task.id)
        branches = live.get(key, [])
        if task.rejected:
            # REJECTED wins over everything (tooling/38): the human's latest
            # declaration about the future, not a rewrite of the past — the
            # merge, if any, stays in history
            tv = TaskView(task, REJECTED)
        elif key in done:
            # done overrides stale branches — but a branch forked at-or-after
            # the done-merge reopens the task (rework under way, tooling/26).
            # A planning-kind branch never reopens (task tooling/88): it
            # exists only to claim the card, and its fork point IS the ride
            # merge — the delivery it declares by construction.
            reopened = next(
                (
                    b
                    for b in branches
                    if not (
                        (pm := cfg.match_branch(b))
                        and pm.group("type") == "planning"
                    )
                    and _reopened(b, done[key])
                ),
                None,
            )
            tv = TaskView(task, IN_PROGRESS, reopened) if reopened else TaskView(task, DONE)
        elif branches:
            tv = TaskView(task, IN_PROGRESS, branches[0])
        else:
            tv = TaskView(task, AVAILABLE)
        if task.archived and tv.state != IN_PROGRESS:
            # archived history is off the working set — only a live retake
            # (rework in progress) brings an archived task back (task tooling/40)
            continue
        views.append(tv)
    return SprintView(views, sorted(unknown))
