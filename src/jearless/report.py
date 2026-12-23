"""report: the release-time PM snapshot (task tooling/17) — derived, never stored.

The changelog pattern for PM numbers: generated at the tag boundary, committed
next to it (.jearless/reports/), into the release step. Every number here is a
join over git and the union — nothing is a stored metric, and what git cannot
know (hours, money) is reported as absent, not faked.
"""

import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path

from jearless import config, forge, gitwrap, plan, registry, state, timeline

_DATE = "%Y-%m-%dT%H:%M:%S"
_UTC = {"TZ": "UTC"}


def _prev_tag(cwd: Path, tag: str) -> str | None:
    try:
        return gitwrap.out(["describe", "--tags", "--abbrev=0", f"{tag}^"], cwd)
    except gitwrap.GitError:
        return None  # no earlier tag: the whole history is the range


def _task_merges(cwd: Path, cfg: config.Config, from_tag: str | None, to_ref: str | list[str]):
    """First-arrival merge sha per task key in the range, plus the return bars
    (tooling/43): a merge under a key whose first arrival predates the bar is a
    RETURN — same-ID rework, counted each. Off-taxonomy merges count in the
    fix-share denominator only: they are work, even when they are not tasks.
    `to_ref` is one ref or several (task tooling/67: the trunk plus every
    unpromoted family branch)."""
    shipped_before: set[tuple[str, int]] = set()
    if from_tag:
        for subject in gitwrap.lines(["log", from_tag, "--merges", "--format=%s"], cwd):
            branch = state.branch_from_merge_subject(subject, cfg.merge_extra_patterns)
            m = cfg.match_branch(branch) if branch else None
            if m:
                shipped_before.add((m.group("project"), int(m.group("num"))))
    refs = to_ref if isinstance(to_ref, list) else [to_ref]
    rev_range = [f"^{from_tag}", *refs] if from_tag else refs
    # the worked rides (task tooling/88): planning-kind keys whose
    # registration ride is the delivery, not bookkeeping
    worked = state.worked_rides(cwd, cfg, refs)
    first: dict[tuple[str, int], str] = {}
    first_branch: dict[tuple[str, int], str] = {}
    returns: list[tuple[tuple[str, int], str]] = []
    total_merges = 0
    fix_merges = 0
    # ancestors first (task tooling/47): the default log order lists fresh merges
    # on top, which let a later fix occupy the first-arrival slot of its feature
    for line in gitwrap.lines(["log", "--topo-order", "--reverse", *rev_range, "--merges", "--format=%H%x1f%s"], cwd):
        sha, subject = line.split("\x1f", 1)
        branch = state.branch_from_merge_subject(subject, cfg.merge_extra_patterns)
        m = cfg.match_branch(branch) if branch else None
        if m and m.group("type") == "registry":
            key = (m.group("project"), int(m.group("num")))
            if key not in worked:
                # a registration is not work — off the entries and the
                # fix-share denominator alike (task tooling/77)
                continue
        total_merges += 1
        if branch and branch.split("/", 1)[0] == "fix":
            fix_merges += 1
        if not m:
            continue
        key = (m.group("project"), int(m.group("num")))
        if key in shipped_before or key in first:
            returns.append((key, sha))
            continue
        first[key] = sha
        first_branch[key] = branch
    return first, first_branch, returns, total_merges, fix_merges


def _task_births(cwd: Path, reg_path: Path) -> dict[tuple[str, int], str]:
    """When each task entered the registry: the oldest commit where the id appears."""
    births: dict[tuple[str, int], str] = {}
    commits = gitwrap.lines(
        ["log", "--reverse", "--follow", "--format=%H%x1f%cd",
         f"--date=format-local:{_DATE}", "--", str(reg_path)],
        cwd,
        env=_UTC,
    )
    candidates = (str(reg_path), f"{registry.HOMEDIR}/{registry.REGISTRY_NAME}", registry.REGISTRY_NAME)
    for line in commits:
        sha, cdate = line.split("\x1f", 1)
        for candidate in candidates:
            try:
                text = gitwrap.out(["show", f"{sha}:{candidate}"], cwd)
                break
            except gitwrap.GitError:
                text = None  # the file lived elsewhere (the rename)
        if text is None:
            continue
        for task in registry.from_text(text, f"{sha}").all():
            births.setdefault((task.project, task.id), cdate)
    return births


