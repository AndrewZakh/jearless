"""The CLI frame: subcommands per PLAN.md, phases 1-4.

In Phase 0 the subcommands are stubs, but empty states are handled by the
live modules, without crashing (Phase 0 DoD).
"""

import argparse
import sys
from pathlib import Path

from jearless import __version__
from jearless import add as add_mod
from jearless import archive as archive_mod
from jearless import board as board_mod
from jearless import burndown as burndown_mod
from jearless import calendar_view as calendar_mod
from jearless import changelog as changelog_mod
from jearless import ci as ci_mod
from jearless import describe as describe_mod
from jearless import doctor as doctor_mod
from jearless import events as events_mod
from jearless import export as export_mod
from jearless import find as find_mod
from jearless import graph as graph_mod
from jearless import lifecycle as lifecycle_mod
from jearless import log as log_mod
from jearless import plan as plan_mod
from jearless import reject as reject_mod
from jearless import release as release_mod
from jearless import report as report_mod
from jearless import retro as retro_mod
from jearless import rhythm as rhythm_mod
from jearless import sprint as sprint_mod
from jearless import take as take_mod
from jearless import timeline as timeline_mod
from jearless.errors import JearlessError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jear",
        description="Fearless. Jira-less. Task tracking and changelog on bare git.",
    )
    parser.add_argument("--version", action="version", version=f"jearless {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    p = sub.add_parser("add", help="add a task to the registry (Phase 1)")
    p.add_argument("project")
    p.add_argument("summary")
    p.add_argument("--points", type=int, default=None)
    p.add_argument("--yes", action="store_true", help="skip the duplicate guard")
    p.add_argument(
        "--depends",
        action="append",
        default=None,
        metavar="TASK",
        help="link to an existing task: number or project/number (repeatable)",
    )
    p.add_argument(
        "--description",
        default=None,
        help="the md-lite body at birth; grow it later with `jear describe`",
    )

    p = sub.add_parser(
        "describe",
        help="set or replace a task's markdown description (task tooling/89)",
    )
    p.add_argument("project", help="project key, e.g. tooling")
    p.add_argument("id", type=int, help="task id")
    p.add_argument(
        "--file",
        default=None,
        metavar="PATH",
        help="the md-lite source: a file path, or - for stdin",
    )

    p = sub.add_parser(
        "calendar",
        help="the week calendar view: tasks as taken-to-merged blocks (task tooling/100)",
    )
    p.add_argument("--date", default=None, metavar="DATE",
                   help="any date inside the target week (default: today)")
    p.add_argument("--start", choices=["mon", "sun"], default=None,
                   help="the week start (default: [calendar] start, mon)")
    p.add_argument("--output", default=None, metavar="FILE",
                   help="write the html here (default: stdout)")
    p.add_argument("--tz", default="local", metavar="TZ",
                   help="the display frame: local (default), UTC, UTC+03 or "
                   "an IANA name (task tooling/107)")
    p.add_argument("--remote", default="origin")

    p = sub.add_parser("ci", help="the CI-config fence: the canonical compare (task tooling/99)")
    ci_sub = p.add_subparsers(dest="ci_command", required=True, metavar="COMMAND")
    d = ci_sub.add_parser("diff", help="canonically compare two CI config snapshots")
    d.add_argument("file_a", metavar="A.yml", help="the reference snapshot (the target branch)")
    d.add_argument("file_b", metavar="B.yml", help="the candidate snapshot (the refactor)")

    p = sub.add_parser("take", help="take a task: branch + push (Phase 1)")
    p.add_argument("project")
    p.add_argument("id", type=int)
    p.add_argument(
        "--type",
        dest="kind",
        choices=["feature", "fix", "chore", "planning"],
        default="feature",
        help="the declared kind of work — the branch prefix (default feature); "
        "planning marks a card whose work IS the registration: its registry "
        "ride's merge closes it (task tooling/88)",
    )

    p = sub.add_parser(
        "log", help="the per-task journal: branches, commits, merges (task tooling/34)"
    )
    p.add_argument("project", help="project key, e.g. tooling")
    p.add_argument("id", type=int, help="task id")
    p.add_argument("--remote", default="origin")

    p = sub.add_parser("find", help="search across the eternal registry (task tooling/35)")
    p.add_argument("query", help="case-insensitive substring: summaries and descriptions")

    p = sub.add_parser(
        "reject", help="withdraw a task with a mandatory cause (task tooling/38)"
    )
    p.add_argument("project", help="project key, e.g. tooling")
    p.add_argument("id", type=int, help="task id")
    p.add_argument("cause", help="the withdrawal cause — required, non-empty")

    p = sub.add_parser("board", help="the kanban view over the canonical states (task tooling/25)")
    p.add_argument("--plan", default=None, metavar="FILE", help="board a specific sprint plan")
    p.add_argument("--all", action="store_true", help="ignore plans; board everything with column limits")
    p.add_argument("--limit", type=int, default=10, metavar="N", help="per-column cap for --all (default 10)")

    p = sub.add_parser(
        "burndown", help="sprint burn-down and the velocity trend via xychart (task tooling/27)"
    )
    p.add_argument("plan", nargs="?", default=None, metavar="FILE")
    p.add_argument("--trend", action="store_true", help="points done per sprint, across plans")

    p = sub.add_parser("sprint", help="sprint: registry × branches × merge log join (Phase 1)")
    p.add_argument(
        "--write",
        nargs="?",
        const="",
        default=None,
        metavar="PATH",
        help="the markdown dashboard — to stdout, or into the PATH you name (task tooling/76)",
    )
    p.add_argument(
        "--rag",
        default=None,
        metavar="PLAN_FILE",
        help="add the red-yellow-green view over the given sprint plan (task tooling/18)",
    )

    p = sub.add_parser(
        "changelog", help="changelog from merge commits (Phase 2); dry-run is the only mode"
    )
    p.add_argument("--from", dest="from_tag", default=None, metavar="TAG")
    p.add_argument("--to", dest="to_tag", default=None, metavar="TAG")
    p.add_argument(
        "--latest",
        action="store_true",
        help="the last release: the range between the two newest reachable "
        "tags, ancestry before clocks (task tooling/108)",
    )
    p.add_argument(
        "--notes",
        action="store_true",
        help="the release-notes form: no title lines, the groups on top, the "
        "footers as notes — what the tag annotation and the release page "
        "carry (task tooling/108)",
    )
    p.add_argument("--dry-run", action="store_true", help="accepted for symmetry; always dry")

    p = sub.add_parser("doctor", help="diagnostics: unattributed commits etc. (Phase 2)")
    p.add_argument(
        "--acknowledge",
        nargs=2,
        metavar=("SHA", "CAUSE"),
        help="append a scar to the ledger — the sha must be on the trunk chain (task tooling/36)",
    )

    sub.add_parser("graph", help="mermaid flowchart of the registry's task links")

    p = sub.add_parser("timeline", help="actual timeline, mermaid (Phase 3)")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--live", action="store_true")
    group.add_argument("--snapshot", metavar="TAG")

    p = sub.add_parser("retro", help="plan versus actual (Phase 3)")
    p.add_argument("plan")

    p = sub.add_parser(
        "release", help="tag + changelog + timeline snapshot in one move (task tooling/9)"
    )
    p.add_argument("--tag", default=None, metavar="TAG")
    p.add_argument(
        "--finalize",
        metavar="TAG",
        help="phase 2: after the release PR merges, tag the merge commit (task tooling/51)",
    )

    p = sub.add_parser(
        "rhythm",
        help="commit-hour and weekday maps — team aggregate or per-author assignment hints (task tooling/57)",
    )
    p.add_argument("author", nargs="?", default=None, metavar="AUTHOR")

    sub.add_parser("prune", help="delete local branches fully merged into origin/main (task tooling/58)")

    p = sub.add_parser("message", help="the squash-box message with the Task: trailer (task tooling/58)")
    p.add_argument("ref", metavar="PROJECT/ID")

    p = sub.add_parser(
        "plan", help="validate a sprint plan contract and show it (task tooling/16)"
    )
    p.add_argument("file", metavar="FILE")
    p.add_argument("--gantt", action="store_true", help="render the derived gantt-of-the-plan")

    p = sub.add_parser("report", help="the release-time PM snapshot (task tooling/17)")
    p.add_argument("tag", metavar="TAG")

    p = sub.add_parser("archive", help="move done-as-of-tag tasks into archive_<tag>.yml")
    p.add_argument("tag", metavar="TAG")

    p = sub.add_parser(
        "export",
        help="the whole join as flat rows — CSV for spreadsheets, JSON for integrations, MD for humans (task tooling/68)",
    )
    p.add_argument("--format", choices=["csv", "json", "md"], default="csv")
    p.add_argument(
        "--from",
        dest="from_boundary",
        default=None,
        metavar="BOUNDARY",
        help="a date, a delivered task (p/N) or a branch name (its promotion merge)",
    )
    p.add_argument("--to", dest="to_boundary", default=None, metavar="BOUNDARY")
    p.add_argument("--output", default=None, metavar="FILE")

    p = sub.add_parser(
        "events",
        help="the lifecycle as a versioned JSON stream — the consumer pulls and dedupes (task tooling/73)",
    )
    p.add_argument(
        "--since",
        default=None,
        metavar="REF",
        help="only events this ref does not contain yet — the consumer's last pull point",
    )
    p.add_argument("--format", default="json", help="json (the only format today)")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cwd = Path.cwd()
    try:
        if args.command == "add":
            add_mod.add(
                cwd,
                args.project,
                args.summary,
                args.points,
                yes=args.yes,
                depends=args.depends,
                description=args.description,
            )
            return 0
        if args.command == "calendar":
            return calendar_mod.run(cwd, date=args.date, start=args.start,
                                    output=args.output, remote=args.remote,
                                    tz=args.tz)
        if args.command == "ci":
            return ci_mod.run(args.file_a, args.file_b)
        if args.command == "describe":
            return describe_mod.describe(cwd, args.project, args.id, file=args.file)
        if args.command == "graph":
            print(graph_mod.render(cwd), end="")
            return 0
        if args.command == "take":
            print(take_mod.take(cwd, args.project, args.id, kind=args.kind))
            return 0
        if args.command == "sprint":
            return sprint_mod.run(cwd, write=args.write, rag=args.rag)
        if args.command == "changelog":
            return changelog_mod.run(
                cwd,
                from_tag=args.from_tag,
                to_tag=args.to_tag,
                latest=args.latest,
                notes=args.notes,
            )
        if args.command == "doctor":
            if args.acknowledge:
                return doctor_mod.acknowledge(cwd, args.acknowledge[0], args.acknowledge[1])
            return doctor_mod.run(cwd)
        if args.command == "timeline":
            return timeline_mod.run(cwd, snapshot=args.snapshot)
        if args.command == "retro":
            return retro_mod.run(cwd, Path(args.plan))
        if args.command == "release":
            if args.finalize:
                return release_mod.finalize(cwd, args.finalize)
            return release_mod.run(cwd, tag=args.tag)
        if args.command == "rhythm":
            return rhythm_mod.run(cwd, author=args.author)
        if args.command == "prune":
            return lifecycle_mod.run_prune(cwd)
        if args.command == "message":
            return lifecycle_mod.message(cwd, args.ref)
        if args.command == "archive":
            return archive_mod.run(cwd, args.tag)
        if args.command == "export":
            return export_mod.run(
                cwd,
                fmt=args.format,
                from_boundary=args.from_boundary,
                to_boundary=args.to_boundary,
                output=args.output,
            )
        if args.command == "events":
            return events_mod.run(cwd, since=args.since, fmt=args.format)
        # every command dispatches above (task tooling/71): the Phase 0
        # "not implemented" tail and the PHASES map retired with it
        if args.command == "log":
            return log_mod.run(cwd, args.project, args.id, remote=args.remote)
        if args.command == "find":
            return find_mod.run(cwd, args.query)
        if args.command == "reject":
            return reject_mod.run(cwd, args.project, args.id, args.cause)
        if args.command == "board":
            return board_mod.run(cwd, plan_path=args.plan, show_all=args.all, limit=args.limit)
        if args.command == "burndown":
            return burndown_mod.run(cwd, plan_path=args.plan, trend=args.trend)
        if args.command == "plan":
            return plan_mod.run(cwd, Path(args.file), gantt=args.gantt)
        if args.command == "report":
            return report_mod.run(cwd, args.tag)
    except JearlessError as exc:
        print(f"jear: {exc}", file=sys.stderr)
        return 1
