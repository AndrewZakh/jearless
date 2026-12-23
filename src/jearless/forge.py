"""forge: the PR/MR transport (task tooling/53) — jear speaks the forge natively.

GitHub rides gh; GitLab rides glab or the MR API (python stdlib, GL_TOKEN in
the environment — CI variables or the operator's shell, never the repo).
Every opening degrades to a manual hint: no forge, no auth, no network —
the flow survives (the constitution keeps the manual door).

The transport deliberately does NOT go through gitwrap: gh/glab/curl are not
git, and gitwrap prepends `git` to everything it runs — that is why release's
auto-PR was silent on GitHub until it joined this transport (task tooling/53's
founding lesson, paid off by tooling/109).
"""

import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from jearless import config, gitwrap, registry
from jearless.errors import JearlessError

_LABELS_FLAG = "--label"


def _registry_ids(cwd: Path, ref: str) -> set[tuple[str, int]]:
    """The (project, id) pairs a ref's registry carries, across both homes.
    Unreadable or broken registries come back empty — the caller treats
    that as "cannot tell", never as a claim."""
    for home in (f"{config.HOMEDIR}/{registry.REGISTRY_NAME}", registry.REGISTRY_NAME):
        try:
            text = gitwrap.out(["show", f"{ref}:{home}"], cwd)
        except gitwrap.GitError:
            continue  # the registry lives in the other home on that ref
        try:
            return {(t.project, t.id) for t in registry.from_text(text, ref).all()}
        except JearlessError:
            return set()
    return set()


def _merged_into_trunk(cwd: Path, remote: str, branch: str, base: str) -> bool:
    """True when every registry entry the branch carries is already on the
    trunk (task tooling/96, issue #93): the branch's MR was merged and the
    source branch was left behind — closed history, the same treatment the
    -rejected branches get. Read by content, never by name (tooling/78):
    ancestry lies on squash merges, the entries do not. Anything unreadable
    stays conservative — not merged, joinable as today."""
    branch_ids = _registry_ids(cwd, f"{remote}/{branch}")
    if not branch_ids:
        return False  # nothing readable: cannot tell — never claim it
    return branch_ids <= _registry_ids(cwd, base)


def _run(args: list[str], cwd: Path) -> str | None:
    """Run a non-git CLI; stripped stdout on success, None on any failure."""
    try:
        proc = subprocess.run(
            args, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", check=False
        )
    except FileNotFoundError:
        return None  # the CLI is not installed — manual territory
    return proc.stdout.strip() if proc.returncode == 0 else None


def open_pr(
    cwd: Path, base: str, branch: str, title: str, body: str, labels: tuple[str, ...] = ()
) -> str | None:
    """Open the PR (GitHub via gh) or the MR (GitLab via the API). Returns the
    URL, or None — manual territory (the caller prints the hint). A missing
    label must not bury the PR: the labeled attempt falls back to unlabeled."""
    args = ["gh", "pr", "create", "--base", base, "--head", branch, "--title", title, "--body", body]
    for label in labels:
        args += [_LABELS_FLAG, label]
    url = _run(args, cwd)
    if url is None and labels:
        url = _run(args[: -2 * len(labels)], cwd)
    if url:
        return url
    return _gitlab_mr(cwd, base, branch, title, body, labels)


