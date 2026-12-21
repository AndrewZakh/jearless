"""add: append a task to the eternal registry — the one sanctioned YAML write.

The duplicate guard (task tooling/10) watches the door: on high keyword
overlap with existing summaries it lists the look-alikes and demands
confirmation. The most common duplicate in nature is a re-suggested DONE
task — hence the derived state next to each match.
"""

import sys
from pathlib import Path

from jearless import config, duplicate, forge, gitwrap, registry, state
from jearless import report as report_mod
from jearless.errors import JearlessError
from jearless.registry import PROJECT_RE, REGISTRY_NAME

# The header a newborn registry is born with — the same covenant comment as the seeded one.
_TEMPLATE = """\
# The eternal jearless task registry (README: frozen facts only, no live state).
# Status is never stored: available = here without a branch; in_progress = a branch
# on origin; done = a merge commit in main.
tasks: {}
"""


def _max_from_archives(cwd: Path, project: str) -> int:
    """Both homes — the registry split taught this the hard way (task tooling/46):
    a root-only glob missed `.jearless/archive_*.yml` and allocated ids that
    collided with archived tasks. The union is the one identity reader."""
    return registry.load_all(cwd).max_id(project)


def _max_from_history(cwd: Path, cfg: config.Config, project: str) -> int | None:
    """The highest id the MERGE HISTORY carries for the project (task
    tooling/102, issue #112): a registry cleanup can remove an entry whose
    merge commits remain — the join derives such a task done, and a reused
    id would be born done (take refuses, the board lies). The same
    first-arrival scan that powers done-detection feeds the allocator:
    one identity source, two readers."""
    try:
        refs = cfg.integration_refs(cwd, "origin")
        first_sha, _b, _r, _t, _f = report_mod._task_merges(cwd, cfg, None, refs)
    except gitwrap.GitError:
        return None  # offline: the walk is best effort, the trunk tiers stand
    ids = [num for (proj, num) in first_sha if proj == project]
    return max(ids) if ids else None


def _known_ids(cwd: Path, cfg: config.Config, remote: str) -> set[tuple[str, int]]:
    """The registry+archives union plus every entry riding an OPEN registry
    branch on the remote (task tooling/92): a same-burst --depends must see
    the ids the burst itself created — they live on the ride branch until
    its PR merges (hit live on 2026-12-08 registering tooling/89-91: two
    "no such task" refusals in one burst). Read by content, never by name
    (the tooling/78 rule); offline degrades to the local union."""
    known = {(t.project, t.id) for t in registry.load_all(cwd).all()}
    try:
        heads = gitwrap.remote_heads(cwd, remote)
    except gitwrap.GitError:
        return known
    for name in heads:
        if not name.startswith("registry/") or name.endswith("-rejected"):
            continue
        for home in (f"{config.HOMEDIR}/{REGISTRY_NAME}", REGISTRY_NAME):
            try:
                text = gitwrap.out(["show", f"{remote}/{name}:{home}"], cwd)
            except gitwrap.GitError:
                continue  # the registry lives in the other home on that branch
            try:
                known.update((t.project, t.id) for t in registry.from_text(text, name).all())
            except JearlessError:
                pass  # a broken peer registry: what the trunk knows stands
            break
    return known


def _max_from_trunk(cwd: Path, cfg: config.Config, remote: str, project: str) -> int | None:
    """The highest id the REMOTE trunk's registry carries (task tooling/97,
    issue #96): the local registry can lag the remote by whole merges — a
    registration that landed through the forge's web UI is invisible to a
    stale checkout, and the allocator would hand its id out again. Best
    effort: an unreachable or unborn remote trunk yields None and the
    caller stays on the local view."""
    for home in (f"{config.HOMEDIR}/{REGISTRY_NAME}", REGISTRY_NAME):
        try:
            text = gitwrap.out(["show", f"{remote}/{cfg.trunk_ref}:{home}"], cwd)
        except gitwrap.GitError:
            continue  # the registry lives in the other home on that ref
        try:
            return registry.from_text(text, f"{remote}/{cfg.trunk_ref}").max_id(project)
        except JearlessError:
            return None
    return None


