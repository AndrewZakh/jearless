# Changelog
## v1.22.19 (2026-12-23)
### Added
- tooling-108: release notes from git history — jear changelog --latest prints what shipped between the last two tags (the delivered tasks, derived from the merges and the registry at the tag); finalize carries the same text in the annotated tag and the CI job opens the release page from it on the tag push (the GitHub job here, a GitLab recipe in the cookbook); release-branch and trunk-sync merges stop counting as off-taxonomy holes — they are bookkeeping; the stored CHANGELOG.md section is only a printout and goes stale on a late merge into the release branch (v1.21.18 missed tooling-105's structural strip)
### Fixed
- tooling-104: state: a task delivered by a Forgejo/Gitea pull request stays in progress — branch_from_merge_subject knows two subject shapes (local merge, GitHub PR) and Forgejo's 'Create a merge commit' (title in quotes, then the reference, then the head) is a third it never parsed (issue #120); the forge shape becomes a built-in third, and [merge] extra_subject_patterns opens the door to custom merge-message templates — every caller already funnels through the one function
- tooling-109: jear never opens its PR or MR on any forge, on both call sites: release — _open_pr hands gh to gitwrap, which prepends git (it runs `git gh pr create …`), git fails and every prepare prints 'open the PR by hand'; registry rides — since tooling/97 the PR base is origin/main, a remote ref, which GitHub refuses ('Base ref must be a branch'). The tests replace _open_pr wholesale and never see it. Fix: both go through forge.open_pr with the trunk's branch name; the manual hint stays the fallback

## v1.21.18 (2026-12-22)
### Added
- tooling-105: board labels quoted
- tooling-107: calendar renders in the display timezone — the blocks sit at recorded UTC hours (05:59 UTC = 08:59 local, useless positioning); --tz resolves local (the computer's zone, the default), UTC, UTC+03-style offsets and IANA names (zoneinfo, stdlib — no new deps), converting the recorded times for display only; the header and footer state the tz — the honesty frame stays (event marks, never worked-hours); the recorded data remains UTC untouched
### Fixed
- tooling-103: the add receipt names the next step — the ride must merge to the trunk before take (the moment-3 seam the owner tripped on in devops 2026-12-11: add succeeded, take refused, the receipt never said why); the ride-success and the staged-fallback receipts both carry the merge-first guidance with the exact take command
- tooling-106: calendar standalone render — the css leaned on host theme vars (var(--card) etc with no fallback and no definitions in the produced file): opened in a standalone browser the calendar renders with no background, colors or borders (the owner's render report, 2026-12-11); every var gains an inline fallback (github-light palette) — a standalone browser renders self-contained, an embedded host panel still overrides via its own vars

## v1.20.16 (2026-12-11)
### Added
- tooling-100: calendar — the week calendar view: 7 columns, the week start mon|sun ([calendar] start), tasks as taken-to-merged blocks on the hour grid with the auto-envelope axis (the data draws its own window — no hardcoded crop), weekends shaded, holidays shaded and named (three tiers: [calendar] holidays_file as the team's own calendar with working_days overrides, the [calendar] country via the optional holidays extra, weekends always); hover carries points, participants (the report attribution) and the md-lite description; times as recorded in UTC — the honesty frame (the manifest: hours are not measured)
### Fixed
- tooling-101: ci diff crashes on a changed top-level entry whose value is a list — the anchor-carrier keys (.gating-product-paths:) land in the job inventory and the changed-detail path calls .get on a sequence (issue #114); the detail guards non-mapping values, reporting the entry changed without per-key noise
- tooling-102: add reuses historically merged task ids — the allocator reads registry+archives+branches, but a registry cleanup that removes an entry leaves its merge commits in history: the join derives such a task done, and the reused id is BORN done (issue #112); the id floor gains the merge-history tier — the same scan that powers done-detection feeds the allocator
# 1 off-taxonomy merge(s) skipped — the visible hole (README)

## v1.19.15 (2026-12-11)
### Added
- tooling-99: ci diff — the canonical fence compare of two CI config snapshots: yaml deep-equal plus the job inventory (added, lost, changed), root-key order is cosmetic, the job order is the include-order contract (a note, not a failure), exit 0 identical and 1 differences; the snapshots are produced per-forge by the cookbook recipes — the forge api never enters the tool
### Other
- tooling-94: the sprint release — jear release: the changelog section, the timeline snapshot, the PM report, the annotated tag, the trusted publish, the PyPI verify

## v1.18.16 (2026-12-10)
### Other
- tooling-98: the configs single home — the root .yamllint.yml was a stale duplicate (the hook already reads .linter/.yamllint.yml) and the root .markdownlint.yaml only fed cli2's cwd discovery; both live in .linter/ now, the markdownlint-cli2 hook passes --config, the moot ignore entries cleaned — the house configs travel as one .linter/ directory

## v1.18.15 (2026-12-10)
### Added
- tooling-88: a worked ride is a delivery — planning-type tasks close on their registry merge; log and branch search see registry rides
- tooling-89: MD lite — the task description lives in tasks.yml: the field is already read (the CSV export, find) but nothing writes it; a write path for light markdown (paragraphs, lists, inline code) folded by the house emitter
- tooling-90: custom branch convention — the work-branch pattern ({kind}/{project}/{num}/{slug}) configurable in .jearless.toml, today's kind/project/id-slug form as the default; the state join, doctor and changelog must match the same configured pattern — the branch name is the carrier (the tooling/67 {n} precedent)
- tooling-91: MD export — the registry as a markdown file, one section per task, the md descriptions in the body; the CSV stays the machine format
### Fixed
- tooling-92: the --depends validation reads the trunk registry only — an id riding an open registry branch is invisible to a same-burst --depends (hit live twice on 2026-12-08 while registering tooling/89-91); the validator reads open ride branches by content (the tooling/78 content-read rule)
- tooling-93: add prints the success line before the ride starts — a ride that cannot begin (a stale local registry branch blocks the checkout) still announces 'task added' with the entry nowhere (issue #85); print the receipt after the write is real, reset an empty stale local ride branch, refuse loudly when it carries unpushed commits
- tooling-96: add joins a registry branch whose PR is already merged — the entry lands on an outdated snapshot and never reaches the trunk, while the receipt claims an open pull request (issue #93); a registry branch whose entries all live on the trunk is closed history like the -rejected ones — skip it by content (the tooling/78 rule), robust to squash merges where ancestry lies
- tooling-97: add on a trunk behind the remote judges locally — the merged registry branch is joined again (the #93 symptom through the stale-local-base hole, reproduced 2026-12-10), a fresh ride is cut from stale history, and an id the remote trunk already carries is reused; fetch first and judge against origin/<trunk>: the merged check, the id floor and the ride base all read the remote trunk, with a loud warning naming how many commits the local trunk is behind (issue #96)
### Other
- planning-1: sprint 12 planning — the backlog into the commitment: MD lite (tooling/89), MD export (tooling/91, after 89), the custom branch convention (tooling/90), the deps validation (tooling/92); scrub the estimates, order the plan
- tooling-87: the task insertion contract in the manifest — the five moments (id, ride, ride-merge, take, work-merge) and the seam rules (add stands on the trunk, take reads the trunk's registry, the ride is the transport and the human merges, the blind window) collected from the scattered decision history; the section lives at the manifest's top
# 1 off-taxonomy merge(s) skipped — the visible hole (README)

## v1.14.11 (2026-12-04)
### Fixed
- tooling-84: add writes the registry entry twice when the ride commit fails — the checkout back to main carries the staged entry and the direct-path fallback appends it again; restore the registry on ride failure and make apply_entry idempotent
- tooling-85: duplicate guard declines silently for scripts — one greppable outcome line on stderr (ADDED / NOT ADDED) and a clean decline on EOF or Ctrl-C at the confirm prompt
- tooling-86: the house emitter leaves trailing spaces on folded lines — yamllint and the whitespace fixers refuse every registry ride commit (hit live on tooling/84 registration); trim the fold tail in one dump helper

## v1.14.8 (2026-12-01)
### Added
- tooling-81: the README landing — tagline, key features, real graphs, the CSV example
### Fixed
- tooling-75: the ride race loser gets honest directions — push-rejected vs push-failed
- tooling-76: sprint --write — the default writes into the tree the constitution keeps clean
- tooling-77: the join does not credit bookkeeping rides as delivery
- tooling-78: the id allocator reads the ride branch's name where its content grew (the 69/63 blind spot)
- tooling-83: jear writes wrapped YAML — the 80-column rule
### Other
- tooling-79: trusted publishing — the release ships from CI, no local token
- tooling-80: the manifest's estimation discipline + descriptions to the PR bodies
- tooling-82: linters in pre-commit — yamllint and markdownlint, the configs home
# 5 off-taxonomy merge(s) skipped — the visible hole (README)

## v1.13.3 (2026-11-28)
### Added
- tooling-64: trailer attribution — changelog and doctor attribute commits via Task: trailers
- tooling-67: sprint-{n}: see every unpromoted sprint branch
- tooling-73: events — the lifecycle as a versioned JSON stream
### Fixed
- tooling-70: validation hardening — the contract holds at the trust boundary
- tooling-72: CSV formula injection — neutralize in export
- tooling-74: trailers in the state join — the board sees trailer-declared deliveries
### Other
- tooling-71: polish pack — the hostile review's small findings
- tooling-74: trailers in the state join — the board sees trailer-declared deliveries
- tooling-75: the ride race loser gets honest directions — push-rejected vs push-failed
# 7 off-taxonomy merge(s) skipped — the visible hole (README)

## v1.13.2 (2026-11-28)
### Added
- tooling-64: trailer attribution — changelog and doctor attribute commits via Task: trailers
- tooling-67: sprint-{n}: see every unpromoted sprint branch
- tooling-73: events — the lifecycle as a versioned JSON stream
### Fixed
- tooling-70: validation hardening — the contract holds at the trust boundary
- tooling-72: CSV formula injection — neutralize in export
### Other
- tooling-71: polish pack — the hostile review's small findings
- tooling-74: trailers in the state join — the board sees trailer-declared deliveries
# 4 off-taxonomy merge(s) skipped — the visible hole (README)

## v1.10.0 (2026-11-28)
### Added
- tooling-69: ride branches — registry/<project>/<num>: the join must read them
# 1 off-taxonomy merge(s) skipped — the visible hole (README)

## v1.9.0 (2026-11-28)
### Added
- tooling-55: manifest: unglue the GitFlow promotion sentence
- tooling-56: reporter scaffold — Points-in-time and review latency
- tooling-57: rhythm — commit-hour maps and assignment hints
- tooling-58: jear prune and jear message — the lifecycle and trailer commands
- tooling-59: authorship diagram — lines by author, volume not value
- tooling-61: GitFlow edge verification — partial promotion and re-integration
- tooling-62: family docs pack — the pattern and the proposal framing
- tooling-63: batch registry edits — one ride for N adds
- tooling-66: sprint-{n}: follow the integration branch that exists
- tooling-68: export — task data as CSV and JSON
### Fixed
- tooling-60: merge semantics matrix — documented and edge-tested
# 7 off-taxonomy merge(s) skipped — the visible hole (README)

## v1.0.0 (2026-11-20)
### Added
- tooling-52: registry mutations ride PRs — add, reject, archive
- tooling-53: auto-PR via the forge API — labels on, self-opening
- tooling-54: the constitution amendment — PR-only main, the 1.0 ceremony
# 3 off-taxonomy merge(s) skipped — the visible hole (README)
# 1 re-merge(s) collapsed — a task ships in the version of its first merge

## v0.51.12 (2026-11-20)
### Added
- tooling-51: release two-phase — the artifacts ride a PR

## v0.50.12 (2026-11-20)
### Added
- tooling-46: next-ID allocation over the union — add collides with archived ids
- tooling-47: report first-arrival by history order — the fix merges first, the swap
- tooling-48: retro plan stamp — name the version actually read
- tooling-49: local polish — pre-commit dup check, README take wording, tag recovery
- tooling-50: sprint-scoped CI dashboards — GitLab analog and examples
### Fixed
- tooling-50: sprint-scoped CI dashboards — GitLab analog and examples
# 1 re-merge(s) collapsed — a task ships in the version of its first merge

## v0.45.10 (2026-11-20)
### Added
- tooling-24: logo — vector redraw of the mascot
- tooling-36: doctor acknowledge — the ledger UX command
- tooling-37: housekeeping pack — doctor in the CI gate, xcf ignored, take blocked-warning
- tooling-40: archive-aware identity — take and sprint over the union
- tooling-41: duplicate keys — the loader refuses project/id collisions
- tooling-42: retro sprint window — birth(N) to birth(N+1)
- tooling-43: honest metrics — fix share, return rate, backlog growth
- tooling-44: docs pack — the review round

## v0.37.10 (2026-11-19)
### Added
- tooling-35: find — search across the eternal registry
- tooling-38: rejected — the fourth derived state and the reject command
- tooling-39: storefront polish — plan, EngineerOps in English, cookbook rename
# 1 off-taxonomy merge(s) skipped — the visible hole (README)

## v0.34.9 (2026-11-18)
### Added
- tooling-32: integration_ref — the GitFlow mode for done-detection and live views
- tooling-33: trunk_ref and integration_ref templates — master and release-sN support
# 2 off-taxonomy merge(s) skipped — the visible hole (README)

## v0.32.8 (2026-11-17)
### Added
- tooling-25: board — the kanban view over the canonical states
- tooling-26: retake — reopening done tasks with a declared kind
- tooling-27: burndown — sprint burn-down and velocity trend via xychart
- tooling-28: ci — a test gate workflow: pytest and ruff on pull requests
- tooling-29: windows — reconcile the OS-Independent claim with the tzset conftest
- tooling-30: docs — storefront restructure: manifest, contributing, examples, horizons
- tooling-31: doctor_ignore — the scar ledger for accepted holes
# 1 off-taxonomy merge(s) skipped — the visible hole (README)

## v0.25.8 (2026-11-16)
### Added
- tooling-20: retro — join plan/sprint_N.yml instead of the authored md gantt (unification tail)
- tooling-21: registry race — test two concurrent adds and document the resolution flow
- tooling-22: mailmap — normalize author identity for attribution (%aN)
- tooling-23: release checklist — publish to PyPI after jear release
# 1 off-taxonomy merge(s) skipped — the visible hole (README)

## v0.21.7 (2026-11-15)
### Added
- tooling-15: housekeeping — all artifacts under .jearless/ (registry move, resolution order)
- tooling-16: planning — the sprint plan contract: plan/sprint_N.yml
- tooling-17: report — the release-time PM snapshot (velocity, cycle time, rework)
- tooling-18: RAG — the red-yellow-green view over plan x state, on demand
- tooling-19: take — typed branches: --type fix|chore|feature (default feature)

## v0.16.7 (2026-11-14)
### Added
- tooling-8: archive — moving done tasks out
- tooling-11: double-merge resilience — the same branch merged twice after a restore
- tooling-12: graph — the dependency view: task links and a mermaid flowchart
- tooling-13: sprint — markdown dashboard: --write with default path
- tooling-14: sprint dashboard on every MR — a GitHub Action posting a sticky PR comment
# 6 off-taxonomy merge(s) skipped — the visible hole (README)

## v0.10.4 (2026-11-07)
### Added
- tooling-10: add — duplicate guard: keyword-overlap warning and confirmation
# 1 off-taxonomy merge(s) skipped — the visible hole (README)

## v0.9.4 (2026-11-07)
### Added
- tooling-1: add — append a task to the registry
- tooling-2: take — claim a task with a single push
- tooling-3: sprint — a join of three sources
- tooling-4: changelog — a generator over merge commits
- tooling-5: doctor — the visible hole
- tooling-6: timeline — live and snapshot
- tooling-7: retro — plan versus actual
- tooling-9: release step — tag, changelog and timeline snapshot in one move
# 8 off-taxonomy merge(s) skipped — the visible hole (README)
