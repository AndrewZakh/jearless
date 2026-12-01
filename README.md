# jearless

<img src="assets/img/logo.svg" alt="jearless — the hedgehog whose spines are a gear" width="150">

Jearless is a fearless task tracking application: it runs on git alone, integrates with your pipelines, and reports on its own.

It runs on **PURE git** — no server, no database, no daemons — which makes it fit for CI runners, on-prem boxes and fully autonomous or embedded systems where no human operator exists.

*Why the name: by ear — a faint echo of Jira; by sight — fearless; spelled with an error — and we track errors for a living; a jearless sprint — a fast run without fat. The mascot: a hedgehog whose spines are a gear.*

**Key features**

- Open and close tasks by opening branches and merging them — the push is the claim, the merge is the done;
- define tasks with descriptions and estimate them in story points;
- plan your sprints as a set of tasks;
- build Gantt, burndown and kanban views like we do — [real output below](#what-it-draws-real-output);
- stream the lifecycle as events (`jear events`) — feed the real tracker your organization already runs (Jira, Trello, you name it) and keep manual status updates close to zero: the repository already knows what happened;
- a changelog and a PM report at every release; the whole join exports to CSV/JSON.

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

The release gantt of the real history — start = the branch's first commit, end = the merge (the frozen v1.13.3 snapshot; the exact times live in git):

```mermaid
gantt
    title jearless — snapshot v1.13.3
    dateFormat YYYY-MM-DDTHH:mm:ss
    axisFormat %d.%m %H:%M
%% visibility floor: 15:40:50.010000 per bar (73 bar(s) stretched) — exact times live in git
    section tooling
    take — claim a task with a single push :tooling_2, 2026-11-06T20:14:45, 2026-11-07T11:55:35
    add — append a task to the registry :tooling_1, 2026-11-06T20:16:11, 2026-11-07T11:57:01
    sprint — a join of three sources :tooling_3, 2026-11-06T20:18:06, 2026-11-07T11:58:56
    changelog — a generator over merge commits :tooling_4, 2026-11-06T20:34:25, 2026-11-07T12:15:15
    doctor — the visible hole :tooling_5, 2026-11-06T20:35:40, 2026-11-07T12:16:30
    timeline — live and snapshot :tooling_6, 2026-11-06T20:44:07, 2026-11-07T12:24:57
    retro — plan versus actual :tooling_7, 2026-11-06T20:45:03, 2026-11-07T12:25:53
    release step — tag  changelog and timeline snapshot in one move :tooling_9, 2026-11-06T21:36:41, 2026-11-07T13:17:31
    add — duplicate guard  keyword-overlap warning and confirmation :tooling_10, 2026-11-07T06:57:24, 2026-11-07T22:38:14
    graph — the dependency view  task links and a mermaid flowchart :tooling_12, 2026-11-14T11:48:59, 2026-11-15T03:29:49
    sprint — markdown dashboard  --write with default path :tooling_13, 2026-11-14T12:09:19, 2026-11-15T03:50:09
    double-merge resilience — the same branch merged twice after a restore :tooling_11, 2026-11-14T12:26:23, 2026-11-15T04:07:13
    sprint dashboard on every MR — a GitHub Action posting a sticky PR comment :tooling_14, 2026-11-14T12:41:18, 2026-11-15T04:22:08
    archive — moving done tasks out :tooling_8, 2026-11-14T13:11:57, 2026-11-15T04:52:47
    housekeeping — all artifacts under .jearless/ (registry move  resolution order) :tooling_15, 2026-11-14T20:48:11, 2026-11-15T12:29:01
    planning — the sprint plan contract  plan/sprint_N.yml :tooling_16, 2026-11-14T21:00:10, 2026-11-15T12:41:00
    report — the release-time PM snapshot (velocity  cycle time  rework) :tooling_17, 2026-11-14T21:13:50, 2026-11-15T12:54:40
    RAG — the red-yellow-green view over plan x state  on demand :tooling_18, 2026-11-14T21:25:37, 2026-11-15T13:06:27
    take — typed branches  --type fix|chore|feature (default feature) :tooling_19, 2026-11-15T05:27:02, 2026-11-15T21:07:52
    retro — join plan/sprint_N.yml instead of the authored md gantt (unification tail) :tooling_20, 2026-11-15T06:01:49, 2026-11-15T21:42:39
    logo — vector redraw of the mascot :tooling_24, 2026-11-16T20:11:26, 2026-11-20T09:59:46
    registry race — test two concurrent adds and document the resolution flow :tooling_21, 2026-11-16T20:24:21, 2026-11-17T12:05:11
    mailmap — normalize author identity for attribution (%aN) :tooling_22, 2026-11-16T20:32:06, 2026-11-17T12:12:56
    release checklist — publish to PyPI after jear release :tooling_23, 2026-11-16T20:39:09, 2026-11-17T12:19:59
    ci — a test gate workflow  pytest and ruff on pull requests :tooling_28, 2026-11-17T00:04:28, 2026-11-17T15:45:18
    doctor_ignore — the scar ledger for accepted holes :tooling_31, 2026-11-17T00:18:00, 2026-11-17T15:58:50
    windows — reconcile the OS-Independent claim with the tzset conftest :tooling_29, 2026-11-17T04:48:20, 2026-11-17T20:29:10
    board — the kanban view over the canonical states :tooling_25, 2026-11-17T04:59:31, 2026-11-17T20:40:21
    retake — reopening done tasks with a declared kind :tooling_26, 2026-11-17T05:42:29, 2026-11-17T21:23:19
    burndown — sprint burn-down and velocity trend via xychart :tooling_27, 2026-11-17T06:44:46, 2026-11-17T22:25:36
    docs — storefront restructure  manifest  contributing  examples  horizons :tooling_30, 2026-11-17T07:15:40, 2026-11-17T22:56:30
    integration_ref — the GitFlow mode for done-detection and live views :tooling_32, 2026-11-18T01:41:50, 2026-11-18T17:22:40
    trunk_ref and integration_ref templates — master and release-sN support :tooling_33, 2026-11-18T02:10:14, 2026-11-18T17:51:04
    find — search across the eternal registry :tooling_35, 2026-11-18T23:24:42, 2026-11-19T15:05:32
    rejected — the fourth derived state and the reject command :tooling_38, 2026-11-19T05:06:17, 2026-11-19T20:47:07
    storefront polish — plan  EngineerOps in English  cookbook rename :tooling_39, 2026-11-19T07:42:50, 2026-11-19T23:23:40
    doctor acknowledge — the ledger UX command :tooling_36, 2026-11-19T12:42:10, 2026-11-20T04:23:00
    housekeeping pack — doctor in the CI gate  xcf ignored  take blocked-warning :tooling_37, 2026-11-19T12:43:59, 2026-11-20T04:24:49
    archive-aware identity — take and sprint over the union :tooling_40, 2026-11-20T08:58:15, 2026-11-21T00:39:05
    duplicate keys — the loader refuses project/id collisions :tooling_41, 2026-11-20T09:02:06, 2026-11-21T00:42:56
    retro sprint window — birth(N) to birth(N+1) :tooling_42, 2026-11-20T09:29:44, 2026-11-21T01:10:34
    honest metrics — fix share  return rate  backlog growth :tooling_43, 2026-11-20T09:38:45, 2026-11-21T01:19:35
    docs pack — the review round :tooling_44, 2026-11-20T09:41:55, 2026-11-21T01:22:45
    next-ID allocation over the union — add collides with archived ids :tooling_46, 2026-11-20T10:17:20, 2026-11-21T01:58:10
    report first-arrival by history order — the fix merges first  the swap :tooling_47, 2026-11-20T10:40:40, 2026-11-21T02:21:30
    sprint-scoped CI dashboards — GitLab analog and examples :tooling_50, 2026-11-20T10:50:47, 2026-11-21T02:31:37
    sprint-scoped CI dashboards — GitLab analog and examples :tooling_50_fix, 2026-11-20T11:12:20, 2026-11-21T02:53:10
    retro plan stamp — name the version actually read :tooling_48, 2026-11-20T12:08:40, 2026-11-21T03:49:30
    local polish — pre-commit dup check  README take wording  tag recovery :tooling_49, 2026-11-20T12:17:49, 2026-11-21T03:58:39
    release two-phase — the artifacts ride a PR :tooling_51, 2026-11-20T16:14:34, 2026-11-21T07:55:24
    registry mutations ride PRs — add  reject  archive :tooling_52, 2026-11-20T16:31:41, 2026-11-21T08:12:31
    auto-PR via the forge API — labels on  self-opening :tooling_53, 2026-11-20T17:11:16, 2026-11-21T08:52:06
    the constitution amendment — PR-only main  the 1.0 ceremony :tooling_54, 2026-11-20T17:30:59, 2026-11-21T09:11:49
    reporter scaffold — Points-in-time and review latency :tooling_56, 2026-11-24T18:44:18, 2026-11-25T10:25:08
    rhythm — commit-hour maps and assignment hints :tooling_57, 2026-11-24T19:06:42, 2026-11-25T10:47:32
    jear prune and jear message — the lifecycle and trailer commands :tooling_58, 2026-11-25T00:54:57, 2026-11-25T16:35:47
    authorship diagram — lines by author  volume not value :tooling_59, 2026-11-25T01:02:40, 2026-11-25T16:43:30
    merge semantics matrix — documented and edge-tested :tooling_60_fix, 2026-11-25T01:16:30, 2026-11-25T16:57:20
    manifest  unglue the GitFlow promotion sentence :tooling_55, 2026-11-25T04:07:20, 2026-11-25T19:48:10
    GitFlow edge verification — partial promotion and re-integration :tooling_61, 2026-11-25T04:27:01, 2026-11-25T20:07:51
    sprint-{n}  follow the integration branch that exists :tooling_66, 2026-11-25T05:50:05, 2026-11-25T21:30:55
    export — task data as CSV and JSON :tooling_68, 2026-11-27T23:09:51, 2026-11-28T14:50:41
    family docs pack — the pattern and the proposal framing :tooling_62, 2026-11-27T23:31:50, 2026-11-28T15:12:40
    batch registry edits — one ride for N adds :tooling_63, 2026-11-27T23:54:54, 2026-11-28T15:35:44
    ride branches — registry/<project>/<num>  the join must read them :tooling_69, 2026-11-28T05:39:58, 2026-11-28T21:20:48
    validation hardening — the contract holds at the trust boundary :tooling_70_fix, 2026-11-28T11:10:43, 2026-11-29T02:51:33
    polish pack — the hostile review's small findings :tooling_71_chore, 2026-11-28T11:16:00, 2026-11-29T02:56:50
    CSV formula injection — neutralize in export :tooling_72_fix, 2026-11-28T11:20:10, 2026-11-29T03:01:00
    trailer attribution — changelog and doctor attribute commits via Task  trailers :tooling_64, 2026-11-28T11:48:12, 2026-11-29T03:29:02
    trailers in the state join — the board sees trailer-declared deliveries :tooling_74_registry, 2026-11-28T13:28:52, 2026-11-29T05:09:42
    sprint-{n}  see every unpromoted sprint branch :tooling_67, 2026-11-28T13:35:51, 2026-11-29T05:16:41
    events — the lifecycle as a versioned JSON stream :tooling_73, 2026-11-28T14:15:21, 2026-11-29T05:56:11
    the ride race loser gets honest directions — push-rejected vs push-failed :tooling_75_registry, 2026-11-28T14:42:54, 2026-11-29T06:23:44
    trailers in the state join — the board sees trailer-declared deliveries :tooling_74_fix, 2026-11-28T14:52:38, 2026-11-29T06:33:28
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
|---|---|
| available | in `tasks.yml`, no branch on origin, no merge commit |
| in_progress | a branch exists on origin |
| done | a merge commit naming the task — or a commit declaring it with a `Task:` trailer on a delivery branch (the squash bridge reaches the board, tooling/74); a bookkeeping ride (`registry/…`) is registration, never delivery (tooling/77) |
| rejected | the task carries a `rejected:` cause — it wins over every other state |

An archived task (moved out at a release) leaves the working set: it shows on the board only while a live branch carries it — a retake by its old ID works (`jear take --type fix`, task tooling/40).

- **The eternal registry** (`.jearless/tasks.yml`): frozen facts only — id, summary, description, story_points, `depends_on`. Tasks are never deleted. No status fields: git knows the state. The contract is enforced on read: a boolean `id`, `story_points` below 1 and a project name outside `[a-z0-9_]` are refused loudly — a hand-edited registry fails at load, not later in a branch name (tooling/70). The writers fold at 80 columns — no line escapes the screen (tooling/83).
- **Taking a task = pushing a branch**: `jear take door 1` checks occupancy via the remote first (advisory — `ls-remote`), and the push arbitrates the race for identical branch names — though git may answer `Everything up-to-date` when the branch already carries that exact commit. Exclusive ownership is not required: two engineers on one task are both visible on the board.
- **Two engineers, one task — the Vasya and Masha model**: the first merge is the `done` signal. If the contract check finds gaps, Vasya re-takes the task (`jear take --type fix`) and the board shows the rework; the full story lives in `jear log`. Whether front-end and database work deserve separate tasks is the team's own call — the same ID means the same task.
- **The changelog, reports and charts are generated at release time** from merge commits between tags — and the changelog also reads plain trunk commits declaring their task with a `Task:` trailer in the message's last paragraph (the squash bridge: a squash kills the branch name, the trailer survives; `jear message` prints the box). Nothing is stored — everything is a join. The report carries velocity, cycle time (client-clock disclaimer), fix share, return rate (same-ID re-merges), backlog growth and attribution — the name is the task branch's most frequent committer, enough to find the first person to talk to.
- **Every pull request gets a dashboard** — the sprint gantt, the burn-down and the board as one sticky comment. Dashboards ride the forge, never the tree: `jear sprint --write` prints the board as markdown to stdout, or into the file you name — the tool picks no path (tooling/76).
- **The whole join exports** — `jear export --format csv|json`: one row per task with its state, branch and every date (created, taken, merged, plus the forge's server clocks). CSV opens in any spreadsheet — cells beginning with `=`, `+`, `-` or `@` are prefixed so free text can never execute as a formula (tooling/72). JSON feeds integrations. Period boundaries (`--from/--to`: a date, a delivered task, a release tag or a branch name) never drop rows — they fill the `in_period` column.
- **The lifecycle streams** — `jear events --since REF`: one JSON object per line, each carrying the schema version and a stable id (`type:key:sha`) — the consumer pulls, dedupes by id and replays by re-running the command. jearless never pushes; freshness is the consumer's last pull. The events: `task.created`, `task.started`, `task.merged`, `task.returned`, `task.rejected`, `sprint.opened`, `release.tagged` (tooling/73).
- **Hours are not measured; duration is.** Lead time per story point (Points-in-time), review latency and the commit rhythm are reported as wall-clock duration. They calibrate estimates and inform assignments; they are never evidence of how hard anyone worked.
- **`jear doctor`** audits main: unattributed commits (squash/fast-forward scars) are loud — a commit declaring its task with a `Task:` trailer naming a registry task is attributed; acknowledged scars live in the `.jearless/doctor_ignore` ledger, counted aloud.
- **Trunk-based by default, with an optional intermediate branch.** If your team integrates unreleased work on `dev`, `release-1` or a per-sprint branch before it reaches main, name it once: `[git] integration_ref = "dev"` in `.jearless.toml`. A task is done once it reaches that branch, and new task branches fork from the newest one. A `{n}` pattern defines a family — every branch matching it is in view at once, so several sprints may carry unreleased work together. A worked example — a branch per sprint, from `jear take` to the delivery — and the semantics of the mode are in [manifest.md](manifest.md), under *GitFlow mode*.

Ad-hoc questions (total effort, per-project sums, dependencies) answer by one-liners — the query cookbook: [COOKBOOK.md](COOKBOOK.md).

Smaller tools for the same loop: `jear reject <project> <id> <cause>` withdraws a task with a mandatory reason, `jear log <project> <id>` shows one task's full history across branches and merges, `jear prune` removes local copies of merged branches, `jear rhythm` maps when landed work happens, `jear message <project>/<id>` prints the squash-box message carrying the `Task:` trailer.

The philosophy behind it — EngineerOps, the engineer-first artifact model — lives in [ENGINEEROPS.md](ENGINEEROPS.md) (Concept 0.1).

The planning rules — why there is no priority field, why kind is declared while membership is derived, why hours are honestly unanswered — live in [manifest.md](manifest.md). The mechanics of contributing: [CONTRIBUTING.md](CONTRIBUTING.md). The implementation plan and its reasoning: [PLAN.md](PLAN.md).

## Release checklist

Human-run, in two phases: `jear release` prepares a `release/<tag>` branch and its pull request; after the merge, `jear release --finalize <tag>` lands the tag — and the `publish` workflow ships it from CI via PyPI's Trusted Publisher (no token anywhere; `uv build && uv publish` stays the manual fallback). The finalize prints the authored checklist (`.jearless/release.md`); verification goes through the JSON API.

## The fine print

- **Scale**: hundreds of merges a day ≈ tens of seconds per report (git subprocess fan-out) — built for small teams, honestly.
- **The legacy root registry still works** (with a nudge) — `.jearless/` is the canonical home.
- **A released-but-unpublished version drifts** — which is why every release ends with its checklist.

## The idea, compressed

Automation of tasks and a changelog on bare git. The design debates — why the registry is eternal, why the state is derived, why the first arrival wins — and the decisions they produced are the project's core; they live in the README's history and [manifest.md](manifest.md).

**Status**: the design has stabilized through dogfooding — the tool has tracked, released and audited its own development since its first day.
