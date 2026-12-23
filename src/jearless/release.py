"""release: two phases, neither writes main (task tooling/51).

PREPARE (`jear release [--tag TAG]`): cut release/<tag>, commit the artifacts
(changelog section, timeline snapshot, PM report) on that branch, push it and
open the PR through the forge transport — gh on GitHub, the MR API on GitLab,
a manual hint otherwise (task tooling/109). FINALIZE (`jear release
--finalize <tag>`): after the PR merges, the annotated tag lands on the
origin tip — the merge commit — and is pushed; its annotation carries the
release notes derived from history (task tooling/108: `jear changelog
--latest --notes` on this tip prints the same body — never the stored
CHANGELOG.md section, which goes stale on a late merge into the release
branch). The release page is CI's: the `notes` job of the publish workflow
opens it from the same derivation when the tag lands. Nothing automatic
writes main, now without a single exception. The tag defaults to the flow
version from env.yml.
"""

from pathlib import Path

from ruamel.yaml import YAML

from jearless import changelog, config, forge, gitwrap, timeline
from jearless import report as report_mod
from jearless.errors import JearlessError
from jearless.registry import HOMEDIR

CHANGELOG_NAME = "CHANGELOG.md"
SNAPSHOTS_DIR = f"{HOMEDIR}/snapshots"
REPORTS_DIR = f"{HOMEDIR}/reports"
CHECKLIST_NAME = "release.md"

_FALLBACK_HINT = "now: uv build && uv publish — the release is local until published"


def _flow_version(cwd: Path) -> str:
    path = cwd / "env.yml"
    if not path.exists():
        raise JearlessError("no env.yml: the release tag comes from the flow version")
    data = YAML(typ="rt").load(path)
    version = data.get("version") if isinstance(data, dict) else None
    if not isinstance(version, str) or not version:
        raise JearlessError("env.yml: no 'version' key")
    return version


def _preconditions(cwd: Path, cfg: config.Config, remote: str) -> None:
    if gitwrap.out(["status", "--porcelain"], cwd):
        raise JearlessError("working tree is dirty — commit or stash first")
    if gitwrap.out(["symbolic-ref", "--short", "HEAD"], cwd) != cfg.trunk_ref:
        raise JearlessError(f"release runs on the trunk ({cfg.trunk_ref})")
    gitwrap.run(["fetch", "--quiet", remote], cwd)
    local_trunk = gitwrap.out(["rev-parse", cfg.trunk_ref], cwd)
    if local_trunk != gitwrap.out(["rev-parse", f"{remote}/{cfg.trunk_ref}"], cwd):
        raise JearlessError(f"{cfg.trunk_ref} is not in sync with {remote}/{cfg.trunk_ref}")


def _tag_free(cwd: Path, tag: str, remote: str) -> None:
    try:
        gitwrap.run(["rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"], cwd)
    except gitwrap.GitError:
        pass  # no local tag — the good path
    else:
        raise JearlessError(f"tag {tag} already exists")
    if any(f"refs/tags/{tag}" in line for line in gitwrap.lines(["ls-remote", "--tags", remote], cwd)):
        raise JearlessError(f"tag {tag} already exists on {remote}")


def _merge_changelog(path: Path, body: str) -> None:
    """New section on top; the old ones keep their place below."""
    if path.exists():
        old = path.read_text(encoding="utf-8")
        if old.startswith("# Changelog"):
            old_body = old[len("# Changelog") :].lstrip("\n")
            body = body.rstrip("\n") + "\n\n" + old_body
    path.write_text(body, encoding="utf-8")


def _artifacts(cwd: Path, tag: str, from_tag: str | None) -> None:
    _merge_changelog(
        cwd / CHANGELOG_NAME, changelog.render(cwd, from_tag=from_tag, to_tag="HEAD", header=tag)
    )
    snapshots = cwd / SNAPSHOTS_DIR
    snapshots.mkdir(parents=True, exist_ok=True)
    (snapshots / f"timeline-{tag}.mmd").write_text(
        timeline.render(cwd, snapshot="HEAD", title=f"jearless — snapshot {tag}"),
        encoding="utf-8",
    )
    report_text = report_mod.render(cwd, tag, from_tag, to_ref="HEAD")
    reports = cwd / REPORTS_DIR
    reports.mkdir(parents=True, exist_ok=True)
    (reports / f"report-{tag}.md").write_text(report_text, encoding="utf-8")