def _max_from_branches(cwd: Path, cfg: config.Config, project: str, remote: str) -> int | None:
    """None means origin is unreachable: the id is then based on the registry only."""
    try:
        heads = gitwrap.remote_heads(cwd, remote)
    except gitwrap.GitError:
        return None
    best = 0
    ride_prefix = f"registry/{project}/"  # parseable ride branches (task tooling/69)
    ride_branches: list[str] = []
    for name in heads:
        m = cfg.match_branch(name)
        if m and m.group("type") == "registry" and m.group("project") == project:
            if name.endswith("-rejected"):
                # closed history: the NAME is the claim (task tooling/63) —
                # its content is just the trunk's registry, the number it
                # claims must stay taken
                best = max(best, int(m.group("num")))
            else:
                # the live ride branch (task tooling/69): its NAME freezes at
                # the burst's first add, but the entries inside grow — read
                # the registry file, not the name (the tooling/63
                # content-read; the 69 rename had silently buried it under
                # the work-branch match, task tooling/78)
                ride_branches.append(name)
        elif m and m.group("project") == project:
            best = max(best, int(m.group("num")))
        elif name.startswith(ride_prefix) and not name.endswith("-rejected"):
            # a legacy unparseable ride name — the same content rule
            ride_branches.append(name)
    for name in ride_branches:
        for home in (f"{config.HOMEDIR}/{REGISTRY_NAME}", REGISTRY_NAME):
            try:
                text = gitwrap.out(["show", f"{remote}/{name}:{home}"], cwd)
            except gitwrap.GitError:
                continue  # the registry lives in the other home on that branch
            branch_reg = registry.from_text(text, name)
            best = max(best, branch_reg.max_id(project))
            break
    return best


def _states(cwd: Path, cfg: config.Config, remote: str) -> dict[tuple[str, int], str]:
    """Derived states for the warning; an unreachable origin simply drops the annotation."""
    try:
        gitwrap.run(["fetch", "--quiet", remote], cwd)
        view = state.compute(cwd, cfg, registry.load(cwd), remote)
    except (gitwrap.GitError, JearlessError):
        return {}
    return {(tv.task.project, tv.task.id): tv.state for tv in view.tasks}


def _guard(cwd: Path, cfg: config.Config, summary: str, remote: str, yes: bool) -> None:
    if yes:
        return
    matches = duplicate.find_similar(registry.load_all(cwd), summary, cfg.duplicate_threshold)
    if not matches:
        return
    states = _states(cwd, cfg, remote)
    print("warning: similar tasks exist:")
    for m in matches:
        derived = states.get((m.task.project, m.task.id))
        tag = f" ({derived})" if derived else ""
        print(f"  {m.task.project}/{m.task.id}{tag}: {m.task.summary} — {round(m.score * 100)}%")
    # task tooling/85: the outcome must survive the pipeline. NOT ADDED is
    # greppable on stderr even where the exit code gets eaten (a `| tee`, a
    # bare `||` — the 2026-12-04 report); a confirmed add says so aloud, and
    # the "task <project>/<id> added" line stays its receipt.
    if not sys.stdin.isatty():
        raise JearlessError("NOT ADDED — declined: no terminal to confirm — re-run with --yes to force")
    try:
        answer = input("Are you sure to add? [y/N] ")
    except (EOFError, KeyboardInterrupt):
        raise JearlessError("NOT ADDED — declined at the prompt: the registry is untouched")
    if answer.strip().lower() not in ("y", "yes"):
        raise JearlessError("NOT ADDED — declined at the prompt: the registry is untouched")
    print("jear: look-alikes confirmed — proceeding past the guard", file=sys.stderr)


