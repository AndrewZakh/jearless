# jearless

<img src="assets/img/logo.svg" alt="jearless — the hedgehog whose spines are a gear" width="150">

Jearless is a fearless task tracking application: it runs on git alone, integrates with your pipelines, and reports on its own.

It runs on **PURE git** — no server, no database, no daemons — which makes it fit for CI runners, on-prem boxes and fully autonomous or embedded systems where no human operator exists.

*Why the name: by ear — a faint echo of Jira; by sight — fearless; spelled with an error — and we track errors for a living; a jearless sprint — a fast run without fat. The mascot: a hedgehog whose spines are a gear.*

## Key features

- open and close tasks by opening branches and merging them — the push is the claim, the merge is the done;
- define tasks with descriptions, estimate them in story points, and plan your sprints as a set of tasks;
- turn the history you already write into the artifacts you hate writing, immediately — [our real output below](#what-it-draws-real-output):
  - gantt diagrams;
  - burndown charts;
  - kanban boards;
  - JSON and CSV reports;
  - changelogs;
  - retro planning reviews;
- stream the lifecycle as events (`jear events`) — point your CI/CD at it and let the updates flow to the real tracker your organization already runs (Jira, Trello, you name it), a mailbox or a favourite messenger; manual status updates drop to zero, because the repository already knows what happened;
- protect the truth and be honest with yourself: `jear doctor` walks main, screams at squash and fast-forward scars, and keeps accepted holes in a ledger — counted aloud;
- choose how you promote your code — GitHub Flow (trunk-based) or GitFlow with an integration branch: name it once (`dev`, `release-1`, a `sprint-{n}` family) and the whole loop runs against it;

A git-native task tracker: the registry is a versioned YAML, the state is derived from branches and merge commits, the changelog, reports and charts are generated at release time. No tracker service, no database, no daemons — one dependency (ruamel.yaml), one Python package (pipx), your own repository as the single source of truth.

## Install

```sh
pipx install jearless        # the intended way for daily use
```

POSIX systems only (Linux, macOS — WSL counts as Linux); native Windows is untested.

For development: `uv venv && uv pip install -e ".[dev]"` (or the pip equivalent), then `pre-commit install`.

## Quickstart

Inside your git repository:

```sh
jear add door "paint it black" --points 2   # a task in the eternal registry — carried to a pull request
jear take door 1                            # branch feature/door/1-paint-it-black, pushed — the push IS the claim
# ... work on the branch, then open a pull request ...
jear sprint                                 # available / in_progress / done / rejected — derived from git
jear doctor                                 # the audit: unattributed commits, naming, registry health
```

Main accepts changes only through pull requests: the merge button belongs to the reviewer. The
`--no-ff` merge commit is the only carrier of "this task shipped" — squash and rebase merges
are disabled.

No statuses are ever stored. Three sources — the registry, the branches, the merge history — are joined on demand.

## What it draws (real output)

The gantt of sprint 10 — start = the branch's first commit, end = the merge (the frozen v1.13.3 snapshot; the exact times live in git):

```mermaid
gantt
    title jearless — sprint 10, the real day
    dateFormat YYYY-MM-DDTHH:mm:ss
    axisFormat %H:%M
%% visibility floor: bars stretched to be visible — exact times live in git
    section tooling
    validation hardening — the contract holds at the trust boundary :tooling_70_fix, 2026-11-28T11:10:43, 2026-11-29T02:51:33
    polish pack — the hostile review's small findings :tooling_71_chore, 2026-11-28T11:16:00, 2026-11-29T02:56:50
    CSV formula injection — neutralize in export :tooling_72_fix, 2026-11-28T11:20:10, 2026-11-29T03:01:00
    trailer attribution — changelog and doctor attribute commits via Task  trailers :tooling_64, 2026-11-28T11:48:12, 2026-11-29T03:29:02
    trailers in the state join — the board sees trailer-declared deliveries :tooling_74_registry, 2026-11-28T13:28:52, 2026-11-29T05:09:42
    sprint-{n}  see every unpromoted sprint branch :tooling_67, 2026-11-28T13:35:51, 2026-11-29T05:16:41
    events — the lifecycle as a versioned JSON stream :tooling_73, 2026-11-28T14:15:21, 2026-11-29T05:56:11
```

The burn-down of sprint 10 — planned 13 pt against the actual first arrivals (`xychart-beta`):

```mermaid
xychart-beta
    title "sprint_10 burn-down (planned 13 pt)"
    x-axis ["2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]
    y-axis "Points remaining" 0 --> 13
    line [11, 10, 8, 5, 5, 0]
    line [0, 0, 0, 0, 0, 0]
```

The board — every task the registry knows, the Rejected column included (`mermaid kanban`, labels quoted by [examples/quote_mermaid_labels.py](examples/quote_mermaid_labels.py)):

```mermaid
kanban
    available[Available]
        avh_1["avh/1 — Branch class matches several remote branches — resolution warns and guesses; need deterministic multi-match handling or tightened regex (seen  class 'release' vs release-s2  release-s3) (2 pt)"]
        tooling_82["tooling/82 — linters in pre-commit — yamllint and markdownlint  the configs home (1 pt)"]
    in_progress[In progress]
        tooling_81["tooling/81 — the README landing — tagline  key features  real graphs  the CSV example (2 pt)"]
    done[Done]
        tooling_67["tooling/67 — sprint-{n}  see every unpromoted sprint branch (5 pt)"]
        tooling_73["tooling/73 — events — the lifecycle as a versioned JSON stream (3 pt)"]
        tooling_74["tooling/74 — trailers in the state join — the board sees trailer-declared deliveries (2 pt)"]
        tooling_78["tooling/78 — the id allocator reads the ride branch's name where its content grew (the 69/63 blind spot) (1 pt)"]
        tooling_77["tooling/77 — the join does not credit bookkeeping rides as delivery (2 pt)"]
        tooling_75["tooling/75 — the ride race loser gets honest directions — push-rejected vs push-failed (1 pt)"]
        tooling_79["tooling/79 — trusted publishing — the release ships from CI  no local token (2 pt)"]
        tooling_76["tooling/76 — sprint --write — the default writes into the tree the constitution keeps clean (1 pt)"]
        tooling_80["tooling/80 — the manifest's estimation discipline + descriptions to the PR bodies (2 pt)"]
        tooling_83["tooling/83 — jear writes wrapped YAML — the 80-column rule (1 pt)"]
    rejected[Rejected]
        tooling_34["tooling/34 — log — the per-task journal across branches and merges (2 pt)"]
        tooling_45["tooling/45 — xcf to Git LFS — version the GIMP logo source (1 pt)"]
        tooling_65["tooling/65 — rhythm — the week and month cuts (1 pt)"]
%% and 4 more done
%% --all: ignoring plans
```

The whole join exports too — [examples/export-example.csv](examples/export-example.csv) is the real `jear export --format csv` of this very repository: one row per task, its state, branch and every date.

## How it works

| State | Derived from |
| --- | --- |
| available | in `tasks.yml`, no branch on origin, no merge commit |
| in_progress | a branch exists on origin |
| done | a merge commit naming the task — or a commit declaring it with a `Task:` trailer on a delivery branch (the squash bridge reaches the board, tooling/74); a bookkeeping ride (`registry/…`) is registration, never delivery (tooling/77) |
| rejected | the task carries a `rejected:` cause — it wins over every other state |

An archived task (moved out at a release) leaves the working set: it shows on the board only while a live branch carries it — a retake by its old ID works (`jear take --type fix`, task tooling/40).

- **The eternal registry** (`.jearless/tasks.yml`): frozen facts only — id, summary, description, story_points, `depends_on`. Tasks are never deleted. No status fields: git knows the state. The contract is enforced on read: a boolean `id`, `story_points` below 1 and a project name outside `[a-z0-9_]` are refused loudly — a hand-edited registry fails at load, not later in a branch name (tooling/70). The writers fold at 80 columns — no line escapes the screen (tooling/83).
- **Taking a task = pushing a branch**: `jear take door 1` checks occupancy via the remote first (advisory — `ls-remote`), and the push arbitrates the race for identical branch names — though git may answer `Everything up-to-date` when the branch already carries that exact commit. Exclusive ownership is not required: two engineers on one task are both visible on the board.
- **Two engineers, one task — the Vasya and Masha model**: the first merge is the `done` signal. If the contract check finds gaps, Vasya re-takes the task (`jear take --type fix`) and the board shows the rework; the full story lives in `jear log`. Whether front-end and database work deserve separate tasks is the team's own call — the same ID means the same task.
- **The changelog, reports and charts are generated at release time** from merge commits between tags — and the changelog also reads plain trunk commits declaring their task with a `Task:` trailer in the message's last paragraph (the squash bridge: a squash kills the branch name, the trailer survives; `jear message` prints the box). Nothing is stored — everything is a join. The report carries velocity, cycle time (client-clock disclaimer), fix share, return rate (same-ID re-merges), backlog growth and attribution — the name is the task branch's most frequent committer, enough to find the first person to talk to. `jear changelog --latest` prints what shipped in the last release — the range between the two newest reachable tags; a release's own merges (its pull request and the trunk syncs made inside its branch) are bookkeeping: neither an entry nor a hole (tooling/108).
- **Every merge shape reads as a delivery** (tooling/104, issue #120). The subject of a merge commit is parsed in three built-in forms: the local `Merge branch 'x'`, the GitHub `Merge pull request #N from owner/x`, and the Forgejo/Gitea `Merge pull request '<title>' (#N) from owner/x into base`. A forge with its own merge-message template is named once: `[merge] extra_subject_patterns` in `.jearless.toml` — a list of regexes, each capturing the branch as its first group, validated when the config loads. Every reader — the board, the changelog, the timeline, the log, the report — goes through the one function, and the `Task:` trailer in the body still wins over any subject.
- **Every pull request gets a dashboard** — the sprint gantt, the burn-down and the board as one sticky comment. Dashboards ride the forge, never the tree: `jear sprint --write` prints the board as markdown to stdout, or into the file you name — the tool picks no path (tooling/76).
- **The whole join exports** — `jear export --format csv|json|md`: one row per task with its state, branch and every date (created, taken, merged, plus the forge's server clocks). CSV opens in any spreadsheet — cells beginning with `=`, `+`, `-` or `@` are prefixed so free text can never execute as a formula (tooling/72). JSON feeds integrations. The markdown format is the human document (tooling/91): one section per task, the md-lite description verbatim under it, the machine columns staying in csv/json. Period boundaries (`--from/--to`: a date, a delivered task, a release tag or a branch name) never drop rows — they fill the `in_period` column.
- **The registry carries md-lite descriptions** (tooling/89). `jear add --description` writes the body at birth; `jear describe <project> <id> --file PATH|-` replaces it while the task flies (the estimation discipline: the description grows). Multiline bodies emit as literal blocks — markdown reads as markdown — and every reader consumes them already: `find`, the CSV export, and the markdown export.
- **The lifecycle streams** — `jear events --since REF`: one JSON object per line, each carrying the schema version and a stable id (`type:key:sha`) — the consumer pulls, dedupes by id and replays by re-running the command. jearless never pushes; freshness is the consumer's last pull. The events: `task.created`, `task.started`, `task.merged`, `task.returned`, `task.rejected`, `sprint.opened`, `release.tagged` (tooling/73).
- **Hours are not measured; duration is.** Lead time per story point (Points-in-time), review latency and the commit rhythm are reported as wall-clock duration. They calibrate estimates and inform assignments; they are never evidence of how hard anyone worked.
- **`jear doctor`** audits main: unattributed commits (squash/fast-forward scars) are loud — a commit declaring its task with a `Task:` trailer naming a registry task is attributed; acknowledged scars live in the `.jearless/doctor_ignore` ledger, counted aloud.
- **Trunk-based by default, with an optional intermediate branch.** If your team integrates unreleased work on `dev`, `release-1` or a per-sprint branch before it reaches main, name it once: `[git] integration_ref = "dev"` in `.jearless.toml`. A task is done once it reaches that branch, and new task branches fork from the newest one. A `{n}` pattern defines a family — every branch matching it is in view at once, so several sprints may carry unreleased work together. A worked example — a branch per sprint, from `jear take` to the delivery — and the semantics of the mode are in [manifest.md](manifest.md), under *GitFlow mode*.
- **The branch convention is yours to name** (tooling/90). `[branch] work_pattern = "{kind}/{project}/{num}-{slug}"` in `.jearless.toml` is the one source of truth: `jear take` renders branch names from it, and the state join, doctor and changelog read names back by the same template. The slots: `{kind}`, `{project}`, `{num}`, `{slug}` (the joining literal before `{slug}` is optional when matching, so history branches without a slug keep attributing). `{kind}` is required — the prefix is the declared kind. The raw `[branch] pattern` regex stays as the expert match-side override; the config refuses a combination where the template renders names the override never matches — the take side can never breed branches the join cannot see.
- **A planning card closes on its registry merge** (tooling/88). When a card's work IS the registration itself — the carve into the registry — take it with `jear take --type planning`: its registry ride (`registry/<project>/<id>`, the branch `jear add` created) is then a worked ride, and its merge is the card's delivery. The changelog lands it under its own kind's section, the report and export count its dates, and `jear log` shows the ride in the journal. Taken as feature/fix/chore, the ride stays bookkeeping as before (tooling/77) — registration never sells itself as a delivery.

Ad-hoc questions (total effort, per-project sums, dependencies) answer by one-liners — the query cookbook: [COOKBOOK.md](COOKBOOK.md).

Smaller tools for the same loop: `jear reject <project> <id> <cause>` withdraws a task with a mandatory reason, `jear log <project> <id>` shows one task's full history across branches and merges, `jear ci diff a.yml b.yml` proves a CI refactor changed nothing (the canonical fence compare — the snapshots are produced per-forge, the recipes in [COOKBOOK.md](COOKBOOK.md)), `jear calendar` draws the week calendar of taken-to-merged work (the week start mon|sun, weekends and holidays shaded, the times in your zone — `--tz local|UTC|UTC+03|Europe/Moscow`), `jear prune` removes local copies of merged branches, `jear rhythm` maps when landed work happens, `jear message <project>/<id>` prints the squash-box message carrying the `Task:` trailer.

The philosophy behind it — EngineerOps, the engineer-first artifact model — lives in [ENGINEEROPS.md](ENGINEEROPS.md) (Concept 0.1).

The planning rules — why there is no priority field, why kind is declared while membership is derived, why hours are honestly unanswered — live in [manifest.md](manifest.md). The mechanics of contributing: [CONTRIBUTING.md](CONTRIBUTING.md). The implementation plan and its reasoning: [PLAN.md](PLAN.md).

## Release checklist

Human-run, in two phases: `jear release` prepares a `release/<tag>` branch and its pull request; after the merge, `jear release --finalize <tag>` lands the tag — and the `publish` workflow ships it from CI via PyPI's Trusted Publisher (no token anywhere; `uv build && uv publish` stays the manual fallback). The tag's annotation carries the release notes derived from git history — the same body `jear changelog --latest --notes` prints — and the workflow's `notes` job opens the release page from it (tooling/108); the stored CHANGELOG.md section is only a printout and is never read back. The GitLab shape of the page is a cookbook recipe. The finalize prints the authored checklist (`.jearless/release.md`); verification goes through the JSON API.

## The fine print

- **Scale**: hundreds of merges a day ≈ tens of seconds per report (git subprocess fan-out) — built for small teams, honestly.
- **The legacy root registry still works** (with a nudge) — `.jearless/` is the canonical home.
- **A released-but-unpublished version drifts** — which is why every release ends with its checklist.

## The idea, compressed

Automation of tasks and a changelog on bare git. The design debates — why the registry is eternal, why the state is derived, why the first arrival wins — and the decisions they produced are the project's core; they live in the README's history and [manifest.md](manifest.md).

**Status**: the design has stabilized through dogfooding — the tool has tracked, released and audited its own development since its first day.