def _attribution(cwd: Path, own: list[str], merge_sha: str) -> str:
    """Derived, nothing stored: the author of most of the branch's own commits,
    fallback — the committer of its first commit. Who merged is always exact.
    %aN/%cN are mailmap-aware: identities normalize through .mailmap
    (task tooling/22 — one person, two historical identities)."""
    if not own:
        return gitwrap.out(["log", "-1", "--format=%cN", merge_sha], cwd)
    names: Counter[str] = Counter()
    for sha in own:
        names[gitwrap.out(["show", "-s", "--format=%aN", sha], cwd)] += 1
    return names.most_common(1)[0][0]


def _percentile(values: list[float], pct: int) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, round(pct / 100 * (len(ordered) - 1))))
    return ordered[idx]


def render(cwd: Path, tag: str, from_tag: str | None = None, to_ref: str | None = None) -> str:
    cfg = config.load(cwd)
    reg = registry.load_all(cwd)
    first, first_branch, returns, total_merges, fix_merges = _task_merges(
        cwd, cfg, from_tag, to_ref or tag
    )
    tasks_by_key = {(t.project, t.id): t for t in reg.all()}

    lines = [f"# Report {tag}", ""]

    points: dict[str, int] = {}
    for key in first:
        task = tasks_by_key.get(key)
        if task and task.story_points:
            points[key[0]] = points.get(key[0], 0) + task.story_points
    since = f"since {from_tag}" if from_tag else "whole history"
    lines.append("## Velocity (release — points merged " + since + ")")
    if points:
        lines.extend(f"- {p}: {v} pt" for p, v in sorted(points.items()))
    else:
        lines.append("- nothing merged")
    lines.append("")

    durations: list[float] = []
    hours_by_key: dict[tuple[str, int], float] = {}
    lines.append("## Cycle time (client clocks — commit dates are self-reported)")
    for key, sha in sorted(first.items()):
        own = timeline.own_commits(cwd, sha)
        start = timeline._author_date(cwd, own[0]) if own else None
        end = gitwrap.out(
            ["log", "-1", "--format=%cd", f"--date=format-local:{_DATE}", sha], cwd, env=_UTC
        )
        if start and end:
            hours = (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() / 3600
            hours_by_key[key] = hours
            durations.append(hours)
    if durations:
        lines.append(
            f"- median {statistics.median(durations):.1f}h,"
            f" p85 {_percentile(durations, 85):.1f}h over {len(durations)} task(s)"
        )
    else:
        lines.append("- no measurable task in the range")
    lines.append("")

    lines.append("## Fix share (fix/-prefix merges / all merges in the range)")
    if total_merges:
        lines.append(f"- {fix_merges} fix / {total_merges} merges ({round(100 * fix_merges / total_merges)}%)")
    else:
        lines.append("- no merges in the range")
    lines.append("")

    # task tooling/43: the review split rework into two honest numbers — the
    # fix share above (testing's signal) and the return rate (setup's signal)
    lines.append("## Return rate (same-ID re-merges — a retake is rework; the cause is retro business)")
    merged_keys = set(first) | {k for k, _ in returns}
    if merged_keys:
        lines.append(
            f"- {len(returns)} return(s) across {len(merged_keys)} merged task(s)"
            f" ({round(100 * len(returns) / len(merged_keys))}%)"
        )
        for key, sha in returns:
            task = tasks_by_key.get(key)
            lines.append(f"  - {key[0]}/{key[1]}  {task.summary if task else '(unlisted)'}  [{sha[:7]}]")
    else:
        lines.append("- no merges in the range")
    lines.append("")

    plan_path = plan.latest_plan(cwd)
    plan_birth = plan.birth_date(cwd, plan_path) if plan_path else None
    lines.append(
        "## Backlog growth (tasks born after the plan's birth,"
        f" {plan_birth or 'no plan committed'})"
    )
    creep = []
    if plan_birth:
        reg_path = registry.load(cwd).path
        if reg_path and reg_path.exists():
            births = _task_births(cwd, reg_path)
            for key in sorted(set(births) & set(tasks_by_key)):
                if births[key] > plan_birth:
                    creep.append(f"- {key[0]}/{key[1]}  {tasks_by_key[key].summary}"
                                 f"  (born {births[key]})")
    lines.extend(creep or ["- none — nothing born after the plan"])
    lines.append("- unplanned work that actually merged is the retro's actual-only (`jear retro`) — not duplicated here")
    lines.append("")

    lines.append("## Attribution (derived: most commits per task branch)")
    for key, sha in sorted(first.items()):
        own = timeline.own_commits(cwd, sha)
        lines.append(f"- {key[0]}/{key[1]} — {_attribution(cwd, own, sha)}")
    lines.append("")

    # task tooling/56: the reporter scaffold — duration metrics, never labor
    pr_map = forge.pr_times_map(cwd)
    lines.append("## Points-in-time (lead time by size — wall clock, client commit dates)")
    buckets: dict[int, list[float]] = {}
    unpointed = 0
    for key, hours in hours_by_key.items():
        task = tasks_by_key.get(key)
        if not task or not task.story_points:
            unpointed += 1
            continue
        buckets.setdefault(task.story_points, []).append(hours)
    if buckets:
        for pts in sorted(buckets):
            vals = buckets[pts]
            lines.append(
                f"- {pts} pt: median {statistics.median(vals):.1f}h,"
                f" p85 {_percentile(vals, 85):.1f}h (n={len(vals)})"
            )
    else:
        lines.append("- no point-tagged tasks in the range")
    if unpointed:
        lines.append(f"- {unpointed} task(s) without points — excluded")
    lines.append("")

    lines.append("## Review latency (server clocks — the forge PR created/merged)")
    latencies: list[float] = []
    without_pr = 0
    for key in sorted(first):
        branch = first_branch.get(key)
        times = pr_map.get(branch) if branch else None
        if not times:
            without_pr += 1
            continue
        created, merged = (datetime.fromisoformat(part) for part in times)
        latencies.append((merged - created).total_seconds() / 3600)
    if latencies:
        lines.append(
            f"- median {statistics.median(latencies):.1f}h,"
            f" p85 {_percentile(latencies, 85):.1f}h over {len(latencies)} PR(s)"
        )
    else:
        lines.append("- no forge PR data in the range (direct merges or the forge unreachable)")
    if without_pr:
        lines.append(f"- {without_pr} task(s) without forge PR data")
    lines.append("")

    # task tooling/59: authorship — lines by author over the range (numstat,
    # mailmap-normalized names); binaries skipped; volume, not value — never
    # a KPI leaderboard (the manifest: metrics are not automatic people grades)
    to = to_ref or tag
    rev_range = f"{from_tag}..{to}" if from_tag else to
    author_lines: dict[str, list[int]] = {}
    current_author = None
    for line in gitwrap.lines(["log", "--numstat", "--format=%x1f%aN", rev_range], cwd):
        if line.startswith("\x1f"):
            current_author = line[1:]
            continue
        parts = line.split("\t")
        if len(parts) < 3 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue  # binary rows are "- -"
        stat = author_lines.setdefault(current_author, [0, 0])
        stat[0] += int(parts[0])
        stat[1] += int(parts[1])

    lines.append("## Authorship (lines by author — volume, not value)")
    if author_lines:
        ordered = sorted(author_lines, key=lambda a: -author_lines[a][0])
        adds = ", ".join(str(author_lines[a][0]) for a in ordered)
        dels = ", ".join(str(author_lines[a][1]) for a in ordered)
        labels = ", ".join('"' + a.replace('"', "'") + '"' for a in ordered)
        ymax = max(v for a in author_lines.values() for v in a)
        lines.append("")
        lines.append("```mermaid")
        lines.append("xychart-beta")
        lines.append(f'    title "lines by author ({from_tag or "whole history"})"')
        lines.append(f'    x-axis [{labels}]')
        lines.append(f'    y-axis "lines" 0 --> {ymax}')
        lines.append(f"    bar [{adds}]")
        lines.append(f"    line [{dels}]")
        lines.append("```")
        lines.append("")
        for a in ordered:
            lines.append(f"- {a}: +{author_lines[a][0]} / -{author_lines[a][1]}")
    else:
        lines.append("- no line data in the range")
    lines.append("")
    return "\n".join(lines) + "\n"


def run(cwd: Path, tag: str) -> int:
    from_tag = _prev_tag(cwd, tag)
    print(render(cwd, tag, from_tag), end="")
    return 0