def _entry_in_file(path: Path, project: str, num: int) -> bool:
    """True when the worktree registry already carries this entry (task
    tooling/84): a failed ride leaves it behind, and even the ride's undo
    can fail — the direct-path fallback must not append the twin. A file
    that fails to parse stays False here; apply_entry raises the loud
    error for it."""
    if not path.exists():
        return False
    try:
        data = registry.writer().load(path)
    except Exception:  # noqa: BLE001 — any parse trouble: not our entry, say False
        return False
    if not isinstance(data, dict):
        return False
    entries = data.get("tasks", {}).get(project, [])
    return any(isinstance(e, dict) and e.get("id") == num for e in entries)


def _race_winner(cwd: Path, remote: str, project: str, num: int) -> str | None:
    """The summary of whoever already carries this id on the remote's open
    ride branches — None when no branch carries it, or the remote is silent
    (task tooling/75). The loser reads WHO took the id before staging
    anything: following the old "open the PR by hand" advice landed
    duplicates that refuse every identity-reading command. Every open ride
    branch of the project is a candidate (task tooling/97): the loser may
    have JOINED an older branch — the fresh-ride name is not the only place
    a collision lives."""
    try:
        gitwrap.run(["fetch", "--quiet", remote], cwd)
    except gitwrap.GitError:
        return None  # offline: manual territory, nothing to compare against
    prefix = f"registry/{project}/"
    branches = [
        f"registry/{project}/{num}",
        *(
            name
            for name in gitwrap.remote_heads(cwd, remote)
            if name.startswith(prefix) and not name.endswith("-rejected")
        ),
    ]
    for name in dict.fromkeys(branches):
        for home in (f"{config.HOMEDIR}/{REGISTRY_NAME}", REGISTRY_NAME):
            try:
                text = gitwrap.out(["show", f"{remote}/{name}:{home}"], cwd)
            except gitwrap.GitError:
                continue  # the registry lives in the other home on that branch
            for task in registry.from_text(text, name).all():
                if task.id == num:
                    return task.summary
            break  # this branch's registry read fine: its answer is final
    return None