def _checklist(cwd: Path) -> None:
    """The authored checklist (task tooling/23 + tooling/30): the team edits
    .jearless/release.md, the release prints it; the one-liner is the fallback."""
    checklist = cwd / HOMEDIR / CHECKLIST_NAME
    if checklist.exists():
        print(checklist.read_text(encoding="utf-8"), end="")
    else:
        print(_FALLBACK_HINT)


def run(cwd: Path, tag: str | None = None, remote: str = "origin") -> int:
    """PREPARE: the artifacts ride a release branch; main is untouched."""
    cfg = config.load(cwd)
    _preconditions(cwd, cfg, remote)
    tag = tag or _flow_version(cwd)
    _tag_free(cwd, tag, remote)
    branch = f"{changelog.RELEASE_BRANCH_PREFIX}{tag}"
    from_tag = changelog.last_tag(cwd)  # none yet: the whole history is the range

    gitwrap.run(["checkout", "-q", "-b", branch, f"{remote}/{cfg.trunk_ref}"], cwd)
    try:
        _artifacts(cwd, tag, from_tag)
        gitwrap.run(["add", CHANGELOG_NAME, SNAPSHOTS_DIR, REPORTS_DIR], cwd)
        gitwrap.run(
            ["commit", "-q", "-m", f"release {tag}: changelog, timeline snapshot, PM report"], cwd
        )
        gitwrap.run(["push", "-q", "-u", remote, branch], cwd)
    except Exception:
        gitwrap.run(["checkout", "-q", cfg.trunk_ref], cwd)
        gitwrap.run(["branch", "-q", "-D", branch], cwd)
        raise
    gitwrap.run(["checkout", "-q", cfg.trunk_ref], cwd)

    # task tooling/109: the PR rides the forge transport, based on the trunk's
    # BRANCH NAME. release used to keep a "plain transport" of its own — `gh`
    # handed to gitwrap, which prepends `git` — so the real command was
    # `git gh pr create …` and every prepare printed the hint while gh sat
    # authenticated.
    pr = forge.open_pr(
        cwd,
        cfg.trunk_ref,
        branch,
        f"Release {tag}",
        f"Release {tag}: the artifacts ride the PR — nothing automatic writes main (task tooling/51).",
    )
    print(f"release {tag}: artifacts on {branch} — merge the PR, then: jear release --finalize {tag}")
    print(f"PR: {pr}" if pr else f"open the PR by hand: {branch} -> {cfg.trunk_ref}")
    return 0


def finalize(cwd: Path, tag: str, remote: str = "origin") -> int:
    """FINALIZE: the tag lands on the origin tip — the merge commit — and its
    annotation carries the release notes (task tooling/108)."""
    cfg = config.load(cwd)
    _preconditions(cwd, cfg, remote)
    _tag_free(cwd, tag, remote)
    try:
        gitwrap.out(["show", f"{remote}/{cfg.trunk_ref}:{REPORTS_DIR}/report-{tag}.md"], cwd)
    except gitwrap.GitError as exc:
        raise JearlessError(
            f"no report-{tag}.md on {remote}/{cfg.trunk_ref} — merge the release PR first ({exc})"
        ) from exc
    tip = gitwrap.out(["rev-parse", f"{remote}/{cfg.trunk_ref}"], cwd)
    # The notes derive from history, the same body the release page gets.
    # The previous tag is the newest one reachable BEFORE this tag exists —
    # the prepare step's own range, so the file section and the annotation
    # never disagree about where the release began. Derived before the tag is
    # written: a failing derivation leaves no half-released tag behind.
    notes = changelog.render(
        cwd, from_tag=changelog.last_tag(cwd), to_tag=tip, notes=True
    ).rstrip()
    message = f"Release {tag}\n\n{notes}" if notes else f"Release {tag}"
    # --cleanup=verbatim: git tag's default (strip) treats a `#` line as a
    # comment — it ate the `## Added` heading of the notes body
    gitwrap.run(["tag", "-a", "--cleanup=verbatim", tag, "-m", message, tip], cwd)
    gitwrap.run(["push", "-q", remote, tag], cwd)
    delivered = sum(1 for line in notes.splitlines() if line.startswith("- "))
    print(
        f"finalized {tag}: tag on {tip[:7]} ({remote}/{cfg.trunk_ref}) — "
        f"the annotation carries {delivered} delivered task(s)"
    )
    _checklist(cwd)
    return 0