def _gitlab_mr(
    cwd: Path, base: str, branch: str, title: str, body: str, labels: tuple[str, ...]
) -> str | None:
    """The GitLab MR API with python stdlib only: GL_TOKEN plus the CI
    variables (CI_API_V4_URL, CI_PROJECT_ID) — the CI context or the
    operator's shell provides them; nothing is read from the repo."""
    api = os.environ.get("CI_API_V4_URL")
    project = os.environ.get("CI_PROJECT_ID")
    token = os.environ.get("GL_TOKEN") or os.environ.get("GITLAB_TOKEN")
    if not (api and project and token):
        return None
    payload = json.dumps(
        {
            "source_branch": branch,
            "target_branch": base,
            "title": title,
            "description": body,
            "labels": ",".join(labels),
        }
    ).encode()
    request = urllib.request.Request(
        f"{api}/projects/{project}/merge_requests",
        data=payload,
        headers={"PRIVATE-TOKEN": token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except (urllib.error.URLError, json.JSONDecodeError, OSError):
        return None
    return data.get("web_url")


def pr_times_map(cwd: Path, limit: int = 200) -> dict[str, tuple[str, str]]:
    """Server-stamped PR lifecycle (task tooling/56): head branch ->
    (createdAt, mergedAt) for merged PRs, one gh call for the whole map.
    An empty dict = no forge data (manual territory — the report labels it).
    """
    raw = _run([
        "gh", "pr", "list", "--state", "merged", "--limit", str(limit),
        "--json", "headRefName,createdAt,mergedAt",
    ], cwd)
    if not raw:
        return {}
    out: dict[str, tuple[str, str]] = {}
    try:
        for pr in json.loads(raw):
            head = pr.get("headRefName")
            created, merged = pr.get("createdAt"), pr.get("mergedAt")
            if head and created and merged:
                out[head] = (created, merged)
    except (json.JSONDecodeError, TypeError):
        return {}
    return out


def add_ride(
    cwd: Path,
    project: str,
    num: int,
    files: list[str],
    title: str,
    body: str,
    label: str,
    base: str,
    trunk: str,
    remote: str,
    apply_entry,
) -> bool:
    """The registry-add transport (task tooling/63): a burst of adds rides ONE
    branch. The project's registry/<project>-* branch is reused when it
    exists — the new entry lands as a commit on it and its open pull request
    updates itself — instead of every add opening its own conflicting PR.

    `apply_entry(cwd)` writes the new entry into the registry file; it is
    called after the branch is checked out, so a burst appends to the
    branch's own version of the file. Returns True when the ride pushed.
    False = manual territory (no forge, an unreachable remote, a failed
    push) — the caller writes and stages the edit itself.

    `base` is the REMOTE trunk the ride judges and forks from (tooling/97);
    `trunk` is the trunk's branch name — the pull request's base (task
    tooling/109: the two roles parted when a remote ref reached gh).
    """
    if not gitwrap.is_repo(cwd):
        return False
    origin_branch = gitwrap.out(["symbolic-ref", "--short", "HEAD"], cwd)
    prefix = f"registry/{project}/"  # parseable: type/project/num (task tooling/69)
    try:
        heads = gitwrap.remote_heads(cwd, remote)
    except gitwrap.GitError:
        return False  # offline: the caller writes and stages the edit itself
    # a rejected-task branch (…-rejected) is closed history, not an open burst
    existing = sorted(
        (name for name in heads if name.startswith(prefix) and not name.endswith("-rejected")),
        key=lambda name: (
            int(name.rsplit("-", 1)[-1]) if name.rsplit("-", 1)[-1].isdigit() else 0,
            name,
        ),
    )
    # tooling/96 (issue #93): a merged-and-left-behind registry branch is
    # closed history too — every entry it carries already lives on the
    # trunk. Joining it used to land the new entry on a stale snapshot that
    # never reached the trunk. Skipped by content (the tooling/78 rule):
    # ancestry lies on squash merges, the entries do not.
    open_rides: list[str] = []
    for name in existing:
        if _merged_into_trunk(cwd, remote, name, base):
            print(f"jear: {name} is already merged — closed history, skipped")
            continue
        open_rides.append(name)
    if open_rides:
        branch = open_rides[-1]
        fresh = False
        gitwrap.run(["fetch", "-q", remote], cwd)
        gitwrap.run(["checkout", "-q", "-B", branch, f"{remote}/{branch}"], cwd)
    else:
        branch = prefix + str(num)
        fresh = True
        # tooling/93 (issue #85): a stale LOCAL ride branch — a crashed run's
        # leftover whose remote counterpart is gone (a force-push, a deleted
        # branch) — blocks the checkout. The remote is the claim (the push IS
        # the claim): with nothing on the remote the name is free again. An
        # empty leftover resets; one carrying commits dies loudly — silent
        # success never, and unpushed entries die only by a human decision.
        try:
            gitwrap.out(["rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], cwd)
            carried = gitwrap.out(["rev-list", "--count", f"{base}..{branch}"], cwd)
        except gitwrap.GitError:
            carried = None  # no local branch — the fresh checkout below
        if carried is not None and carried != "0":
            raise JearlessError(
                f"the ride branch {branch} exists locally with {carried} unpushed "
                "commit(s) and no remote counterpart — inspect and delete it by hand; "
                "the id is not assigned"
            )
        if carried is not None:
            print(
                f"jear: resetting the stale local ride branch {branch} "
                "(no remote counterpart, no commits of its own)"
            )
            gitwrap.run(["checkout", "-q", "-B", branch, base], cwd)
        else:
            gitwrap.run(["checkout", "-q", "-b", branch, base], cwd)
    rel = [os.path.relpath(os.path.join(str(cwd), str(item)), str(cwd)) for item in files]
    try:
        apply_entry(cwd)
        gitwrap.run(["add", *rel], cwd)
        gitwrap.run(["commit", "-q", "-m", title, "--", *rel], cwd)
        gitwrap.run(["push", "-q", "-u", remote, branch], cwd)
    except gitwrap.GitError as exc:
        if "[rejected]" in str(exc):
            # the race arbitrates here (README): the winner pushed first — the
            # loser's id is the winner's now, and the caller (add) names them
            # (task tooling/75)
            print(f"jear: the push was rejected — the race for {branch} was lost ({exc})")
        else:
            print(
                f"jear: the ride failed before the remote answered ({exc}) — nothing was claimed"
            )
        # tooling/84: apply_entry already wrote the entry (every failure here
        # comes after it) — a checkout to the trunk CARRIES the uncommitted
        # file, and the caller's direct-path fallback then appends the twin
        # (three devops twins on 2026-12-03/04, then this repo's own
        # registration). Undo the write before leaving; the caller owns the
        # edit from here. Best effort: the caller's idempotent apply_entry is
        # the net if even the undo fails.
        try:
            gitwrap.run(["checkout", "HEAD", "--", *rel], cwd)
        except gitwrap.GitError:
            pass
        if origin_branch != branch:
            try:
                gitwrap.run(["checkout", "-q", origin_branch], cwd)
            except gitwrap.GitError:
                pass
        return False
    if fresh:
        url = open_pr(cwd, trunk, branch, title, body, labels=(label,))
        print(f"PR: {url}" if url else f"open the PR by hand: {branch} -> {trunk}")
    else:
        # tooling/96 (issue #93): jear cannot see whether a pull request is
        # open — say only what the transport knows.
        print(f"the entry joined the registry ride on {branch} — an open pull request updates itself")
    if origin_branch != branch:
        gitwrap.run(["checkout", "-q", origin_branch], cwd)
    return True


def registry_pr(
    cwd: Path,
    files: list[str],
    branch: str,
    title: str,
    body: str,
    label: str,
    base: str,
    trunk: str,
) -> bool:
    """Carry a staged registry edit to its own branch, commit, push, open the
    labeled PR (task tooling/53). Returns True when the PR opened; False =
    manual territory — the edit stays staged where the human can reach it.

    Nothing touches main: the branch carries the commit, the human merges.
    """
    if gitwrap.is_repo(cwd):
        rel = [os.path.relpath(os.path.join(str(cwd), str(item)), str(cwd)) for item in files]
        gitwrap.run(["add", *rel], cwd)
    origin_branch = gitwrap.out(["symbolic-ref", "--short", "HEAD"], cwd) if gitwrap.is_repo(cwd) else trunk
    try:
        gitwrap.run(["checkout", "-q", "-b", branch], cwd)
        rel = [os.path.relpath(os.path.join(str(cwd), str(item)), str(cwd)) for item in files]
        gitwrap.run(["commit", "-q", "-m", title, "--", *rel], cwd)
        gitwrap.run(["push", "-q", "-u", "origin", branch], cwd)
    except gitwrap.GitError as exc:
        print(f"jear: the branch ride failed ({exc}) — the edit stays staged; open the PR by hand")
        return False
    url = open_pr(cwd, base, branch, title, body, labels=(label,))
    if url:
        print(f"PR: {url}")
    else:
        print(f"open the PR by hand: {branch} -> {base}")
    if origin_branch and origin_branch != branch:
        gitwrap.run(["checkout", "-q", origin_branch], cwd)
    return url is not None