def add(
    cwd: Path,
    project: str,
    summary: str,
    points: int | None = None,
    remote: str = "origin",
    yes: bool = False,
    depends: list[str] | None = None,
    description: str | None = None,
) -> int:
    if not PROJECT_RE.match(project):
        raise JearlessError("project names are [a-z0-9_]: they live in branch names")
    summary = summary.strip()
    if not summary:
        raise JearlessError("summary must not be empty")
    if points is not None and points < 1:
        raise JearlessError("--points must be >= 1 (tooling/70)")

    cfg = config.load(cwd)
    _guard(cwd, cfg, summary, remote, yes)
    reg = registry.load(cwd)
    # the remote truth first (task tooling/97, issue #96): every judgment
    # below — the merged check, the ride base, the id floor — reads
    # origin/<trunk>, which is only real after a fetch. Offline, add
    # degrades to today's local view loudly.
    try:
        gitwrap.run(["fetch", "--quiet", remote], cwd)
    except gitwrap.GitError as exc:
        print(f"jear: cannot fetch '{remote}' — judging against the local state ({exc})", file=sys.stderr)
    remote_trunk = f"{remote}/{cfg.trunk_ref}"
    if gitwrap.rev_parse(remote_trunk, cwd) is not None:
        local_ref = cfg.trunk_ref
        if gitwrap.rev_parse(local_ref, cwd) is not None:
            behind = gitwrap.out(
                ["rev-list", "--count", f"{local_ref}..{remote_trunk}"], cwd
            )
            if behind != "0":
                print(
                    f"jear: the local trunk is {behind} commit(s) behind {remote_trunk}"
                    " — judging against the remote; `git pull --ff-only` when convenient",
                    file=sys.stderr,
                )
    candidates = [reg.max_id(project), _max_from_archives(cwd, project)]
    from_trunk = _max_from_trunk(cwd, cfg, remote, project)
    if from_trunk is not None:
        candidates.append(from_trunk)
    from_branches = _max_from_branches(cwd, cfg, project, remote)
    if from_branches is not None:
        candidates.append(from_branches)
    else:
        print(
            f"jear: cannot reach '{remote}' — next id checked against the registry and archives only",
            file=sys.stderr,
        )
    from_history = _max_from_history(cwd, cfg, project)
    if from_history is not None:
        candidates.append(from_history)
    next_id = max(candidates) + 1

    deps = registry.parse_dep_spec(project, depends) if depends else ()
    if deps:
        # self-dep first: the new task cannot exist in load_all yet, so the
        # existence loop would misreport this as "no such task"
        if (project, next_id) in deps:
            raise JearlessError("--depends: the new task cannot point at itself")
        known = _known_ids(cwd, cfg, remote)
        for dep in deps:
            if dep not in known:
                raise JearlessError(
                    f"--depends {dep[0]}/{dep[1]}: no such task in the registry, "
                    "the archives, or an open ride branch"
                )

    path = reg.path  # the resolved home (or the .jearless birth path)
    path.parent.mkdir(parents=True, exist_ok=True)  # the .jearless birth
    entry: dict = {"id": next_id, "summary": summary}
    if description:
        # tooling/89: the md-lite body rides at birth — the estimation
        # discipline lets it grow later through `jear describe`
        entry["description"] = registry.as_description(
            registry.normalize_description(description)
        )
    if deps:
        entry["depends_on"] = [
            dep[1] if dep[0] == project else f"{dep[0]}/{dep[1]}" for dep in deps
        ]
    if points is not None:
        entry["story_points"] = points

    def apply_entry(cwd: Path) -> None:
        """Append the entry to the registry file as it exists in the current
        worktree — the ride calls this on its own branch, so a burst appends
        to the branch's version, never clobbering the entries before it."""
        yaml = registry.writer()  # the house emitter: comments, 80 columns (task tooling/83)
        data = yaml.load(path) if path.exists() else None
        if data is None:
            data = yaml.load(_TEMPLATE)
        if not isinstance(data, dict):
            raise JearlessError(f"{REGISTRY_NAME}: expected a mapping at the top level")
        data.setdefault("tasks", {}).setdefault(project, []).append(entry)
        registry.dump_emitted(yaml, data, path)

    if gitwrap.is_repo(cwd):
        rode = forge.add_ride(
            cwd,
            project=project,
            num=next_id,
            files=[str(path)],
            title=f"tasks.yml: {project}/{next_id} — {summary}",
            body=f"{project}/{next_id}: {summary}\n\n(the registry mutation rides the forge — task tooling/53)",
            label="registry",
            base=remote_trunk,  # the ride judges and forks from the remote truth (tooling/97)
            trunk=cfg.trunk_ref,
            remote=remote,
            apply_entry=apply_entry,
        )
        if not rode:
            winner = _race_winner(cwd, remote, project, next_id)
            if winner is not None:
                print(
                    f"jear: the race for {project}/{next_id} was lost — the branch already"
                    f" carries: \"{winner}\""
                )
                print("jear: nothing was written — re-run `jear add`; the next free id is yours")
            else:
                # tooling/84: the ride's own apply_entry already wrote the
                # entry; when the ride died AND its undo failed too, the
                # checkout back to the trunk carried the file here — a blind
                # second append was the twin the next command refuses.
                # One key, one record.
                if _entry_in_file(path, project, next_id):
                    print(
                        f"jear: {project}/{next_id} already sits in {path} — the twin append is skipped",
                        file=sys.stderr,
                    )
                else:
                    apply_entry(cwd)
                gitwrap.run(["add", str(path)], cwd)
                # tooling/93 (issue #85): the receipt prints only after the
                # write is real — a ride that never started says nothing.
                print(f"task {project}/{next_id} added")
                print("the registry edit is written and staged — open the pull request by hand; "
                      "the task becomes takeable after it merges to the trunk")
        else:
            # task tooling/103: the moment-3 seam the owner tripped on in
            # devops — add succeeds, take refuses, and the receipt never
            # said why. The receipt names the next step explicitly.
            print(f"task {project}/{next_id} added — it rides until its PR "
                  f"merges to the trunk: merge first, then `jear take {project}/{next_id}`")
    else:
        apply_entry(cwd)
        print(f"task {project}/{next_id} added — the registry is written; commit it when the repo exists")
    return next_id
