# Bug reports — 2026-12-04 (from the milkcow/devops trenches)

Two reproducible `jear add` defects, both hit live during sprint slicing on
2026-12-03/04 (jearless 1.14.8, macOS, python 3.14 venv). Filed as one MD per
owner's request; each has a clean repro.

## 1. `jear add` from a `main` checkout with the direct path writes the entry TWICE

**Symptom.** Running `jear add` while on `main` (the "direct" path — output
says `the registry edit is written and staged — open the pull request by
hand`) appends the new entry to `.jearless/tasks.yml` **twice**: two
identical consecutive blocks under the same class. The next `jear` command
then refuses to work:

```text
jear: tasks.yml: duplicate task build/28 (entries 26 and 27) — one key, two records
```

**Repro** (devops repo, observed twice on 2026-12-03/04):

```console
git checkout main && git pull --ff-only
jear add build "base-ansible image: …" --points 2
# → "the registry edit is written and staged — open the pull request by hand"
grep -c "base-ansible image: ansible-core" .jearless/tasks.yml   # → 2
jear add infra "Create Golden Image button: …" --points 3         # → duplicate-task refusal
```

Observed on: devops `build/28`, devops `infra/6`, devops `ci/15` (2026-12-03).
**Not** observed on the registry-branch path (see below) — that discriminator
may point at the cause.

**The registry-branch path is clean.** When `jear add` finds an open
`registry/*` branch and appends there (`the entry joined the open pull
request on …`), the entry lands exactly once — milkcow ci/24..ci/29 all went
this way with zero twins. The twin disease appears only when the edit goes
through the staged-on-main path. Suspect: the writer runs twice — once
against the branch state and once against the working tree — and both writes
land in the same file.

**Workaround used:** delete the second block by hand before the next jear
command (`grep -n "id: <N>"` → delete the twin block, keep one).

## 2. The similarity guard silently DROPS a valid `add` — exit code 0

**Symptom.** `jear add` prints a `warning: similar tasks exist:` block
(with a similarity percentage) and **does not add the task** — but exits 0.
In a scripted sequence the drop is invisible: the next tool in the chain
can't know the add was rejected.

**Repro** (milkcow repo, 2026-12-04, live):

```console
jear add ci "deploy stage, button 3 — Run smoke: tests/smoke.sh against the
             branch stand mc-<slug> … " --points 1
# → "warning: similar tasks exist: ci/25 (available): deploy stage: … — 76%"
# exit code 0; nothing appended; no task created
```

The similarity hit was against `ci/25` — the umbrella task being SPLIT into
button tasks. While the umbrella existed, its smoke-flavored wording blocked
the legitimate smoke-button task at 76%.

**Ask.** At minimum a non-zero exit (or a required `--yes-i-know` flag) when
the guard rejects the add; ideally the warning should name the action taken
("NOT ADDED" vs "added anyway") in a greppable form.

---

Environment: jearless 1.14.8 (venv install), macOS 27, python 3.14.10,
repos: macromer-dev/devops, macromer-dev/milkcow (both on jearless 1.14.8
registry format, `.jearless/tasks.yml` canonical home).

---

## Triage — 2026-12-04 (same day, jearless source)

### 1. Twin write — CONFIRMED, mechanism proven, fixed (tooling/84 + tooling/86)

The reporter's discriminator ("only the staged-on-main path, never the
registry-branch path") was right about the surface and wrong about the
cause. The real discriminator: **a ride whose `git commit` fails**. The
sequence (pinned by `tests/test_registry_race.py::test_failed_commit_writes_no_twin`):

1. `forge.add_ride` checks out the ride branch, `apply_entry` writes the
   entry, `git add`, `git commit` **fails** (a pre-commit hook).
2. The handler checks out back to the trunk — git **carries the uncommitted
   registry file** to the trunk's worktree.
3. `add_ride` returns False; the direct-path fallback runs `apply_entry`
   again — the file already holds the entry → the second, identical block.
4. "written and staged", exit 0; the next `jear` command refuses
   (one key, two records); a local-only `registry/*` branch stays behind.

Triggers, per repo (the reflog pinned every step):

- **devops ci/15** (03:08, 1-second round trip): the pre-ci/15
  `version-hook.yml` had no class for `registry/*` — auto-version-hook
  refused them ("matches no branch_flow class"; the config's own comment
  documents it).
- **devops build/28 + infra/6** (04:03): the jear house emitter
  (tooling/83, the 74-column fold) leaves ruamel's break space on the line
  — **trailing spaces** — and the repo's `trailing-whitespace` fixer
  rewrote the file, failing the commit. (The second, hand-made commit of
  the same file passed: the fixer had already cleaned it.)
- **milkcow**: clean because its ride commits never failed — the transport
  was never the variable.
- **jearless itself**: hit live on 2026-12-04 while registering tooling/84 —
  yamllint (the tooling/82 stack) refused the emitted file (16 trailing
  spaces), and the twin appeared before our eyes.

Fixes: **tooling/84** (the ride undoes its write before leaving; the
fallback's `apply_entry` is idempotent — one key, one record even if the
undo fails) and **tooling/86** (the house dump trims the fold's trailing
spaces; facts fold back identical).

### 2. Exit 0 on a declined add — NOT CONFIRMED on 1.14.8

Both decline paths exit **1** (repro'd against the installed 1.14.8,
byte-identical to the source): non-TTY raises "declined: no terminal to
confirm", a declined y/N prompt raises "declined — the registry is
untouched"; `cli.main` maps `JearlessError` to exit 1, and the raises have
been in place since 2026-11-07 (873ae12). An exit-0-with-nothing-added
cannot come from this code.

The observed exit 0 is most plausibly a measurement artifact in the
scripted chain — a pipe (`jear add … | tee log` reports the pipe's last
command) or a bare `||`. `set -o pipefail` in slicing scripts
recommended.

The ask's substance still stands and is registered as **tooling/85**: one
greppable outcome line on stderr (ADDED / NOT ADDED) and a clean decline at
EOF/Ctrl-C on the confirm prompt (today: a raw `EOFError` traceback).
