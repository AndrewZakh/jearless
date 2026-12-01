"""sprint: the board computed on demand — fetch --prune, then the canonical join.

Bare `jear sprint` is a PURE view: peeking never writes. `--write [PATH]`
materializes the board as a markdown dashboard (task tooling/13), ./sprint.md
by default, with three cases: a missing file is created whole with jear:sprint
markers inside; markers present — only the chunk between them is replaced and
human text around stays untouchable; markers absent — refuse with a paste-ready
snippet, a human file can never be overwritten. The chunk carries a
generated-at · git@sha stamp: staleness is visible (a sha mismatch says the
report is stale). Writes happen only on content change — a no-op refresh
leaves the tree clean. Committing the refresh is the human's move: nothing
automatic writes to main.

`--rag <plan>` adds the red-yellow-green view over the authored plan (task
tooling/18): red = blocked by an undone depends_on target, yellow = aging
(taken-never-started, or stalled past [rag] aging_days), green = alive —
all derived, never stored, rows in the plan's own order (the sprint priority).
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

from jearless import config, gitwrap, registry, state
from jearless import plan as plan_mod
from jearless.errors import JearlessError

# REJECTED last (tooling/38): terminal, past the working set
_SECTION_ORDER = (state.IN_PROGRESS, state.AVAILABLE, state.DONE, state.REJECTED)

_DATE = "%Y-%m-%dT%H:%M:%S"
_UTC = {"TZ": "UTC"}

# no default dashboard path: a bare --write prints, a path is the human's
# choice (task tooling/76) — "sprint.md" lives in the docs as the example name
CHUNK_BEGIN = "<!-- jear:sprint:begin -->"
CHUNK_END = "<!-- jear:sprint:end -->"

_SNIPPET = f"{CHUNK_BEGIN}\n{CHUNK_END}"


def _print_terminal(view: state.SprintView) -> None:
    for section in _SECTION_ORDER:
        group = [tv for tv in view.tasks if tv.state == section]
        print(f"{section} ({len(group)}):")
        for tv in sorted(group, key=lambda tv: (tv.task.project, tv.task.id)):
            line = f"  {tv.task.project}/{tv.task.id}  {tv.task.summary}"
            if tv.task.story_points is not None:
                line += f" ({tv.task.story_points} pt)"
            if tv.task.depends_on:
                line += "  after " + ", ".join(f"{p}/{n}" for p, n in tv.task.depends_on)
            if tv.branch:
                line += f"  [{tv.branch}]"
            if tv.task.rejected:
                line += f"  [rejected: {tv.task.rejected}]"
            print(line)
    if view.unknown_branches:
        print(f"branches without a registry task ({len(view.unknown_branches)}):")
        for name in view.unknown_branches:
            print(f"  {name}")


def _markdown_block(view: state.SprintView, cwd: Path) -> str:
    try:
        sha = gitwrap.out(["rev-parse", "HEAD"], cwd)[:7]
    except gitwrap.GitError:
        sha = "no-commits"
    lines = [
        (
            f"_generated {datetime.now().strftime('%Y-%m-%d %H:%M')} · git@{sha}"
            " — refresh: `jear sprint --write <path>`_"
        ),
        "",
    ]
    for section in _SECTION_ORDER:
        group = [tv for tv in view.tasks if tv.state == section]
        lines.append(f"### {section} ({len(group)})")
        for tv in sorted(group, key=lambda tv: (tv.task.project, tv.task.id)):
            item = f"- **{tv.task.project}/{tv.task.id}** — {tv.task.summary}"
            if tv.task.story_points is not None:
                item += f" ({tv.task.story_points} pt)"
            if tv.task.depends_on:
                item += " · after " + ", ".join(f"{p}/{n}" for p, n in tv.task.depends_on)
            if tv.branch:
                item += f" · `{tv.branch}`"
            if tv.task.rejected:
                item += f" — ⛔ rejected: {tv.task.rejected}"
            lines.append(item)
    if view.unknown_branches:
        lines.append(f"### branches without a registry task ({len(view.unknown_branches)})")
        lines.extend(f"- `{name}`" for name in view.unknown_branches)
    return "\n".join(lines)


def _refuse(path: Path) -> JearlessError:
    return JearlessError(
        f"{path.name}: no jear:sprint markers — a human file is never overwritten;"
        f" paste this snippet where the dashboard should live:\n{_SNIPPET}"
    )


def _write_dashboard(path: Path, block: str) -> str:
    """The three cases; returns a human-readable outcome."""
    if not path.exists():
        path.write_text(f"# Sprint\n\n{CHUNK_BEGIN}\n{block}\n{CHUNK_END}\n", encoding="utf-8")
        return (
            f"{path.name}: dashboard created — commit it to publish;"
            " the markers can be pasted into any md (e.g. README) to embed it"
        )
    text = path.read_text(encoding="utf-8")
    if text.count(CHUNK_BEGIN) != 1 or text.count(CHUNK_END) != 1:
        raise _refuse(path)
    begin = text.index(CHUNK_BEGIN)
    end = text.index(CHUNK_END)
    if end < begin:
        raise _refuse(path)
    old_block = text[begin + len(CHUNK_BEGIN) : end].strip("\n")
    # the stamp carries the minute — compare the board BODY, not the metadata:
    # a no-op refresh leaves the tree clean even across a minute boundary,
    # and the stamp then means "generated when the board last changed"
    old_body = "\n".join(old_block.splitlines()[2:])
    new_body = "\n".join(block.splitlines()[2:])
    if old_body == new_body:
        return f"{path.name}: up to date — the tree stays clean"
    new = text[: begin + len(CHUNK_BEGIN)] + "\n" + block + "\n" + text[end:]
    path.write_text(new, encoding="utf-8")
    return f"{path.name}: dashboard chunk refreshed — commit it to publish"


def _rag_rows(cwd: Path, cfg: config.Config, plan_path: Path, remote: str) -> list[str]:
    """The RAG join (task tooling/18): planned tasks in the plan's own order.

    Red = blocked by an undone depends_on target (the existing graph —
    no blocked_by field). Yellow = aging: taken-never-started past N days
    (aged from the branch point — pushes carry no date; the one derivable
    anchor), or started-but-stalled (last own commit older than N).
    Green = alive. Pending = not taken yet. Nothing is stored.
    """
    plan_obj = plan_mod.load_plan(plan_path, registry.load_all(cwd))
    view = state.compute(cwd, cfg, registry.load_all(cwd), remote)
    by_key = {(tv.task.project, tv.task.id): tv for tv in view.tasks}
    done = {key for key, tv in by_key.items() if tv.state == state.DONE}
    # naive UTC: the git dates it is compared against render via TZ=UTC
    now = datetime.now(UTC).replace(tzinfo=None)

    rows: list[str] = []
    for entry in plan_obj.entries:
        key = entry.task
        spec = f"{key[0]}/{key[1]}"
        tv = by_key.get(key)
        label = f"{spec}  {tv.task.summary}" if tv else f"{spec}  (archived)"
        if tv is None or tv.state == state.DONE:
            rows.append(f"  DONE    {label}")
            continue
        blocked = next((d for d in tv.task.depends_on if d not in done), None)
        if blocked:
            rows.append(f"  RED     {label}  — blocked by {blocked[0]}/{blocked[1]} (not done)")
            continue
        if tv.state == state.AVAILABLE:
            rows.append(f"  PENDING {label}  — not taken")
            continue
        branch = tv.branch
        own = gitwrap.lines(
            ["rev-list", branch, "--not", *cfg.integration_refs(cwd, remote)], cwd
        )
        if not own:
            anchor = gitwrap.out(
                ["log", "-1", "--format=%cd", "--date=format-local:%Y-%m-%d", branch],
                cwd,
                env=_UTC,
            )
            age = (now - datetime.fromisoformat(anchor)).days
            if age > cfg.rag_aging_days:
                rows.append(
                    f"  YELLOW  {label}  — taken, never started (aged from the branch point"
                    f" {anchor}; pushes carry no date)"
                )
            else:
                rows.append(f"  TAKEN   {label}  — taken, not started")
            continue
        last = gitwrap.out(
            ["log", "-1", "--format=%cd", f"--date=format-local:{_DATE}", branch], cwd, env=_UTC
        )
        age = (now - datetime.fromisoformat(last)).days
        if age > cfg.rag_aging_days:
            rows.append(
                f"  YELLOW  {label}  — stalled, last own commit {last} ({age} days ago)"
            )
        else:
            rows.append(f"  GREEN   {label}  — alive, last own commit {last} ({age} days ago)")
    return rows


def run(cwd: Path, write: str | None = None, rag: str | None = None, remote: str = "origin") -> int:
    try:
        gitwrap.run(["fetch", "--quiet", "--prune", remote], cwd)
    except gitwrap.GitError as exc:
        raise JearlessError(
            f"cannot fetch '{remote}': the sprint truth lives on the remote"
        ) from exc
    cfg = config.load(cwd)
    view = state.compute(cwd, cfg, registry.load_all(cwd), remote)
    if write is None:
        _print_terminal(view)
        if rag:
            plan_path = Path(rag)
            if not plan_path.exists():
                raise JearlessError(f"{plan_path}: no such plan file")
            rows = _rag_rows(cwd, cfg, plan_path, remote)
            print(f"rag (plan {plan_path.name}, aging {cfg.rag_aging_days} days):")
            for row in rows:
                print(row)
        return 0
    # a bare --write prints the dashboard — the tool picks no path in the
    # tree (task tooling/76: the forge-only rule holds); a named path is the
    # human's conscious choice, and the marker guard protects human files
    if not write:
        sys.stdout.write(_markdown_block(view, cwd) + "\n")
        return 0
    # resolve against the cwd PARAM, not the process cwd: an absolute PATH
    # replaces the prefix (pathlib semantics), a relative one anchors at the repo
    path = cwd / write
    print(_write_dashboard(path, _markdown_block(view, cwd)))
    return 0

